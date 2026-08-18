"""The orchestrator: one pass from a product query to a warranty recommendation.

Pipeline
--------
    guard -> cache -> identify -> classify (category + technology)
          -> plan queries -> search -> verify sources -> store + retrieve (RAG)
          -> analyse components (failures, probability, repair cost)
          -> quantify (risk from components, confidence, verdict)
          -> compose -> persist

Classification decides which components are worth asking about at all, so a
washing machine is never asked about its panel. Everything downstream is built
from those components, and any of them may come back unknown.

Every stage is reported as it happens so the UI can show real progress rather than
a spinner. Failures inside a stage degrade the answer (lower confidence, explicit
warnings) instead of aborting the request.
"""

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.classification import ClassificationAgent
from app.agents.component_analysis import ComponentAnalysisAgent
from app.agents.component_risk import RiskOutcome, assess_risk
from app.agents.components import components_for
from app.agents.composer import ComposerAgent
from app.agents.confidence import ConfidenceReport, SourceSignal, score_confidence
from app.agents.evidence import EvidenceAgent, to_document_inputs
from app.agents.guard import validate_query
from app.agents.identify import IdentificationAgent
from app.agents.repair import coverage as repair_coverage
from app.agents.repair import to_failure_modes
from app.agents.risk import (
    Economics,
    compute_economics,
    decide_verdict,
    window_probability,
)
from app.agents.types import (
    ComponentAssessment,
    ExtractedFailureMode,
    ProductClassification,
    ProductIdentity,
)
from app.core.config import Settings
from app.core.logging import get_logger
from app.core.text import PAGES, PASSAGES, SOURCES, counted
from app.db.models import Source
from app.schemas.analysis import (
    AnalysisRequest,
    AnalysisResult,
    AnalysisStage,
    Citation,
    ComponentFailureView,
    ComponentView,
    ConfidenceAssessment,
    FailureModeView,
    MoneyRange,
    ProductView,
    RiskAssessment,
    TimelinePoint,
    VerdictView,
)
from app.schemas.analysis import (
    Economics as EconomicsView,
)
from app.schemas.common import EvidenceLevel, Verdict
from app.services import repository
from app.services.rag import RagStore, RetrievedChunk

logger = get_logger(__name__)

_STAGES: list[tuple[str, str, float]] = [
    ("identify", "Určujeme presný produkt", 0.10),
    ("classify", "Zisťujeme kategóriu a technológiu", 0.18),
    ("search", "Prehľadávame verejné zdroje o opravách", 0.32),
    ("verify", "Overujeme kvalitu zdrojov", 0.44),
    ("retrieve", "Čítame najrelevantnejšie pasáže", 0.56),
    ("components", "Analyzujeme jednotlivé diely", 0.80),
    ("quantify", "Počítame riziko a náklady", 0.90),
    ("compose", "Píšeme odporúčanie", 0.97),
]


@dataclass(slots=True)
class OrchestratorDeps:
    identification: IdentificationAgent
    evidence: EvidenceAgent
    classification: ClassificationAgent
    component_analysis: ComponentAnalysisAgent
    composer: ComposerAgent
    rag: RagStore
    session: AsyncSession
    settings: Settings


class AnalysisOrchestrator:
    def __init__(self, deps: OrchestratorDeps) -> None:
        self._deps = deps

    async def analyze(
        self, request: AnalysisRequest, *, user_id: str | None = None
    ) -> AnalysisResult:
        result: AnalysisResult | None = None
        async for event in self.stream(request, user_id=user_id):
            if isinstance(event, AnalysisResult):
                result = event
        assert result is not None, "the pipeline always yields a result"
        return result

    async def stream(
        self, request: AnalysisRequest, *, user_id: str | None = None
    ) -> AsyncIterator[AnalysisStage | AnalysisResult]:
        deps = self._deps
        request.query = validate_query(request.query)
        key = repository.fingerprint(request)

        if not request.refresh:
            cached = await repository.find_fresh_analysis(deps.session, key)
            if cached is not None:
                yield AnalysisStage(
                    stage="cache",
                    label="Používame nedávnu overenú analýzu",
                    status="done",
                    progress=1.0,
                )
                result = AnalysisResult.model_validate(cached.payload)
                result.from_cache = True
                await repository.record_search(
                    deps.session, request=request, analysis_id=cached.id, user_id=user_id
                )
                await deps.session.commit()
                yield result
                return

        warnings: list[str] = []
        assumptions: list[str] = []

        # --- identify -------------------------------------------------------
        yield _running("identify")
        identity = await deps.identification.identify(request.query)
        yield _done("identify", identity.display_name)

        # --- classify -------------------------------------------------------
        # Which components exist at all depends on this, so it runs before any
        # question about failures is asked.
        yield _running("classify")
        classification = await deps.classification.classify(identity, query=request.query)
        specs = components_for(classification.category, classification.technology)
        yield _done(
            "classify",
            " · ".join(
                part for part in (classification.category.value, classification.technology) if part
            ),
        )

        # --- search ---------------------------------------------------------
        yield _running("search")
        chunks: list[RetrievedChunk] = []

        if deps.evidence.search_configured:
            queries = await deps.evidence.plan_queries(identity)
            verified = await deps.evidence.gather(queries)
            yield _done("search", f"{counted(len(verified), *PAGES)} na posúdenie")

            yield _running("verify")
            if not verified:
                warnings.append("Žiadny verejný zdroj o opravách neprešiel kontrolou kvality.")
            yield _done("verify", f"prijatých {counted(len(verified), *SOURCES)}")

            yield _running("retrieve")
            product = await repository.upsert_product(deps.session, identity)
            await deps.rag.ingest(to_document_inputs(verified), product_id=product.id)
            chunks = await deps.rag.retrieve(
                f"{identity.search_name} repair cost common failures",
                product_id=product.id,
                limit=14,
            )
            yield _done("retrieve", f"{counted(len(chunks), *PASSAGES)}")
        else:
            warnings.append(
                "Nie je nastavený žiadny vyhľadávač, takže za touto odpoveďou "
                "nestoja verejné zdroje."
            )
            product = await repository.upsert_product(deps.session, identity)
            yield _done("search", "vyhľadávanie nedostupné")
            yield _done("verify", "preskočené")
            yield _done("retrieve", "preskočené")

        # --- components -----------------------------------------------------
        yield _running("components")
        analysis = await deps.component_analysis.analyse(
            identity=identity,
            classification=classification,
            specs=specs,
            chunks=chunks,
            currency=request.currency,
        )
        components = analysis.components
        assumptions.extend(analysis.assumptions)
        warnings.extend(analysis.warnings)

        cover = repair_coverage(components)
        yield _done(
            "components",
            f"{cover.quantified_components}/{cover.total_components} dielov s údajmi",
        )

        # --- quantify -------------------------------------------------------
        yield _running("quantify")
        failure_modes = to_failure_modes(components)
        economics = compute_economics(
            failure_modes,
            years=request.warranty_years,
            warranty_price=request.warranty_price,
            currency=request.currency,
        )
        source_signals = [
            SourceSignal(domain=chunk.source_domain, quality_score=chunk.quality_score)
            for chunk in _unique_by_domain(chunks)
        ]
        confidence = score_confidence(
            failure_modes=failure_modes,
            sources=source_signals,
            identification_confidence=identity.confidence,
        )
        risk = assess_risk(
            components,
            years=request.warranty_years,
            product_price=request.product_price,
        )

        # Nothing measurable came back. The honest report is that we do not know,
        # not a zero that reads as "safe and free to own".
        known = bool(failure_modes)
        if known:
            verdict, reasons = decide_verdict(
                economics,
                confidence=confidence.score,
                evidence_level=confidence.evidence_level,
            )
        else:
            verdict, reasons = (
                Verdict.INSUFFICIENT_EVIDENCE,
                ["Pre žiadny z dielov tohto produktu sme nenašli dosť údajov na výpočet."],
            )

        if not known and analysis.provider_error:
            verdict = Verdict.SERVICE_UNAVAILABLE
            reasons = [
                "Analýzu nebolo možné spustiť, pretože jazykový model neodpovedal. "
                "Nejde o nedostatok informácií o produkte."
            ]
            warnings.append(f"Chyba poskytovateľa: {analysis.provider_error}")

        if known and request.product_price is None:
            assumptions.append(
                "Riziko je hodnotené voči referenčnej hodnote 500 EUR, pretože cena "
                "produktu nebola zadaná."
            )
        if risk.score is None and known:
            warnings.append("Riziko sa nedá vyčísliť: údaje máme len pre malú časť dielov.")

        yield _done(
            "quantify",
            f"riziko {risk.score:.0f}/100" if risk.score is not None else "riziko neznáme",
        )

        # --- compose --------------------------------------------------------
        yield _running("compose")
        narrative = await deps.composer.compose(
            identity=identity,
            verdict=verdict,
            reasons=reasons,
            economics=economics,
            confidence=confidence,
            failure_modes=failure_modes,
            years=request.warranty_years,
        )
        yield _done("compose")

        # --- assemble and persist ------------------------------------------
        # Resolve citations against the whole store: retrieval can surface
        # passages from documents ingested by an earlier run.
        stored_sources = await repository.sources_by_url(
            deps.session, [chunk.source_url for chunk in chunks]
        )
        chunk_sources = {
            index: stored_sources[chunk.source_url]
            for index, chunk in enumerate(chunks)
            if chunk.source_url in stored_sources
        }
        result = _build_result(
            request=request,
            identity=identity,
            classification=classification,
            components=components,
            failure_modes=failure_modes,
            economics=economics if known else None,
            confidence=confidence,
            verdict=verdict,
            narrative_headline=narrative.headline,
            narrative_summary=narrative.summary,
            narrative_reasons=narrative.reasons or reasons,
            risk=risk,
            chunks=chunks,
            chunk_sources=chunk_sources,
            warnings=warnings,
            assumptions=assumptions,
        )

        if verdict is Verdict.SERVICE_UNAVAILABLE:
            # A provider fault says nothing about the product, and the analysis
            # cache outlives it: storing this would keep serving the failure for
            # the whole TTL after the key was fixed. The pages already fetched are
            # still worth keeping, so the ingest is committed and nothing else is.
            logger.warning("analysis_not_persisted", reason="service_unavailable")
            await deps.session.commit()
        else:
            if confidence.evidence_level is not EvidenceLevel.MODELLED:
                # The stored catalogue is what we have learned about this product.
                # An estimate is a stopgap for one customer, and persisting it
                # would delete the sourced failure modes, prices and citations an
                # earlier run recorded — `persist_failure_modes` replaces the set.
                await repository.persist_failure_modes(
                    deps.session,
                    product=product,
                    modes=failure_modes,
                    sources_by_index=chunk_sources,
                )
            await repository.save_analysis(
                deps.session,
                key=key,
                request=request,
                result=result,
                product_id=product.id,
                ttl_seconds=deps.settings.analysis_cache_ttl_seconds,
            )
            await repository.record_search(
                deps.session, request=request, analysis_id=result.id, user_id=user_id
            )
            await deps.session.commit()

        yield AnalysisStage(stage="done", label="Analýza dokončená", status="done", progress=1.0)
        yield result


# ---------------------------------------------------------------------------
# helpers


def _stage_meta(stage: str) -> tuple[str, float]:
    for name, label, progress in _STAGES:
        if name == stage:
            return label, progress
    return stage, 0.0


def _running(stage: str) -> AnalysisStage:
    label, progress = _stage_meta(stage)
    return AnalysisStage(stage=stage, label=label, status="running", progress=progress)


def _done(stage: str, detail: str | None = None) -> AnalysisStage:
    label, progress = _stage_meta(stage)
    return AnalysisStage(stage=stage, label=label, status="done", detail=detail, progress=progress)


def _unique_by_domain(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    seen: set[str] = set()
    unique: list[RetrievedChunk] = []
    for chunk in chunks:
        if chunk.source_url in seen:
            continue
        seen.add(chunk.source_url)
        unique.append(chunk)
    return unique


def _citation_from_chunk(chunk: RetrievedChunk, source_id: str) -> Citation:
    return Citation(
        source_id=source_id,
        url=chunk.source_url,
        domain=chunk.source_domain,
        title=chunk.source_title,
        source_type=chunk.source_type,
        quality_score=chunk.quality_score,
        retrieved_at=chunk.retrieved_at,
    )


def _component_view(
    component: ComponentAssessment,
    *,
    risk: object,
    years: int,
    currency: str,
    citations_by_index: dict[int, Citation],
) -> ComponentView:
    """One component as the customer sees it, unknowns intact."""
    failures = [
        ComponentFailureView(
            name=failure.name,
            description=failure.description,
            annual_probability=failure.annual_probability,
            window_probability=(
                round(window_probability(failure.annual_probability, years), 4)
                if failure.annual_probability is not None
                else None
            ),
            probability_origin=failure.probability_origin,
            severity=failure.severity,
            repair_difficulty=failure.repair_difficulty,
            cost=(
                MoneyRange(
                    currency=failure.cost.currency,
                    minimum=failure.cost.minimum,
                    typical=failure.cost.typical,
                    maximum=failure.cost.maximum,
                    origin=failure.cost.origin,
                )
                if failure.cost is not None
                else None
            ),
            citations=[
                citations_by_index[i] for i in failure.source_indices if i in citations_by_index
            ],
        )
        for failure in component.failures
    ]

    costed = [failure.cost for failure in component.failures if failure.cost is not None]
    cost = (
        MoneyRange(
            currency=currency,
            minimum=min(entry.minimum for entry in costed),
            typical=max(entry.typical for entry in costed),
            maximum=max(entry.maximum for entry in costed),
            origin=costed[0].origin,
        )
        if costed
        else None
    )

    return ComponentView(
        slug=component.slug,
        name=component.name,
        role=component.role,
        criticality=component.criticality,
        failures=failures,
        risk_score=getattr(risk, "score", None),
        failure_probability=getattr(risk, "window_probability", None),
        cost=cost,
        confidence=component.confidence,
        notes=component.notes,
        citations=[
            citations_by_index[i] for i in component.source_indices if i in citations_by_index
        ],
    )


def _build_result(
    *,
    request: AnalysisRequest,
    identity: ProductIdentity,
    classification: ProductClassification,
    components: list[ComponentAssessment],
    failure_modes: list[ExtractedFailureMode],
    # None when nothing could be quantified: every figure is then unknown, and
    # writing zeros here would claim the product never breaks and repairs are free.
    economics: Economics | None,
    confidence: ConfidenceReport,
    verdict: Verdict,
    narrative_headline: str,
    narrative_summary: str,
    narrative_reasons: list[str],
    risk: RiskOutcome,
    chunks: list[RetrievedChunk],
    chunk_sources: dict[int, Source],
    warnings: list[str],
    assumptions: list[str],
) -> AnalysisResult:
    citations_by_index: dict[int, Citation] = {}
    for index, chunk in enumerate(chunks):
        source = chunk_sources.get(index)
        citations_by_index[index] = _citation_from_chunk(
            chunk, source_id=source.id if source else chunk.source_url
        )

    unique_sources: dict[str, Citation] = {}
    for citation in citations_by_index.values():
        unique_sources.setdefault(citation.url, citation)

    component_risk = {entry.slug: entry for entry in risk.components}
    component_views = [
        _component_view(
            component,
            risk=component_risk.get(component.slug),
            years=request.warranty_years,
            currency=request.currency,
            citations_by_index=citations_by_index,
        )
        for component in components
    ]

    failure_views = [
        FailureModeView(
            slug=mode.slug,
            name=mode.name,
            component=mode.component,
            description=mode.description,
            annual_probability=mode.annual_probability,
            window_probability=(
                economics.window_probabilities.get(mode.slug, 0.0) if economics else 0.0
            ),
            probability_origin=mode.probability_origin,
            cost=MoneyRange(
                currency=mode.cost.currency,
                minimum=mode.cost.minimum,
                typical=mode.cost.typical,
                maximum=mode.cost.maximum,
                origin=mode.cost.origin,
            ),
            repair_difficulty=mode.repair_difficulty,
            typical_repair_days=mode.typical_repair_days,
            parts_availability=mode.parts_availability,
            confidence=mode.confidence,
            citations=[
                citations_by_index[i] for i in mode.source_indices if i in citations_by_index
            ],
        )
        for mode in failure_modes
    ]

    if confidence.evidence_level is EvidenceLevel.NONE and not warnings:
        warnings.append("Nemali sme k dispozícii žiadne podklady, preto nezobrazujeme odhad.")

    return AnalysisResult(
        id=str(uuid.uuid4()),
        generated_at=datetime.now(UTC),
        from_cache=False,
        query=request.query,
        warranty_years=request.warranty_years,
        product=ProductView(
            display_name=identity.display_name,
            manufacturer=identity.manufacturer,
            category=identity.category,
            product_category=classification.category,
            technology=classification.technology,
            architecture_notes=classification.architecture_notes,
            model_number=identity.model_number,
            release_year=identity.release_year,
            specifications=identity.specifications,
            aliases=identity.aliases,
            identification_confidence=identity.confidence,
            alternatives=identity.alternatives,
        ),
        verdict=VerdictView(
            decision=verdict,
            headline=narrative_headline,
            summary=narrative_summary,
            reasons=narrative_reasons,
        ),
        economics=(
            EconomicsView(
                currency=economics.currency,
                expected_repair_cost=economics.expected_repair_cost,
                average_repair_cost=economics.average_repair_cost,
                worst_case_repair_cost=economics.worst_case_repair_cost,
                failure_probability=economics.failure_probability,
                warranty_price=economics.warranty_price,
                net_value=economics.net_value,
                value_ratio=economics.value_ratio,
                break_even_probability=economics.break_even_probability,
            )
            if economics is not None
            # Only the price the customer told us is known here.
            else EconomicsView(currency=request.currency, warranty_price=request.warranty_price)
        ),
        components=component_views,
        risk=RiskAssessment(
            score=risk.score,
            band=risk.band,
            coverage=risk.coverage,
            unknown_components=risk.unknown_components,
            drivers=risk.drivers,
        ),
        confidence=ConfidenceAssessment(
            score=confidence.score,
            band=confidence.band,
            evidence_level=confidence.evidence_level,
            source_count=confidence.source_count,
            independent_domains=confidence.independent_domains,
            drivers=confidence.drivers,
            uncertainties=confidence.uncertainties,
        ),
        failure_modes=failure_views,
        # No timeline without economics: a flat line at zero would be a claim
        # that risk does not accumulate, which is not what "unknown" means.
        timeline=(
            [
                TimelinePoint(
                    year=entry.year,
                    cumulative_failure_probability=entry.cumulative_failure_probability,
                    cumulative_expected_cost=entry.cumulative_expected_cost,
                )
                for entry in economics.timeline
            ]
            if economics is not None
            else []
        ),
        sources=sorted(unique_sources.values(), key=lambda item: item.quality_score, reverse=True),
        assumptions=assumptions,
        warnings=warnings,
    )

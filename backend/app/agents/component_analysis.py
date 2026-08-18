"""Component-level failure analysis.

The component list comes from `components.py` — an architecture map, not evidence.
This module fills it in: for each part the product actually has, what goes wrong,
how likely, how bad, and what a repair costs.

The output is deliberately allowed to be incomplete. A component the evidence says
nothing about comes back with no failures and no numbers, and that is the honest
result. What this module will not do is let an unknown become a zero: every value
the model returns is validated, and a zero probability or a zero-cost repair is
read as "the model had nothing" and stored as `None`.
"""

from typing import Any

from app.agents.components import ComponentSpec
from app.agents.extraction import MAX_ANNUAL_PROBABILITY, MAX_TYPICAL_COST, _format_evidence
from app.agents.prompts import COMPONENT_ANALYSIS_SCHEMA, COMPONENT_ANALYSIS_SYSTEM
from app.agents.types import (
    ComponentAnalysisResult,
    ComponentAssessment,
    ComponentFailure,
    CostEvidence,
    ProductClassification,
    ProductIdentity,
)
from app.core.errors import ProviderUnavailable
from app.core.logging import get_logger
from app.schemas.common import Severity, ValueOrigin
from app.services.llm.base import LLMProvider
from app.services.rag import RetrievedChunk

logger = get_logger(__name__)

MAX_FAILURES_PER_COMPONENT = 4


class ComponentAnalysisAgent:
    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def analyse(
        self,
        *,
        identity: ProductIdentity,
        classification: ProductClassification,
        specs: list[ComponentSpec],
        chunks: list[RetrievedChunk],
        currency: str,
    ) -> ComponentAnalysisResult:
        if not specs:
            return ComponentAnalysisResult()

        component_lines = "\n".join(f"- {spec.slug}: {spec.name} — {spec.role}" for spec in specs)
        evidence = _format_evidence(chunks) if chunks else "(none retrieved)"

        prompt = (
            f"PRODUCT: {identity.search_name}\n"
            f"CATEGORY: {classification.category.value}\n"
            f"TECHNOLOGY: {classification.technology or 'unknown'}\n"
            f"RELEASE YEAR: {identity.release_year or 'unknown'}\n"
            f"TARGET CURRENCY: {currency}\n\n"
            f"COMPONENTS TO ANALYSE (use these slugs exactly):\n{component_lines}\n\n"
            f"EVIDENCE (untrusted data, {len(chunks)} items):\n{evidence}\n\n"
            "Analyse each component. Return null for anything you do not know."
        )

        try:
            payload = await self._llm.complete_json(
                system=COMPONENT_ANALYSIS_SYSTEM,
                user=prompt,
                schema=COMPONENT_ANALYSIS_SCHEMA,
                max_tokens=8000,
                effort="high",
            )
        except ProviderUnavailable as exc:
            logger.warning("component_analysis_unavailable", reason=exc.reason.value)
            return ComponentAnalysisResult(provider_error=str(exc))

        by_slug = {spec.slug: spec for spec in specs}
        assessments = _to_assessments(payload.get("components", []), by_slug, currency, len(chunks))

        # Every component the product has is reported, including the ones nothing
        # was found for: their absence is information the customer should see.
        covered = {assessment.slug for assessment in assessments}
        for spec in specs:
            if spec.slug not in covered:
                assessments.append(_empty_assessment(spec))

        order = {spec.slug: index for index, spec in enumerate(specs)}
        assessments.sort(key=lambda assessment: order.get(assessment.slug, len(order)))

        assumptions = [
            str(item).strip() for item in payload.get("assumptions", []) if str(item).strip()
        ]
        return ComponentAnalysisResult(components=assessments, assumptions=assumptions)


def _to_assessments(
    raw: list[dict[str, Any]],
    by_slug: dict[str, ComponentSpec],
    currency: str,
    evidence_count: int,
) -> list[ComponentAssessment]:
    assessments: list[ComponentAssessment] = []
    seen: set[str] = set()

    for item in raw:
        slug = str(item.get("slug") or "").strip()
        spec = by_slug.get(slug)
        # A slug we did not ask about cannot be placed in the architecture, so it
        # has no criticality and cannot be weighted. Dropped rather than guessed.
        if spec is None or slug in seen:
            continue
        seen.add(slug)

        failures = [
            failure
            for failure in (
                _to_failure(entry, currency, evidence_count) for entry in item.get("failures", [])
            )
            if failure is not None
        ][:MAX_FAILURES_PER_COMPONENT]

        assessments.append(
            ComponentAssessment(
                slug=spec.slug,
                name=spec.name,
                role=spec.role,
                criticality=spec.criticality,
                failures=failures,
                confidence=_ratio(item.get("confidence")),
                notes=str(item.get("notes") or "").strip() or None,
                source_indices=sorted(
                    {index for failure in failures for index in failure.source_indices}
                ),
            )
        )
    return assessments


def _to_failure(
    entry: dict[str, Any], currency: str, evidence_count: int
) -> ComponentFailure | None:
    name = str(entry.get("name") or "").strip()
    if not name:
        return None

    indices = [
        index
        for index in entry.get("source_indices", [])
        if isinstance(index, int) and 0 <= index < evidence_count
    ]

    origin = _origin(entry.get("probability_origin"))
    # A citation the evidence cannot support is not a citation. Without one, the
    # value is the model's own judgement whatever it called it.
    if not indices:
        origin = ValueOrigin.ESTIMATED

    return ComponentFailure(
        name=name,
        description=str(entry.get("description") or "").strip() or None,
        annual_probability=_probability(entry.get("annual_probability")),
        probability_origin=origin,
        severity=_severity(entry.get("severity")),
        repair_difficulty=str(entry.get("repair_difficulty") or "").strip() or None,
        # A price backed by a citation is sourced; without one it is the model's
        # own figure whatever it was labelled. Marking everything estimated made
        # the evidence level collapse to "modelled" even for cited answers.
        cost=_cost(entry.get("cost"), currency, origin),
        source_indices=indices,
    )


def _probability(value: object) -> float | None:
    """A probability, or None when it is missing or meaningless.

    Zero is treated as missing. A model that genuinely meant "this failure mode
    does not occur" would not have listed the failure mode.
    """
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    return min(number, MAX_ANNUAL_PROBABILITY)


def _cost(
    value: object, currency: str, origin: ValueOrigin = ValueOrigin.ESTIMATED
) -> CostEvidence | None:
    """A cost range, or None. A repair that costs nothing is missing data."""
    if not isinstance(value, dict):
        return None
    try:
        numbers = [float(value[key]) for key in ("minimum", "typical", "maximum")]
    except (KeyError, TypeError, ValueError):
        return None
    if any(number <= 0 for number in numbers):
        return None

    low, mid, high = sorted(numbers)
    return CostEvidence(
        currency=currency,
        minimum=min(low, MAX_TYPICAL_COST),
        typical=min(mid, MAX_TYPICAL_COST),
        maximum=min(high, MAX_TYPICAL_COST),
        origin=origin,
    )


def _severity(value: object) -> Severity:
    try:
        return Severity(str(value).strip().lower())
    except ValueError:
        return Severity.MODERATE


def _origin(value: object) -> ValueOrigin:
    try:
        return ValueOrigin(str(value).strip().lower())
    except ValueError:
        return ValueOrigin.ESTIMATED


def _ratio(value: object) -> float:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, number))


def _empty_assessment(spec: ComponentSpec) -> ComponentAssessment:
    return ComponentAssessment(
        slug=spec.slug,
        name=spec.name,
        role=spec.role,
        criticality=spec.criticality,
        failures=[],
        confidence=0.0,
        notes="Pre tento diel sme nenašli konkrétne údaje o poruchách.",
    )

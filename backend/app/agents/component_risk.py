"""Warranty risk, built up from what is known about each component.

The score is a weighted combination of per-component risks, and every term is
stated here so a number shown to a customer can be traced back to the parts that
produced it. Nothing in this module is a black box.

Per component
-------------
Each component contributes three terms, all on 0-1:

    likelihood  probability that at least one of its failures happens inside the
                warranty window, from `1 - Π(1 - w_i)` over its failure modes
    exposure    typical repair cost of its worst failure against a reference
                amount (the product price when known)
    severity    the worst severity recorded on any of its failures

    component_risk = 0.45·likelihood + 0.30·exposure + 0.25·severity

Across the product
------------------
Components are averaged by how much of the product they take with them when they
fail (`criticality_weight`), so a dead panel counts for more than a dead speaker:

    risk = 100 · Σ(component_risk · weight) / Σ(weight)

Unknown is not zero
-------------------
Only components with both a probability and a cost can contribute a number. If
too few of them do, the score is `None` — unknown — rather than a low number that
would read as "this product is safe". `coverage` reports what share of the
weighted product the score actually rests on.
"""

from dataclasses import dataclass, field

from app.agents.components import criticality_weight
from app.agents.risk import window_probability
from app.agents.types import ComponentAssessment
from app.schemas.common import RiskBand, Severity

LIKELIHOOD_WEIGHT = 0.45
EXPOSURE_WEIGHT = 0.30
SEVERITY_WEIGHT = 0.25

# Reference exposure when the product price is unknown, so a repair cost can be
# expressed as a share of what the thing is worth.
DEFAULT_COST_REFERENCE = 500.0

# Below this share of the weighted product, the score would be describing a few
# parts and implying the whole. Reported as unknown instead.
MIN_COVERAGE_FOR_SCORE = 0.35

_SEVERITY_TERM: dict[Severity, float] = {
    Severity.LOW: 0.15,
    Severity.MODERATE: 0.4,
    Severity.HIGH: 0.75,
    Severity.CRITICAL: 1.0,
}


@dataclass(slots=True)
class ComponentRisk:
    slug: str
    name: str
    score: float  # 0-100
    likelihood: float
    exposure: float
    severity: float
    weight: float
    window_probability: float
    typical_cost: float | None
    worst_cost: float | None


@dataclass(slots=True)
class RiskOutcome:
    """`score is None` means unknown, and must never be rendered as 0."""

    score: float | None
    band: RiskBand | None
    coverage: float
    components: list[ComponentRisk] = field(default_factory=list)
    drivers: list[str] = field(default_factory=list)
    unknown_components: list[str] = field(default_factory=list)


def score_component(
    component: ComponentAssessment, *, years: int, reference_cost: float
) -> ComponentRisk | None:
    """Risk for one component, or None when it carries no usable numbers."""
    quantified = [f for f in component.failures if f.has_probability and f.has_cost]
    if not quantified:
        return None

    survival = 1.0
    for failure in quantified:
        assert failure.annual_probability is not None  # guarded by `quantified`
        survival *= 1.0 - window_probability(failure.annual_probability, years)
    likelihood = _clamp(1.0 - survival)

    costs = [f.cost.typical for f in quantified if f.cost is not None]
    worst = max((f.cost.maximum for f in quantified if f.cost is not None), default=0.0)
    typical = max(costs, default=0.0)
    exposure = _clamp(typical / reference_cost) if reference_cost > 0 else 0.0

    severity = max(
        (_SEVERITY_TERM[failure.severity] for failure in quantified),
        default=_SEVERITY_TERM[Severity.MODERATE],
    )

    score = 100.0 * (
        LIKELIHOOD_WEIGHT * likelihood + EXPOSURE_WEIGHT * exposure + SEVERITY_WEIGHT * severity
    )
    return ComponentRisk(
        slug=component.slug,
        name=component.name,
        score=round(_clamp(score / 100.0) * 100.0, 1),
        likelihood=round(likelihood, 4),
        exposure=round(exposure, 4),
        severity=round(severity, 4),
        weight=criticality_weight(component.criticality),
        window_probability=round(likelihood, 4),
        typical_cost=round(typical, 2) if typical else None,
        worst_cost=round(worst, 2) if worst else None,
    )


def assess_risk(
    components: list[ComponentAssessment],
    *,
    years: int,
    product_price: float | None = None,
) -> RiskOutcome:
    """Combine component risks into the product's, or report that we cannot."""
    reference = product_price if product_price and product_price > 0 else DEFAULT_COST_REFERENCE

    scored: list[ComponentRisk] = []
    unknown: list[str] = []
    total_weight = 0.0
    covered_weight = 0.0

    for component in components:
        weight = criticality_weight(component.criticality)
        total_weight += weight
        risk = score_component(component, years=years, reference_cost=reference)
        if risk is None:
            unknown.append(component.name)
            continue
        scored.append(risk)
        covered_weight += weight

    coverage = round(covered_weight / total_weight, 3) if total_weight > 0 else 0.0

    if not scored or coverage < MIN_COVERAGE_FOR_SCORE:
        # Too little of the product is actually measured. A number here would be
        # describing a handful of parts while appearing to describe the whole.
        return RiskOutcome(
            score=None,
            band=None,
            coverage=coverage,
            components=scored,
            drivers=[],
            unknown_components=unknown,
        )

    weighted = sum(risk.score * risk.weight for risk in scored)
    score = round(weighted / covered_weight, 1)

    return RiskOutcome(
        score=score,
        band=risk_band(score),
        coverage=coverage,
        components=sorted(scored, key=lambda risk: risk.score * risk.weight, reverse=True),
        drivers=_drivers(scored, currency_reference=reference),
        unknown_components=unknown,
    )


def risk_band(score: float) -> RiskBand:
    if score < 25:
        return RiskBand.LOW
    if score < 50:
        return RiskBand.MODERATE
    if score < 75:
        return RiskBand.HIGH
    return RiskBand.SEVERE


def _drivers(risks: list[ComponentRisk], *, currency_reference: float, limit: int = 3) -> list[str]:
    """Which components moved the number, in the order they moved it."""
    ranked = sorted(risks, key=lambda risk: risk.score * risk.weight, reverse=True)
    drivers: list[str] = []
    for risk in ranked[:limit]:
        share = f"{risk.window_probability * 100:.0f} %"
        if risk.typical_cost:
            drivers.append(
                f"{risk.name}: {share} šanca za obdobie, oprava zvyčajne {risk.typical_cost:.0f}"
            )
        else:
            drivers.append(f"{risk.name}: {share} šanca za obdobie")
    return drivers


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))

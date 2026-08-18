"""Repair economics for a component-level analysis.

The probability and cost mathematics already exist in `risk.py` and are covered by
tests, so this module does not reimplement them. It decides *what goes in*: only
failures that carry both a probability and a cost can take part in a calculation,
and it reports separately how much of the product that leaves unmeasured.

That separation is the point. A product where two of nine components are
understood produces real numbers for those two, and an explicit statement that the
other seven are unknown — rather than a total that quietly treats them as free and
harmless.
"""

from dataclasses import dataclass

from app.agents.types import ComponentAssessment, ExtractedFailureMode


@dataclass(slots=True)
class RepairCoverage:
    """How much of the analysis rests on actual numbers."""

    quantified_components: int
    total_components: int
    failures_with_cost: int
    failures_without_cost: int

    @property
    def has_any(self) -> bool:
        return self.quantified_components > 0

    @property
    def ratio(self) -> float:
        if self.total_components <= 0:
            return 0.0
        return round(self.quantified_components / self.total_components, 3)


def to_failure_modes(components: list[ComponentAssessment]) -> list[ExtractedFailureMode]:
    """Flatten components into the failure modes the economics functions take.

    Only failures with both a probability and a cost are included: the rest have
    nothing to contribute to an expected value, and including them at zero would
    drag every average towards a number nobody measured.
    """
    modes: list[ExtractedFailureMode] = []
    for component in components:
        for index, failure in enumerate(component.failures):
            if failure.annual_probability is None or failure.cost is None:
                continue
            modes.append(
                ExtractedFailureMode(
                    # Unique across the product: two components can both have a
                    # "leak", and the slug keys the economics dict.
                    slug=f"{component.slug}--{_slug_part(failure.name)}-{index}",
                    name=failure.name,
                    component=component.name,
                    description=failure.description,
                    annual_probability=failure.annual_probability,
                    probability_origin=failure.probability_origin,
                    cost=failure.cost,
                    repair_difficulty=failure.repair_difficulty,
                    confidence=component.confidence,
                    source_indices=failure.source_indices,
                )
            )
    return modes


def coverage(components: list[ComponentAssessment]) -> RepairCoverage:
    with_cost = sum(
        1 for component in components for failure in component.failures if failure.has_cost
    )
    without_cost = sum(
        1 for component in components for failure in component.failures if not failure.has_cost
    )
    return RepairCoverage(
        quantified_components=sum(1 for component in components if component.is_quantified),
        total_components=len(components),
        failures_with_cost=with_cost,
        failures_without_cost=without_cost,
    )


def _slug_part(value: str) -> str:
    cleaned = "".join(char if char.isalnum() else "-" for char in value.lower())
    return "-".join(part for part in cleaned.split("-") if part)[:60] or "failure"

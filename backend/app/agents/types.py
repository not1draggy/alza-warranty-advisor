"""Internal domain objects exchanged between agents.

These are the structures the language model is required to produce. Keeping them
separate from the API schemas lets the public contract evolve independently.
"""

from pydantic import BaseModel, Field

from app.schemas.common import Criticality, ProductCategory, Severity, ValueOrigin


class ProductIdentity(BaseModel):
    display_name: str
    manufacturer: str | None = None
    category: str | None = None
    model_number: str | None = None
    release_year: int | None = None
    specifications: dict[str, str] = Field(default_factory=dict)
    aliases: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0, le=1)
    alternatives: list[str] = Field(default_factory=list)
    reasoning: str = ""

    @property
    def search_name(self) -> str:
        parts = [self.manufacturer or "", self.model_number or "", self.display_name]
        seen: list[str] = []
        for part in parts:
            token = part.strip()
            if token and token.lower() not in {s.lower() for s in seen}:
                seen.append(token)
        return " ".join(seen).strip() or self.display_name


class CostEvidence(BaseModel):
    currency: str = "EUR"
    minimum: float = Field(ge=0)
    typical: float = Field(ge=0)
    maximum: float = Field(ge=0)
    origin: ValueOrigin = ValueOrigin.ESTIMATED
    parts_cost: float | None = None
    labor_cost: float | None = None
    note: str | None = None


class ExtractedFailureMode(BaseModel):
    """One failure mode with its economics, as extracted from the evidence."""

    slug: str
    name: str
    component: str | None = None
    description: str | None = None
    annual_probability: float = Field(ge=0, le=1)
    probability_origin: ValueOrigin = ValueOrigin.ESTIMATED
    cost: CostEvidence
    repair_difficulty: str | None = None
    typical_repair_days: float | None = None
    parts_availability: str | None = None
    confidence: float = Field(default=0.0, ge=0, le=1)
    # Indices into the evidence list handed to the extraction agent.
    source_indices: list[int] = Field(default_factory=list)


class ExtractionResult(BaseModel):
    failure_modes: list[ExtractedFailureMode] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    evidence_sufficient: bool = False
    # Set when the model itself could not be called. An empty result then means
    # "we could not look", not "we looked and found nothing".
    provider_error: str | None = None


class ProductClassification(BaseModel):
    """What kind of thing this is, and how it is built."""

    category: ProductCategory = ProductCategory.OTHER
    # Free text because panel and drive technologies move faster than an enum can:
    # "OLED", "QLED", "heat pump", "inverter direct drive".
    technology: str | None = None
    architecture_notes: str | None = None
    confidence: float = Field(default=0.0, ge=0, le=1)


class ComponentFailure(BaseModel):
    """One way a specific component fails.

    `annual_probability` and `cost` are optional on purpose. A missing number
    means nobody could tell us, and writing 0 there would turn "unknown" into the
    strongest possible claim: that this never happens and costs nothing.
    """

    name: str
    description: str | None = None
    annual_probability: float | None = Field(default=None, ge=0, le=1)
    probability_origin: ValueOrigin = ValueOrigin.ESTIMATED
    severity: Severity = Severity.MODERATE
    repair_difficulty: str | None = None
    cost: CostEvidence | None = None
    source_indices: list[int] = Field(default_factory=list)

    @property
    def has_probability(self) -> bool:
        return self.annual_probability is not None

    @property
    def has_cost(self) -> bool:
        return self.cost is not None


class ComponentAssessment(BaseModel):
    """One component of the product, with whatever is known about it."""

    slug: str
    name: str
    role: str = ""
    criticality: Criticality = Criticality.MAJOR
    failures: list[ComponentFailure] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0, le=1)
    notes: str | None = None
    source_indices: list[int] = Field(default_factory=list)

    @property
    def is_quantified(self) -> bool:
        """True when at least one failure carries both a probability and a cost.

        Anything less cannot contribute a number to the risk score, and must be
        reported as unknown rather than folded in as a zero.
        """
        return any(failure.has_probability and failure.has_cost for failure in self.failures)


class ComponentAnalysisResult(BaseModel):
    components: list[ComponentAssessment] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    provider_error: str | None = None

    @property
    def quantified(self) -> list[ComponentAssessment]:
        return [component for component in self.components if component.is_quantified]


class ComposedNarrative(BaseModel):
    # Derived from the verdict rather than written by the model, so the wording
    # can never contradict the recommendation.
    headline: str = ""
    summary: str
    reasons: list[str] = Field(default_factory=list)

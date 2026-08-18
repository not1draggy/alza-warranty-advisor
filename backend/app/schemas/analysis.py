"""Request and response contracts for the warranty analysis endpoint."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import (
    ConfidenceBand,
    Criticality,
    DomainModel,
    EvidenceLevel,
    ProductCategory,
    RiskBand,
    Severity,
    SourceType,
    ValueOrigin,
    Verdict,
)

SUPPORTED_CURRENCIES = {"EUR", "CZK", "USD", "GBP", "PLN", "HUF", "SKK"}


class AnalysisRequest(BaseModel):
    query: str = Field(min_length=2, max_length=200, description="Product name or model number")
    warranty_years: int = Field(ge=1, le=5, description="Length of the warranty extension")
    warranty_price: float = Field(ge=0, le=100_000, description="Price of the extension")
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    product_price: float | None = Field(
        default=None, ge=0, le=1_000_000, description="Optional product price for context"
    )
    refresh: bool = Field(default=False, description="Bypass the cached analysis")
    session_id: str | None = Field(default=None, max_length=64)

    @field_validator("query")
    @classmethod
    def _clean_query(cls, value: str) -> str:
        cleaned = " ".join(value.split())
        if not cleaned:
            raise ValueError("Query must contain visible characters.")
        return cleaned

    @field_validator("currency")
    @classmethod
    def _known_currency(cls, value: str) -> str:
        upper = value.upper()
        if upper not in SUPPORTED_CURRENCIES:
            raise ValueError(f"Unsupported currency. Use one of: {sorted(SUPPORTED_CURRENCIES)}")
        return upper


class Citation(DomainModel):
    source_id: str
    url: str
    domain: str
    title: str | None = None
    source_type: SourceType = SourceType.UNKNOWN
    quality_score: float = 0.0
    retrieved_at: datetime
    quote: str | None = None


class MoneyRange(DomainModel):
    currency: str = "EUR"
    minimum: float
    typical: float
    maximum: float
    origin: ValueOrigin = ValueOrigin.ESTIMATED


class FailureModeView(DomainModel):
    slug: str
    name: str
    component: str | None = None
    description: str | None = None
    annual_probability: float = Field(ge=0, le=1)
    window_probability: float = Field(ge=0, le=1)
    probability_origin: ValueOrigin = ValueOrigin.ESTIMATED
    cost: MoneyRange
    repair_difficulty: str | None = None
    typical_repair_days: float | None = None
    parts_availability: str | None = None
    confidence: float = Field(ge=0, le=1)
    citations: list[Citation] = Field(default_factory=list)


class Economics(DomainModel):
    """Every figure is optional because every one of them can be unknown.

    `None` means nobody could tell us. It is not the same as 0, which would be a
    claim that the repair is free and the failure never happens — the strongest
    statement available, made on the weakest possible basis.
    """

    currency: str = "EUR"
    # Probability-weighted repair spend across the warranty window.
    expected_repair_cost: float | None = None
    # Mean cost of a repair, given that a repair happens.
    average_repair_cost: float | None = None
    worst_case_repair_cost: float | None = None
    failure_probability: float | None = Field(default=None, ge=0, le=1)
    warranty_price: float
    net_value: float | None = None  # expected_repair_cost - warranty_price
    value_ratio: float | None = None  # expected_repair_cost / warranty_price
    break_even_probability: float | None = None

    @property
    def is_known(self) -> bool:
        return self.expected_repair_cost is not None


class RiskAssessment(DomainModel):
    """`score is None` means unknown and must never be rendered as 0.

    A 0 here reads as "this product is safe", which is the opposite of what an
    absence of data supports.
    """

    score: float | None = Field(default=None, ge=0, le=100)
    band: RiskBand | None = None
    drivers: list[str] = Field(default_factory=list)
    # Share of the product, weighted by how critical each part is, that the score
    # actually rests on.
    coverage: float = Field(default=0.0, ge=0, le=1)
    unknown_components: list[str] = Field(default_factory=list)


class ConfidenceAssessment(DomainModel):
    score: float = Field(ge=0, le=1)
    band: ConfidenceBand
    evidence_level: EvidenceLevel
    source_count: int = 0
    independent_domains: int = 0
    drivers: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)


class ComponentFailureView(DomainModel):
    name: str
    description: str | None = None
    # None means unknown. Never 0.
    annual_probability: float | None = Field(default=None, ge=0, le=1)
    window_probability: float | None = Field(default=None, ge=0, le=1)
    probability_origin: ValueOrigin = ValueOrigin.ESTIMATED
    severity: Severity = Severity.MODERATE
    repair_difficulty: str | None = None
    cost: MoneyRange | None = None
    citations: list[Citation] = Field(default_factory=list)


class ComponentView(DomainModel):
    slug: str
    name: str
    role: str = ""
    criticality: Criticality = Criticality.MAJOR
    failures: list[ComponentFailureView] = Field(default_factory=list)
    # None when the component carries no usable numbers.
    risk_score: float | None = Field(default=None, ge=0, le=100)
    failure_probability: float | None = Field(default=None, ge=0, le=1)
    cost: MoneyRange | None = None
    confidence: float = Field(default=0.0, ge=0, le=1)
    notes: str | None = None
    citations: list[Citation] = Field(default_factory=list)

    @property
    def is_known(self) -> bool:
        return self.risk_score is not None


class ProductView(DomainModel):
    display_name: str
    manufacturer: str | None = None
    category: str | None = None
    product_category: ProductCategory = ProductCategory.OTHER
    technology: str | None = None
    architecture_notes: str | None = None
    model_number: str | None = None
    release_year: int | None = None
    specifications: dict = Field(default_factory=dict)
    aliases: list[str] = Field(default_factory=list)
    identification_confidence: float = Field(default=0.0, ge=0, le=1)
    alternatives: list[str] = Field(default_factory=list)


class TimelinePoint(DomainModel):
    year: int
    cumulative_failure_probability: float = Field(ge=0, le=1)
    cumulative_expected_cost: float


class VerdictView(DomainModel):
    decision: Verdict
    headline: str
    summary: str
    reasons: list[str] = Field(default_factory=list)


class AnalysisResult(DomainModel):
    id: str
    generated_at: datetime
    from_cache: bool = False
    query: str
    warranty_years: int
    product: ProductView
    verdict: VerdictView
    economics: Economics
    risk: RiskAssessment
    confidence: ConfidenceAssessment
    components: list[ComponentView] = Field(default_factory=list)
    failure_modes: list[FailureModeView] = Field(default_factory=list)
    timeline: list[TimelinePoint] = Field(default_factory=list)
    sources: list[Citation] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class AnalysisStage(DomainModel):
    """One progress event on the streaming endpoint."""

    stage: str
    label: str
    status: str = "running"  # running | done | failed
    detail: str | None = None
    progress: float = Field(default=0.0, ge=0, le=1)


class HistoryEntry(DomainModel):
    id: str
    created_at: datetime
    query: str
    warranty_years: int
    warranty_price: float
    currency: str
    analysis_id: str | None = None
    verdict: Verdict | None = None
    risk_score: float | None = None
    confidence: float | None = None
    product_name: str | None = None


class HistoryPage(DomainModel):
    items: list[HistoryEntry]
    total: int

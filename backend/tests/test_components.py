"""The architecture map and the component-level risk engine.

The single rule running through all of it: an absence of data is reported as
unknown. A product nobody knows anything about must never come back as 0 risk,
0 cost and low danger — that is the strongest possible claim made on the weakest
possible basis.
"""

import pytest

from app.agents.classification import ClassificationAgent
from app.agents.component_risk import (
    MIN_COVERAGE_FOR_SCORE,
    assess_risk,
    risk_band,
    score_component,
)
from app.agents.components import CATEGORY_COMPONENTS, components_for, criticality_weight
from app.agents.repair import coverage, to_failure_modes
from app.agents.types import (
    ComponentAssessment,
    ComponentFailure,
    CostEvidence,
    ProductIdentity,
)
from app.schemas.common import Criticality, ProductCategory, RiskBand, Severity
from app.services.llm.registry import LLMRouter
from tests.fakes import FakeLLM


def failure(probability: float | None, cost: float | None, severity=Severity.HIGH):
    return ComponentFailure(
        name="porucha",
        annual_probability=probability,
        severity=severity,
        cost=(
            CostEvidence(minimum=cost * 0.7, typical=cost, maximum=cost * 1.5)
            if cost is not None
            else None
        ),
    )


def component(slug: str, criticality: Criticality, *failures) -> ComponentAssessment:
    return ComponentAssessment(
        slug=slug, name=slug, criticality=criticality, failures=list(failures)
    )


class TestArchitectureMap:
    def test_each_category_has_its_own_components(self):
        tv = {spec.slug for spec in components_for(ProductCategory.TELEVISION)}
        washer = {spec.slug for spec in components_for(ProductCategory.WASHING_MACHINE)}
        laptop = {spec.slug for spec in components_for(ProductCategory.LAPTOP)}

        # A washing machine has no display panel and a TV has no drum bearings.
        assert "display-panel" in tv and "display-panel" not in washer
        assert "drum-bearings" in washer and "drum-bearings" not in tv
        assert "hinges" in laptop and "hinges" not in tv
        assert tv != washer != laptop

    @pytest.mark.parametrize("category", list(ProductCategory))
    def test_every_category_yields_components(self, category: ProductCategory):
        specs = components_for(category)
        assert specs, f"{category} produced no components"
        assert len({spec.slug for spec in specs}) == len(specs), "duplicate slugs"

    def test_every_catalogue_entry_is_described_for_a_customer(self):
        for specs in CATEGORY_COMPONENTS.values():
            for spec in specs:
                assert spec.name.strip()
                assert spec.role.strip().endswith("."), f"{spec.slug} role reads oddly"

    def test_oled_replaces_the_panel_and_removes_the_backlight(self):
        oled = {spec.slug: spec for spec in components_for(ProductCategory.TELEVISION, "OLED")}
        lcd = {spec.slug: spec for spec in components_for(ProductCategory.TELEVISION, None)}

        assert "backlight" in lcd, "an LCD needs a backlight"
        assert "backlight" not in oled, "an OLED panel is its own light source"
        assert oled["display-panel"].name == "OLED panel"
        assert (
            len(
                [
                    s
                    for s in components_for(ProductCategory.TELEVISION, "OLED")
                    if s.slug == "display-panel"
                ]
            )
            == 1
        )

    def test_critical_components_come_first(self):
        specs = components_for(ProductCategory.TELEVISION)
        weights = [criticality_weight(spec.criticality) for spec in specs]
        assert weights == sorted(weights, reverse=True)


class TestClassification:
    async def classify(self, **identity):
        agent = ClassificationAgent(LLMRouter([FakeLLM()]))
        return await agent.classify(ProductIdentity(**identity))

    @pytest.mark.parametrize(
        ("name", "category", "expected"),
        [
            ("Samsung QE55S85F", "Televízor", ProductCategory.TELEVISION),
            ("Bosch WAN28281GB", "Práčka", ProductCategory.WASHING_MACHINE),
            ("MacBook Pro 14", "Notebook", ProductCategory.LAPTOP),
            ("Bosch SMS4HVI33E", "Umývačka riadu", ProductCategory.DISHWASHER),
            ("Dyson V15", "Vysávač", ProductCategory.VACUUM_CLEANER),
        ],
    )
    async def test_real_products_land_in_the_right_category(self, name, category, expected):
        result = await self.classify(display_name=name, category=category, confidence=0.9)
        assert result.category is expected

    async def test_a_model_number_alone_is_enough_for_a_television(self):
        # No category text at all, just the model number Samsung actually uses.
        result = await self.classify(display_name="QE55S85F", confidence=0.8)
        assert result.category is ProductCategory.TELEVISION

    @pytest.mark.parametrize(
        ("text", "expected"),
        [("LG OLED55C3", "OLED"), ("Samsung Neo QLED 55", "Neo QLED"), ("Sony X90L LED", "LED")],
    )
    async def test_panel_technology_is_detected(self, text, expected):
        result = await self.classify(display_name=text, category="Televízor", confidence=0.8)
        assert result.technology == expected

    async def test_the_customers_words_outrank_a_misidentification(self):
        # Identification can be wrong, and everything derived from it is then
        # wrong too. A query saying "práčka" must beat an identity saying
        # "Televízor" rather than losing on keyword ordering.
        agent = ClassificationAgent(LLMRouter([FakeLLM()]))
        result = await agent.classify(
            ProductIdentity(
                display_name="Samsung UE75NU8000", category="Televízor", confidence=0.9
            ),
            query="Bosch WAN28281GB práčka",
        )
        assert result.category is ProductCategory.WASHING_MACHINE

    async def test_the_identity_is_still_used_when_the_query_says_nothing(self):
        agent = ClassificationAgent(LLMRouter([FakeLLM()]))
        result = await agent.classify(
            ProductIdentity(
                display_name="Samsung UE75NU8000", category="Televízor", confidence=0.9
            ),
            query="UE75NU8000",
        )
        assert result.category is ProductCategory.TELEVISION

    @pytest.mark.parametrize(
        ("query", "category"),
        [
            ("Bosch WAN28281GB práčka", ProductCategory.WASHING_MACHINE),
            ("Bosch SMS4HVI33E umývačka", ProductCategory.DISHWASHER),
            ("Dyson V15 vysávač", ProductCategory.VACUUM_CLEANER),
        ],
    )
    async def test_display_technology_is_not_applied_to_appliances(self, query, category):
        # "LED" is a short string that turns up everywhere; a washing machine
        # described as LED technology is nonsense shown to a customer.
        agent = ClassificationAgent(LLMRouter([FakeLLM()]))
        result = await agent.classify(
            ProductIdentity(
                display_name="Samsung UE75NU8000",
                category="Televízor",
                specifications={"panel": "VA LED"},
                confidence=0.9,
            ),
            query=query,
        )
        assert result.category is category
        assert result.technology in (None, "invertorový motor", "tepelné čerpadlo", "priamy pohon")

    async def test_the_component_list_follows_the_detected_technology(self):
        result = await self.classify(
            display_name="LG OLED55C3", category="Televízor", confidence=0.9
        )
        slugs = {spec.slug for spec in components_for(result.category, result.technology)}
        assert "backlight" not in slugs


class TestComponentRisk:
    def test_a_component_with_no_numbers_scores_nothing(self):
        assert (
            score_component(
                component("panel", Criticality.CRITICAL, failure(None, None)),
                years=3,
                reference_cost=500.0,
            )
            is None
        )

    def test_a_probability_without_a_cost_is_not_enough(self):
        assert (
            score_component(
                component("panel", Criticality.CRITICAL, failure(0.05, None)),
                years=3,
                reference_cost=500.0,
            )
            is None
        )

    def test_nothing_known_anywhere_is_unknown_not_zero(self):
        # The exact defect this replaced: 0/100, low risk, for a product nobody
        # could find anything about.
        outcome = assess_risk(
            [
                component("panel", Criticality.CRITICAL, failure(None, None)),
                component("psu", Criticality.CRITICAL, failure(None, None)),
            ],
            years=3,
        )
        assert outcome.score is None
        assert outcome.band is None
        assert outcome.band is not RiskBand.LOW
        assert outcome.coverage == 0.0
        assert len(outcome.unknown_components) == 2

    def test_a_sliver_of_knowledge_does_not_speak_for_the_product(self):
        outcome = assess_risk(
            [
                component("panel", Criticality.CRITICAL, failure(None, None)),
                component("psu", Criticality.CRITICAL, failure(None, None)),
                component("speakers", Criticality.MINOR, failure(0.01, 60.0, Severity.LOW)),
            ],
            years=3,
        )
        assert outcome.coverage < MIN_COVERAGE_FOR_SCORE
        assert outcome.score is None

    def test_a_measured_product_produces_an_explainable_score(self):
        outcome = assess_risk(
            [
                component("panel", Criticality.CRITICAL, failure(0.03, 700.0, Severity.CRITICAL)),
                component("psu", Criticality.CRITICAL, failure(0.02, 150.0)),
                component("speakers", Criticality.MINOR, failure(0.01, 60.0, Severity.LOW)),
            ],
            years=3,
        )
        assert outcome.score is not None
        assert outcome.band is not None
        assert outcome.coverage == 1.0
        # Every contributing component is reported with its own number.
        assert {entry.slug for entry in outcome.components} == {"panel", "psu", "speakers"}
        assert outcome.drivers
        # The panel dominates: highest cost, highest severity, critical part.
        assert outcome.components[0].slug == "panel"

    def test_a_worse_component_raises_the_score(self):
        mild = assess_risk(
            [component("panel", Criticality.CRITICAL, failure(0.01, 100.0, Severity.LOW))], years=3
        )
        severe = assess_risk(
            [component("panel", Criticality.CRITICAL, failure(0.20, 900.0, Severity.CRITICAL))],
            years=3,
        )
        assert severe.score > mild.score

    def test_a_minor_component_moves_the_score_less_than_a_critical_one(self):
        minor = assess_risk(
            [
                component("speakers", Criticality.MINOR, failure(0.20, 900.0, Severity.CRITICAL)),
                component("panel", Criticality.CRITICAL, failure(0.01, 50.0, Severity.LOW)),
            ],
            years=3,
        )
        major = assess_risk(
            [
                component("speakers", Criticality.MINOR, failure(0.01, 50.0, Severity.LOW)),
                component("panel", Criticality.CRITICAL, failure(0.20, 900.0, Severity.CRITICAL)),
            ],
            years=3,
        )
        assert major.score > minor.score

    def test_an_expensive_product_lowers_relative_exposure(self):
        components = [component("panel", Criticality.CRITICAL, failure(0.05, 400.0))]
        cheap = assess_risk(components, years=3, product_price=500.0)
        pricey = assess_risk(components, years=3, product_price=5000.0)
        assert pricey.score < cheap.score

    @pytest.mark.parametrize(
        ("score", "band"),
        [
            (0.0, RiskBand.LOW),
            (24.9, RiskBand.LOW),
            (25.0, RiskBand.MODERATE),
            (50.0, RiskBand.HIGH),
            (75.0, RiskBand.SEVERE),
            (100.0, RiskBand.SEVERE),
        ],
    )
    def test_bands(self, score, band):
        assert risk_band(score) is band


class TestRepairBridge:
    def test_only_fully_quantified_failures_reach_the_economics(self):
        components = [
            component("panel", Criticality.CRITICAL, failure(0.05, 300.0), failure(None, None)),
            component("psu", Criticality.CRITICAL, failure(0.02, None)),
        ]
        modes = to_failure_modes(components)
        assert len(modes) == 1, "an unpriced failure cannot contribute an expected value"
        assert modes[0].annual_probability == 0.05

    def test_slugs_are_unique_across_components(self):
        # Two components can both have a failure of the same name, and the slug
        # keys the economics dict.
        components = [
            component("panel", Criticality.CRITICAL, failure(0.05, 300.0)),
            component("psu", Criticality.CRITICAL, failure(0.02, 100.0)),
        ]
        modes = to_failure_modes(components)
        assert len({mode.slug for mode in modes}) == len(modes)

    def test_coverage_counts_what_is_missing(self):
        components = [
            component("panel", Criticality.CRITICAL, failure(0.05, 300.0)),
            component("psu", Criticality.CRITICAL, failure(None, None)),
            component("speakers", Criticality.MINOR, failure(0.01, None)),
        ]
        report = coverage(components)
        assert report.quantified_components == 1
        assert report.total_components == 3
        assert report.failures_without_cost == 2
        assert 0.0 < report.ratio < 1.0

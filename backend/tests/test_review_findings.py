"""Regressions for the defects a review of the estimate and provider work found.

Each of these was live at some point in this branch. They are grouped here
because they share a theme: an estimate is allowed to be a guess, but it must
never overwrite what was learned, outrank what was cited, or read as a firm
recommendation.
"""

from app.agents.confidence import MAX_MODELLED_CONFIDENCE, determine_evidence_level
from app.agents.risk import MIN_CONFIDENCE_FOR_RECOMMENDATION, compute_economics, decide_verdict
from app.agents.types import CostEvidence, ExtractedFailureMode, ProductIdentity
from app.core.errors import ProviderReason, ProviderUnavailable
from app.schemas.common import EvidenceLevel, ValueOrigin, Verdict
from app.services.llm.registry import LLMRouter
from tests.fakes import FakeLLM
from tests.test_confidence import signals

IDENTITY = ProductIdentity(display_name="Samsung QE55QN70F", confidence=0.9)


class TestModelledEvidenceCannotRecommend:
    def _economics(self, repair_cost: float, price: float):
        modes = [
            ExtractedFailureMode(
                slug="a",
                name="A",
                annual_probability=0.05,
                probability_origin=ValueOrigin.ESTIMATED,
                cost=CostEvidence(
                    minimum=repair_cost,
                    typical=repair_cost,
                    maximum=repair_cost,
                    origin=ValueOrigin.ESTIMATED,
                ),
                confidence=0.4,
            )
        ]
        return compute_economics(modes, years=1, warranty_price=price, currency="EUR")

    def test_invented_numbers_never_produce_a_firm_recommendation(self):
        # Economics that would otherwise be a clear "buy it".
        verdict, reasons = decide_verdict(
            self._economics(1000.0, 20.0),
            confidence=MAX_MODELLED_CONFIDENCE,
            evidence_level=EvidenceLevel.MODELLED,
        )
        assert verdict is not Verdict.RECOMMENDED
        assert verdict is Verdict.NEUTRAL
        assert any("odhad" in reason for reason in reasons)

    def test_the_guarantee_does_not_rest_on_two_constants_matching(self):
        # It held only by coincidence while the cap equalled the threshold, and
        # the comparison there is strict.
        assert MAX_MODELLED_CONFIDENCE <= MIN_CONFIDENCE_FOR_RECOMMENDATION
        verdict, _ = decide_verdict(
            self._economics(1000.0, 20.0),
            confidence=1.0,  # even at full confidence
            evidence_level=EvidenceLevel.MODELLED,
        )
        assert verdict is not Verdict.RECOMMENDED

    def test_sourced_evidence_can_still_recommend(self):
        verdict, _ = decide_verdict(
            self._economics(1000.0, 20.0),
            confidence=0.9,
            evidence_level=EvidenceLevel.VERIFIED,
        )
        assert verdict is Verdict.RECOMMENDED


class TestDerivedCostsAreNotCalledUnsourced:
    def mode(self, origin: ValueOrigin) -> ExtractedFailureMode:
        return ExtractedFailureMode(
            slug="a",
            name="A",
            annual_probability=0.05,
            probability_origin=ValueOrigin.ESTIMATED,
            cost=CostEvidence(minimum=10, typical=20, maximum=30, origin=origin),
            confidence=0.6,
        )

    def test_a_derived_cost_is_partial_not_modelled(self):
        # MODELLED tells the customer none of the figures came from a source,
        # which would contradict the citations shown beside them.
        level = determine_evidence_level(
            [self.mode(ValueOrigin.DERIVED)], signals(("samsung.com", 0.9))
        )
        assert level is EvidenceLevel.PARTIAL

    def test_an_estimated_cost_is_still_modelled(self):
        level = determine_evidence_level(
            [self.mode(ValueOrigin.ESTIMATED)], signals(("samsung.com", 0.9))
        )
        assert level is EvidenceLevel.MODELLED


class TestFaultMemoryExpires:
    def test_a_configuration_fault_does_not_lock_the_product_forever(self, monkeypatch):
        # analysis_available: false disables the only UI that can make the next
        # call, so without an expiry a restored balance is never noticed.
        import app.services.llm.registry as registry

        router = LLMRouter([FakeLLM()])
        router._record_failure(
            ProviderUnavailable("no credit", reason=ProviderReason.QUOTA_EXHAUSTED)
        )
        assert router.configuration_fault is not None
        assert router.status == "failing"

        clock = registry.monotonic() + registry.FAULT_MEMORY_SECONDS + 1
        monkeypatch.setattr(registry, "monotonic", lambda: clock)
        assert router.configuration_fault is None
        assert router.last_failure is None

    async def test_status_reports_ok_once_a_call_has_succeeded(self):
        router = LLMRouter([FakeLLM()])
        assert router.status == "unknown"
        await router.complete_json(system="s", user="u", schema={"properties": {"queries": {}}})
        assert router.status == "ok"

"""Provider selection with automatic failover."""

from time import monotonic
from typing import Any

from app.core.config import Settings
from app.core.errors import ProviderReason, ProviderUnavailable
from app.core.logging import get_logger
from app.services.llm.anthropic_client import AnthropicProvider
from app.services.llm.base import LLMProvider, UnavailableLLM
from app.services.llm.openai_client import OpenAIProvider

logger = get_logger(__name__)

_NO_PROVIDER = (
    "No language model is configured. Set ANTHROPIC_API_KEY (preferred) or OPENAI_API_KEY."
)

# How long a fault is treated as current. Long enough that a customer is not sent
# into an analysis that cannot work, short enough that a restored key or a topped
# up balance is noticed without restarting the process.
FAULT_MEMORY_SECONDS = 120.0


class LLMRouter(LLMProvider):
    """Tries providers in order and falls through on availability errors."""

    name = "router"

    def __init__(self, providers: list[LLMProvider]) -> None:
        self._providers = [p for p in providers if p.configured]
        self._fallback = UnavailableLLM(_NO_PROVIDER)
        # Remembered so the system can report that it is broken before a customer
        # spends a minute finding out. A key that is wrong is wrong every time, so
        # one observed failure is enough to know; a success clears it.
        self._last_failure: ProviderUnavailable | None = None
        self._failed_at = 0.0
        self._succeeded = False

    @property
    def configured(self) -> bool:
        return bool(self._providers)

    @property
    def provider_names(self) -> list[str]:
        return [p.name for p in self._providers]

    @property
    def last_failure(self) -> ProviderUnavailable | None:
        """The remembered failure, or None once it has gone stale.

        The memory expires because a configuration fault disables the very form
        that would produce the next call: without an expiry, restoring credit or
        fixing a key could not be noticed until the process restarted.
        """
        if self._last_failure is None:
            return None
        if monotonic() - self._failed_at > FAULT_MEMORY_SECONDS:
            return None
        return self._last_failure

    @property
    def status(self) -> str:
        """unknown before any call, ok after a good one, failing while a fault stands."""
        if self.last_failure is not None:
            return "failing"
        return "ok" if self._succeeded else "unknown"

    @property
    def configuration_fault(self) -> ProviderUnavailable | None:
        """The last failure, but only if an operator has to change something.

        A rate limit or an upstream outage clears on its own and must not put the
        product into a "misconfigured" state.
        """
        failure = self.last_failure
        if failure is not None and failure.reason.is_configuration:
            return failure
        return None

    def _record_failure(self, failure: ProviderUnavailable) -> None:
        self._last_failure = failure
        self._failed_at = monotonic()

    async def _dispatch(self, method: str, **kwargs: Any) -> Any:
        if not self._providers:
            # Recorded like any other failure: "no key at all" is something we
            # know, and reporting it as "unknown" would be untrue.
            try:
                return await getattr(self._fallback, method)(**kwargs)
            except ProviderUnavailable as exc:
                self._record_failure(exc)
                raise
        failures: list[ProviderUnavailable] = []
        for provider in self._providers:
            try:
                result = await getattr(provider, method)(**kwargs)
            except ProviderUnavailable as exc:
                logger.warning(
                    "llm_provider_failed",
                    provider=provider.name,
                    reason=exc.reason.value,
                    error=str(exc),
                )
                failures.append(exc)
            else:
                self._last_failure = None
                self._succeeded = True
                return result
        # A misconfigured key is the useful thing to report even if a later
        # provider failed for a duller reason.
        chosen = next(
            (failure for failure in failures if failure.reason.is_configuration),
            failures[-1] if failures else None,
        )
        if chosen is None:
            chosen = ProviderUnavailable(_NO_PROVIDER, reason=ProviderReason.NOT_CONFIGURED)
        self._record_failure(chosen)
        raise chosen

    async def complete_json(self, **kwargs: Any) -> dict[str, Any]:
        return await self._dispatch("complete_json", **kwargs)

    async def complete_text(self, **kwargs: Any) -> str:
        return await self._dispatch("complete_text", **kwargs)


def build_llm_router(settings: Settings) -> LLMRouter:
    return LLMRouter([AnthropicProvider(settings), OpenAIProvider(settings)])

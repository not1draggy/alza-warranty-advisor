"""Liveness, readiness and capability reporting."""

from typing import Any

import sqlalchemy as sa
from fastapi import APIRouter, Response, status

from app.api.deps import CacheDep, EmbeddingsDep, LLMDep, SearchDep, SessionDep, SettingsDep

router = APIRouter(tags=["system"])


@router.get("/health", summary="Liveness probe")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", summary="Readiness probe")
async def ready(session: SessionDep, cache: CacheDep, response: Response) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    try:
        await session.execute(sa.text("SELECT 1"))
        checks["database"] = True
    except Exception:  # readiness reports, it does not raise
        checks["database"] = False
    checks["cache"] = await cache.ping()

    ready_now = checks["database"]
    if not ready_now:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {"status": "ready" if ready_now else "degraded", "checks": checks}


@router.get("/capabilities", summary="Which providers are configured")
async def capabilities(
    settings: SettingsDep,
    llm: LLMDep,
    search: SearchDep,
    embeddings: EmbeddingsDep,
) -> dict[str, Any]:
    """Lets the UI tell the user honestly what the system can and cannot do.

    Reports provider names and failure reasons only — never keys. A key being
    present is not the same as a key that works, so this also reports what
    happened on the last call: "configured" alone would have the interface invite
    a customer to run an analysis that cannot succeed.
    """
    fault = llm.configuration_fault
    llm_block: dict[str, Any] = {
        "configured": llm.configured,
        "providers": llm.provider_names,
        # unknown until a call has been made; ok or failing afterwards.
        "status": "unknown" if llm.last_failure is None else "failing",
    }
    if llm.last_failure is not None:
        llm_block["problem"] = {
            "reason": llm.last_failure.reason.value,
            "detail": str(llm.last_failure),
            "needs_configuration": llm.last_failure.reason.is_configuration,
        }

    return {
        "environment": settings.environment,
        "llm": llm_block,
        "search": {"configured": search.configured, "providers": search.provider_names},
        "embeddings": {"configured": embeddings.configured},
        # A transient outage leaves this true: it clears on its own, and blocking
        # the form would outlast the problem.
        "analysis_available": llm.configured and search.configured and fault is None,
    }

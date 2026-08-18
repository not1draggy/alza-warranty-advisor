"""Shared helpers for turning retrieved evidence into analysable input.

Component analysis is what reads the evidence now; what remains here is the
formatting handed to the model and the clamps applied to whatever comes back.
Both are used from more than one place, so they live apart from any one agent.
"""

import re

from app.agents.guard import sanitise_evidence
from app.core.logging import get_logger
from app.services.rag import RetrievedChunk

logger = get_logger(__name__)

MAX_EVIDENCE_ITEMS = 14
MAX_CHARS_PER_ITEM = 1800
_SLUG = re.compile(r"[^a-z0-9]+")

# Guard rails on model output. A failure mode that is almost certain every single
# year is not a failure mode, it is a defect recall; cap it so one bad number cannot
# swamp the recommendation.
MAX_ANNUAL_PROBABILITY = 0.35
MAX_TYPICAL_COST = 100_000.0


def slugify(value: str) -> str:
    """Stable identifier for a failure mode, from its slug or its name."""
    return _SLUG.sub("-", value.lower()).strip("-")


def _format_evidence(chunks: list[RetrievedChunk]) -> str:
    blocks = []
    for index, chunk in enumerate(chunks[:MAX_EVIDENCE_ITEMS]):
        text = sanitise_evidence(chunk.content, max_chars=MAX_CHARS_PER_ITEM)
        blocks.append(
            f"[{index}] source_type={chunk.source_type.value} "
            f"quality={chunk.quality_score:.2f} domain={chunk.source_domain}\n{text}"
        )
    return "\n\n".join(blocks)

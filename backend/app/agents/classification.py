"""What kind of product this is, and what it is built from.

Category and technology decide which components are even worth asking about, so
this runs before any component analysis. It is deterministic first: the category
of "Samsung QE55S85F, Televízor, OLED" is not a judgement call, and a keyword pass
costs nothing and cannot fail when a provider is down. The model is asked only
when the deterministic pass cannot place the product.

Nothing here invents failure data. It answers "what is this and how is it built",
which is a statement about the product, not about how often it breaks.
"""

import re

from app.agents.prompts import CLASSIFICATION_SCHEMA, CLASSIFICATION_SYSTEM
from app.agents.types import ProductClassification, ProductIdentity
from app.core.errors import ProviderUnavailable
from app.core.logging import get_logger
from app.schemas.common import ProductCategory
from app.services.llm.base import LLMProvider

logger = get_logger(__name__)

# Matched against the identified category, the display name and the spec values.
# Slovak, Czech and English terms, because the evidence and the identity can be in
# any of them.
_CATEGORY_KEYWORDS: dict[ProductCategory, tuple[str, ...]] = {
    ProductCategory.TELEVISION: ("televíz", "televiz", "television", " tv", "tv ", "smart tv"),
    ProductCategory.MONITOR: ("monitor", "displej pc", "gaming monitor"),
    ProductCategory.LAPTOP: ("notebook", "laptop", "macbook", "ultrabook", "chromebook"),
    ProductCategory.SMARTPHONE: ("smartfón", "smartphone", "mobilný telefón", "iphone", "telefón"),
    ProductCategory.WASHING_MACHINE: ("práčka", "pracka", "washing machine", "washer", "pračka"),
    ProductCategory.DISHWASHER: ("umývačka", "umyvacka", "dishwasher", "myčka"),
    ProductCategory.REFRIGERATOR: ("chladnička", "chladnicka", "refrigerator", "fridge", "lednice"),
    ProductCategory.OVEN: ("rúra", "trouba", "oven", "sporák", "pecka"),
    ProductCategory.VACUUM_CLEANER: ("vysávač", "vysavac", "vacuum", "robotický vysávač"),
    ProductCategory.COFFEE_MACHINE: ("kávovar", "kavovar", "coffee machine", "espresso"),
    ProductCategory.HEADPHONES: ("slúchadlá", "sluchatka", "headphone", "earbud", "slúchadlo"),
    ProductCategory.GAME_CONSOLE: ("konzola", "console", "playstation", "xbox", "nintendo"),
}

# Technology markers worth detecting because they change the parts list or the way
# a part fails. Order matters: the more specific term wins.
#
# Grouped by the categories they can apply to. "LED" is a short string that turns
# up in all sorts of places, and a washing machine described as LED technology is
# nonsense that would then be shown to a customer.
_DISPLAY_CATEGORIES = frozenset(
    {
        ProductCategory.TELEVISION,
        ProductCategory.MONITOR,
        ProductCategory.LAPTOP,
        ProductCategory.SMARTPHONE,
    }
)
_APPLIANCE_CATEGORIES = frozenset(
    {
        ProductCategory.WASHING_MACHINE,
        ProductCategory.DISHWASHER,
        ProductCategory.REFRIGERATOR,
        ProductCategory.OVEN,
    }
)

_DISPLAY_TECHNOLOGY: tuple[tuple[str, str], ...] = (
    ("qd-oled", "QD-OLED"),
    ("neo qled", "Neo QLED"),
    ("qled", "QLED"),
    ("oled", "OLED"),
    ("mini-led", "Mini-LED"),
    ("miniled", "Mini-LED"),
    ("micro led", "MicroLED"),
    ("nanocell", "NanoCell"),
    ("lcd", "LCD"),
    ("led", "LED"),
)

_APPLIANCE_TECHNOLOGY: tuple[tuple[str, str], ...] = (
    ("heat pump", "tepelné čerpadlo"),
    ("tepelné čerpadlo", "tepelné čerpadlo"),
    ("inverter", "invertorový motor"),
    ("invertor", "invertorový motor"),
    ("direct drive", "priamy pohon"),
)

_MODEL_HINTS: tuple[tuple[re.Pattern[str], ProductCategory], ...] = (
    # Samsung/LG television model numbers: QE55S85F, OLED55C3, UE75NU8000.
    (re.compile(r"\b(?:qe|ue|oled|kd|xr|tq)\d{2}\b", re.IGNORECASE), ProductCategory.TELEVISION),
)


class ClassificationAgent:
    def __init__(self, llm: LLMProvider) -> None:
        self._llm = llm

    async def classify(
        self, identity: ProductIdentity, *, query: str | None = None
    ) -> ProductClassification:
        # The customer's own words are checked first and win outright. When
        # identification is wrong, everything derived from it is wrong too, and a
        # query saying "práčka" is better evidence than an identity saying
        # "Televízor" — matching them together would just let the identity's
        # mistake through on keyword ordering.
        haystack = _haystack(identity, query)
        category = _category_from_keywords((query or "").lower()) or _category_from_keywords(
            haystack
        )
        technology = _technology_from_keywords(haystack, category)

        if category is not None:
            return ProductClassification(
                category=category,
                technology=technology,
                architecture_notes=None,
                # Keyword agreement on an explicit category is about as certain as
                # this step gets; the model's own identification confidence caps it.
                confidence=min(0.9, max(0.5, identity.confidence)),
            )

        return await self._ask_model(identity, fallback_technology=technology)

    async def _ask_model(
        self, identity: ProductIdentity, *, fallback_technology: str | None
    ) -> ProductClassification:
        prompt = (
            f"PRODUCT: {identity.search_name}\n"
            f"REPORTED CATEGORY: {identity.category or 'unknown'}\n"
            f"SPECIFICATIONS: {identity.specifications or 'none'}\n\n"
            "Classify this product."
        )
        try:
            payload = await self._llm.complete_json(
                system=CLASSIFICATION_SYSTEM,
                user=prompt,
                schema=CLASSIFICATION_SCHEMA,
                max_tokens=500,
                effort="low",
            )
        except ProviderUnavailable as exc:
            logger.warning("classification_unavailable", error=str(exc))
            # OTHER still yields a usable, if shallow, component list.
            return ProductClassification(
                category=ProductCategory.OTHER,
                technology=fallback_technology,
                confidence=0.0,
            )

        raw_category = str(payload.get("category") or "").strip().lower()
        try:
            category = ProductCategory(raw_category)
        except ValueError:
            category = ProductCategory.OTHER

        technology = str(payload.get("technology") or "").strip() or fallback_technology
        notes = str(payload.get("architecture_notes") or "").strip() or None
        confidence = payload.get("confidence")

        return ProductClassification(
            category=category,
            technology=technology,
            architecture_notes=notes,
            confidence=_ratio(confidence),
        )


def _haystack(identity: ProductIdentity, query: str | None = None) -> str:
    parts = [
        query or "",
        identity.display_name,
        identity.category or "",
        identity.model_number or "",
        " ".join(identity.specifications.values()),
        " ".join(identity.aliases),
    ]
    return " ".join(parts).lower()


def _category_from_keywords(haystack: str) -> ProductCategory | None:
    for category, keywords in _CATEGORY_KEYWORDS.items():
        if any(keyword in haystack for keyword in keywords):
            return category
    for pattern, category in _MODEL_HINTS:
        if pattern.search(haystack):
            return category
    return None


def _technology_from_keywords(haystack: str, category: ProductCategory | None) -> str | None:
    """The build technology, but only one that can apply to this kind of product."""
    patterns: tuple[tuple[str, str], ...] = ()
    if category is None:
        patterns = _DISPLAY_TECHNOLOGY + _APPLIANCE_TECHNOLOGY
    elif category in _DISPLAY_CATEGORIES:
        patterns = _DISPLAY_TECHNOLOGY
    elif category in _APPLIANCE_CATEGORIES:
        patterns = _APPLIANCE_TECHNOLOGY

    for needle, label in patterns:
        if needle in haystack:
            return label
    return None


def _ratio(value: object) -> float:
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, number))

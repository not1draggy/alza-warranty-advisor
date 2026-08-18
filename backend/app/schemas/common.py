"""Shared schema primitives."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class DomainModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)


class Verdict(StrEnum):
    RECOMMENDED = "recommended"
    NEUTRAL = "neutral"
    NOT_RECOMMENDED = "not_recommended"
    # We looked and found nothing usable.
    INSUFFICIENT_EVIDENCE = "insufficient_evidence"
    # We could not look at all: the analysis model is missing or misconfigured.
    # Distinct from the above because only one of them is the customer's problem.
    SERVICE_UNAVAILABLE = "service_unavailable"


class EvidenceLevel(StrEnum):
    """How much of the answer rests on retrieved facts versus modelling."""

    VERIFIED = "verified"  # multiple independent, high-quality sources agree
    PARTIAL = "partial"  # some sourced facts, some modelled values
    MODELLED = "modelled"  # category baselines only, clearly labelled
    NONE = "none"  # nothing retrievable; we refuse to guess


class ConfidenceBand(StrEnum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class RiskBand(StrEnum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    SEVERE = "severe"


class ProductCategory(StrEnum):
    """Product families that have genuinely different component architectures."""

    TELEVISION = "television"
    LAPTOP = "laptop"
    SMARTPHONE = "smartphone"
    WASHING_MACHINE = "washing_machine"
    DISHWASHER = "dishwasher"
    REFRIGERATOR = "refrigerator"
    OVEN = "oven"
    VACUUM_CLEANER = "vacuum_cleaner"
    COFFEE_MACHINE = "coffee_machine"
    MONITOR = "monitor"
    HEADPHONES = "headphones"
    GAME_CONSOLE = "game_console"
    OTHER = "other"


class Criticality(StrEnum):
    """How much of the product a component takes with it when it fails."""

    CRITICAL = "critical"  # product unusable, often uneconomic to repair
    MAJOR = "major"  # a core function is lost
    MINOR = "minor"  # inconvenience, product still usable


class Severity(StrEnum):
    """How bad one particular failure is when it happens."""

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class SourceType(StrEnum):
    MANUFACTURER = "manufacturer"
    AUTHORIZED_SERVICE = "authorized_service"
    REPAIR_PROFESSIONAL = "repair_professional"
    PARTS_CATALOG = "parts_catalog"
    RELIABILITY_REPORT = "reliability_report"
    COMMUNITY = "community"
    RETAILER = "retailer"
    UNKNOWN = "unknown"


class ValueOrigin(StrEnum):
    """Explicit provenance marker attached to every number we display."""

    SOURCED = "sourced"  # taken from a cited document
    DERIVED = "derived"  # computed from sourced values
    ESTIMATED = "estimated"  # model assumption, no direct source

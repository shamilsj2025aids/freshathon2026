from __future__ import annotations

from typing import Any

CUSTOMER_FAMILIES: tuple[str, str, str] = ("budget", "premium", "impulsive")
CUSTOMER_ARCHETYPES: tuple[str, ...] = (
    "deal_hunter",
    "careful_planner",
    "essentials_guardian",
    "quality_seeker",
    "brand_loyalist",
    "convenience_buyer",
    "trend_chaser",
    "aspirational_buyer",
)

CANONICAL_ARCHETYPE_BY_FAMILY: dict[str, str] = {
    "budget": "deal_hunter",
    "premium": "quality_seeker",
    "impulsive": "trend_chaser",
}

CUSTOMER_TYPE_FAMILIES: dict[str, str] = {
    "budget": "budget",
    "premium": "premium",
    "impulsive": "impulsive",
    "deal_hunter": "budget",
    "careful_planner": "budget",
    "essentials_guardian": "budget",
    "quality_seeker": "premium",
    "brand_loyalist": "premium",
    "convenience_buyer": "premium",
    "trend_chaser": "impulsive",
    "aspirational_buyer": "impulsive",
}

FAMILY_ARCHETYPE_SPLITS: dict[str, dict[str, float]] = {
    "budget": {
        "deal_hunter": 0.38,
        "careful_planner": 0.34,
        "essentials_guardian": 0.28,
    },
    "premium": {
        "quality_seeker": 0.4,
        "brand_loyalist": 0.28,
        "convenience_buyer": 0.32,
    },
    "impulsive": {
        "trend_chaser": 0.52,
        "aspirational_buyer": 0.48,
    },
}

DEFAULT_FAMILY_DISTRIBUTION: dict[str, float] = {
    "budget": 0.4,
    "premium": 0.23,
    "impulsive": 0.37,
}

ARCHETYPE_DISTRIBUTION: dict[str, float] = {
    archetype: DEFAULT_FAMILY_DISTRIBUTION[family] * split
    for family, archetypes in FAMILY_ARCHETYPE_SPLITS.items()
    for archetype, split in archetypes.items()
}

ALL_KNOWN_CUSTOMER_TYPES: tuple[str, ...] = (*CUSTOMER_FAMILIES, *CUSTOMER_ARCHETYPES)


def normalize_customer_family(customer_type: Any) -> str:
    normalized = str(customer_type or "").strip().lower()
    return CUSTOMER_TYPE_FAMILIES.get(normalized, "budget")


def normalize_customer_type(customer_type: Any) -> str:
    normalized = str(customer_type or "").strip().lower()
    if normalized in CUSTOMER_ARCHETYPES:
        return normalized
    family = normalize_customer_family(normalized)
    return CANONICAL_ARCHETYPE_BY_FAMILY[family]


def split_family_weights(weights: tuple[float, float, float]) -> list[float]:
    archetype_weights: list[float] = []
    for family, family_weight in zip(CUSTOMER_FAMILIES, weights):
        splits = FAMILY_ARCHETYPE_SPLITS[family]
        for archetype in CUSTOMER_ARCHETYPES:
            if archetype in splits:
                archetype_weights.append(float(family_weight) * float(splits[archetype]))

    total = sum(archetype_weights)
    if total <= 0:
        return [1.0 / len(CUSTOMER_ARCHETYPES)] * len(CUSTOMER_ARCHETYPES)
    return [weight / total for weight in archetype_weights]


def is_known_customer_type(customer_type: Any) -> bool:
    normalized = str(customer_type or "").strip().lower()
    return normalized in ALL_KNOWN_CUSTOMER_TYPES

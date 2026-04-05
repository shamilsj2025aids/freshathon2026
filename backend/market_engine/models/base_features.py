from __future__ import annotations

import re
from typing import Any

import pandas as pd

from market_engine.customer_types import normalize_customer_type

FEATURE_VERSION = 7
FEATURE_COLUMNS = [
    "price",
    "discount",
    "customer_type",
    "product_category",
    "price_to_budget_ratio",
    "price_to_reference_ratio",
    "high_ticket_flag",
    "review_score",
    "brand_trust_score",
    "shipping_days",
    "shipping_cost_ratio",
    "social_proof",
    "scarcity_index",
    "seasonal_multiplier",
    "consideration_friction",
    "purchase_count",
    "satisfaction",
    "deal_hunger",
    "price_sensitivity",
]
CATEGORICAL_FEATURES = ["customer_type", "product_category"]
NUMERIC_FEATURES = [column for column in FEATURE_COLUMNS if column not in CATEGORICAL_FEATURES]

TYPE_DEFAULTS: dict[str, dict[str, float]] = {
    "deal_hunter": {
        "budget": 230.0,
        "budget_std": 75.0,
        "reference_multiplier": 0.68,
        "deal_hunger": 0.74,
        "price_sensitivity": 0.97,
        "satisfaction": 0.55,
    },
    "careful_planner": {
        "budget": 320.0,
        "budget_std": 95.0,
        "reference_multiplier": 0.71,
        "deal_hunger": 0.48,
        "price_sensitivity": 0.78,
        "satisfaction": 0.58,
    },
    "essentials_guardian": {
        "budget": 200.0,
        "budget_std": 60.0,
        "reference_multiplier": 0.62,
        "deal_hunger": 0.42,
        "price_sensitivity": 0.94,
        "satisfaction": 0.52,
    },
    "quality_seeker": {
        "budget": 1550.0,
        "budget_std": 430.0,
        "reference_multiplier": 0.84,
        "deal_hunger": 0.33,
        "price_sensitivity": 0.41,
        "satisfaction": 0.64,
    },
    "brand_loyalist": {
        "budget": 1350.0,
        "budget_std": 380.0,
        "reference_multiplier": 0.81,
        "deal_hunger": 0.29,
        "price_sensitivity": 0.38,
        "satisfaction": 0.66,
    },
    "convenience_buyer": {
        "budget": 1650.0,
        "budget_std": 480.0,
        "reference_multiplier": 0.79,
        "deal_hunger": 0.24,
        "price_sensitivity": 0.32,
        "satisfaction": 0.62,
    },
    "trend_chaser": {
        "budget": 540.0,
        "budget_std": 170.0,
        "reference_multiplier": 0.74,
        "deal_hunger": 0.52,
        "price_sensitivity": 0.55,
        "satisfaction": 0.51,
    },
    "aspirational_buyer": {
        "budget": 760.0,
        "budget_std": 210.0,
        "reference_multiplier": 0.83,
        "deal_hunger": 0.58,
        "price_sensitivity": 0.64,
        "satisfaction": 0.56,
    },
}

CATEGORY_DEFAULTS: dict[str, dict[str, float]] = {
    "electronics": {
        "review_score": 0.71,
        "brand_trust_score": 0.69,
        "shipping_days": 3.0,
        "shipping_cost_ratio": 0.021,
        "consideration_friction": 0.1,
        "high_ticket_threshold": 410.0,
    },
    "home_living": {
        "review_score": 0.65,
        "brand_trust_score": 0.62,
        "shipping_days": 4.3,
        "shipping_cost_ratio": 0.048,
        "consideration_friction": 0.08,
        "high_ticket_threshold": 220.0,
    },
    "beauty_personal_care": {
        "review_score": 0.68,
        "brand_trust_score": 0.64,
        "shipping_days": 2.4,
        "shipping_cost_ratio": 0.03,
        "consideration_friction": 0.03,
        "high_ticket_threshold": 105.0,
    },
    "essentials": {
        "review_score": 0.61,
        "brand_trust_score": 0.58,
        "shipping_days": 2.0,
        "shipping_cost_ratio": 0.024,
        "consideration_friction": 0.02,
        "high_ticket_threshold": 72.0,
    },
    "fashion_accessories": {
        "review_score": 0.65,
        "brand_trust_score": 0.62,
        "shipping_days": 2.8,
        "shipping_cost_ratio": 0.032,
        "consideration_friction": 0.055,
        "high_ticket_threshold": 155.0,
    },
    "sports_outdoor": {
        "review_score": 0.64,
        "brand_trust_score": 0.6,
        "shipping_days": 3.1,
        "shipping_cost_ratio": 0.031,
        "consideration_friction": 0.05,
        "high_ticket_threshold": 145.0,
    },
    "office_school": {
        "review_score": 0.66,
        "brand_trust_score": 0.63,
        "shipping_days": 2.6,
        "shipping_cost_ratio": 0.024,
        "consideration_friction": 0.03,
        "high_ticket_threshold": 115.0,
    },
    "baby_kids": {
        "review_score": 0.7,
        "brand_trust_score": 0.68,
        "shipping_days": 2.9,
        "shipping_cost_ratio": 0.029,
        "consideration_friction": 0.07,
        "high_ticket_threshold": 170.0,
    },
    "general": {
        "review_score": 0.59,
        "brand_trust_score": 0.57,
        "shipping_days": 3.5,
        "shipping_cost_ratio": 0.04,
        "consideration_friction": 0.05,
        "high_ticket_threshold": 200.0,
    },
}

CATEGORY_ALIASES: dict[str, str] = {
    "electronics_tech": "electronics",
    "tech": "electronics",
    "home_kitchen_living": "home_living",
    "home": "home_living",
    "home_kitchen": "home_living",
    "beauty": "beauty_personal_care",
    "essentials_daily_use": "essentials",
    "daily_use": "essentials",
    "sports": "sports_outdoor",
    "outdoor": "sports_outdoor",
    "sports_fitness": "sports_outdoor",
    "office": "office_school",
    "school": "office_school",
    "office_setup": "office_school",
    "study_office": "office_school",
    "baby": "baby_kids",
    "baby_parenting": "baby_kids",
}

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "electronics": (
        "macbook",
        "laptop",
        "tablet",
        "phone",
        "smartphone",
        "iphone",
        "galaxy",
        "pixel",
        "headphone",
        "earbud",
        "speaker",
        "audio",
        "tech",
        "camera",
        "gaming",
        "monitor",
        "keyboard",
        "mouse",
        "charger",
        "adapter",
        "computer",
        "desktop",
        "webcam",
        "wearable",
        "smartwatch",
        "earphones",
        "informatica",
    ),
    "home_living": (
        "cama",
        "mesa",
        "banho",
        "bed",
        "blanket",
        "comforter",
        "towel",
        "chair",
        "sofa",
        "table",
        "furniture",
        "kitchen",
        "appliance",
        "cooker",
        "cookware",
        "mixer",
        "grinder",
        "air fryer",
        "living",
        "home",
        "decor",
        "storage",
        "organizer",
        "bedsheet",
        "bedding",
    ),
    "beauty_personal_care": (
        "beauty",
        "perfume",
        "skincare",
        "skin care",
        "makeup",
        "shampoo",
        "serum",
        "cream",
        "soap",
        "lotion",
        "cleanser",
        "wash",
        "beleza",
        "personal care",
    ),
    "essentials": (
        "grocery",
        "food",
        "daily",
        "essential",
        "essentials",
        "detergent",
        "toothpaste",
        "tea",
        "coffee",
        "snack",
        "household",
        "consumable",
        "wipes",
        "soap refill",
    ),
    "fashion_accessories": (
        "fashion",
        "shoe",
        "sneaker",
        "bag",
        "wallet",
        "belt",
        "watch",
        "jewelry",
        "accessory",
        "acessorios",
        "wear",
        "travel bag",
        "backpack",
        "duffel",
        "luggage",
    ),
    "sports_outdoor": (
        "football",
        "soccer",
        "basketball",
        "cricket",
        "badminton",
        "tennis",
        "volleyball",
        "baseball",
        "racket",
        "racquet",
        "bat",
        "ball",
        "goalkeeper",
        "cleats",
        "sports",
        "outdoor",
        "training",
        "fitness",
        "gym",
        "yoga",
        "dumbbell",
        "workout",
        "resistance",
        "roller skating",
        "skateboard",
        "helmet",
        "camping",
        "hiking",
        "hydration",
    ),
    "office_school": (
        "office",
        "school",
        "study",
        "student",
        "stationery",
        "notebook",
        "pen",
        "pencil",
        "marker",
        "highlighter",
        "stapler",
        "folder",
        "binder",
        "desk",
        "printer",
        "label",
        "file",
        "eraser",
        "sharpener",
        "paper",
        "organizer",
        "whiteboard",
        "postage",
    ),
    "baby_kids": (
        "baby",
        "infant",
        "toddler",
        "newborn",
        "diaper",
        "feeding bottle",
        "feeder",
        "nursing",
        "pacifier",
        "stroller",
        "crib",
        "nursery",
        "baby lotion",
        "baby wash",
        "wipes",
        "pampers",
        "parenting",
    ),
}


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _safe_float(value: Any, default: float) -> float:
    try:
        if value is None or value == "":
            return default
        result = float(value)
    except (TypeError, ValueError):
        return default
    if pd.isna(result):
        return default
    return result


def _seasonal_multiplier_from_context(context_key: Any) -> float:
    context = str(context_key or "")
    mapping = {
        "season:b0": 0.9,
        "season:b1": 0.97,
        "season:b2": 1.01,
        "season:b3": 1.07,
        "season:b4": 1.14,
    }
    for band, multiplier in mapping.items():
        if band in context:
            return multiplier
    return 1.0


def _phrase_present(raw_text: str, phrase: str) -> bool:
    pattern = rf"(^|[^a-z0-9]){re.escape(str(phrase).lower())}([^a-z0-9]|$)"
    return bool(re.search(pattern, raw_text))


def _category_score(tokens: str, category: str) -> float:
    score = 0.0
    for keyword in CATEGORY_KEYWORDS.get(category, ()):
        if _phrase_present(tokens, keyword):
            score += 1.0 if " " not in keyword else 1.75
    alias_hits = [
        alias
        for alias, mapped in CATEGORY_ALIASES.items()
        if mapped == category and _phrase_present(tokens, alias.replace("_", " "))
    ]
    score += len(alias_hits) * 0.9
    return score


def normalize_product_category(*, product_name: str | None = None, raw_category: str | None = None) -> str:
    normalized = " ".join([str(product_name or "").lower(), str(raw_category or "").lower()])
    normalized = normalized.replace("-", " ").replace("_", " ")
    raw_text = str(raw_category or "").lower().replace("-", " ").replace("_", " ").strip()
    if not normalized.strip():
        return "general"

    structured_prefix_map = {
        "electronics": "electronics",
        "home": "home_living",
        "beauty": "beauty_personal_care",
        "essentials": "essentials",
        "fashion": "fashion_accessories",
        "sports": "sports_outdoor",
        "office": "office_school",
        "baby": "baby_kids",
    }
    if raw_text:
        for prefix, mapped in structured_prefix_map.items():
            if raw_text.startswith(f"{prefix} >") or raw_text == prefix:
                return mapped

    compact_normalized = normalized.strip()
    if compact_normalized in CATEGORY_DEFAULTS:
        return compact_normalized

    for category in CATEGORY_DEFAULTS:
        category_phrase = category.replace("_", " ")
        if len(category_phrase.split()) > 1 and _phrase_present(normalized, category_phrase):
            return category

    for alias, mapped in CATEGORY_ALIASES.items():
        alias_phrase = alias.replace("_", " ")
        if len(alias_phrase.split()) > 1 and _phrase_present(normalized, alias_phrase):
            return mapped

    scores = {
        category: _category_score(normalized, category)
        for category in (
            "electronics",
            "home_living",
            "beauty_personal_care",
            "essentials",
            "fashion_accessories",
            "sports_outdoor",
            "office_school",
            "baby_kids",
        )
    }

    # Encourage clearer separation for the newly expanded hackathon categories.
    if any(_phrase_present(normalized, keyword) for keyword in ("baby", "infant", "toddler")):
        scores["baby_kids"] += 1.5
    sports_item_keywords = (
        "football",
        "soccer",
        "basketball",
        "cricket",
        "badminton",
        "tennis",
        "volleyball",
        "baseball",
        "racket",
        "racquet",
        "bat",
        "ball",
    )
    office_product_keywords = (
        "desk",
        "pen",
        "pencil",
        "marker",
        "stationery",
        "notebook",
        "printer",
        "folder",
        "binder",
        "eraser",
        "sharpener",
        "whiteboard",
        "label",
        "paper",
    )
    if any(_phrase_present(normalized, keyword) for keyword in sports_item_keywords):
        scores["sports_outdoor"] += 1.8
        if not any(_phrase_present(normalized, keyword) for keyword in office_product_keywords):
            scores["office_school"] -= 0.8
    if any(_phrase_present(normalized, keyword) for keyword in ("office", "school", "stationery", "study", "desk")):
        scores["office_school"] += 1.4
    fashion_item_keywords = (
        "wallet",
        "cardholder",
        "card holder",
        "belt",
        "watch",
        "sunglasses",
        "sun glasses",
        "eyewear",
        "jewelry",
        "bracelet",
        "necklace",
        "ring",
        "pendant",
        "purse",
    )
    if any(_phrase_present(normalized, keyword) for keyword in fashion_item_keywords):
        scores["fashion_accessories"] += 1.9
        scores["essentials"] -= 0.8
        scores["office_school"] -= 0.4

    best_category = max(scores, key=scores.get)
    if scores[best_category] >= 1.0:
        return best_category
    return "general"


def build_base_feature_row(
    *,
    price: Any,
    discount: Any,
    customer_type: Any,
    budget: Any,
    reference_price: Any | None = None,
    product_name: str | None = None,
    product_category: str | None = None,
    review_score: Any | None = None,
    brand_trust_score: Any | None = None,
    shipping_days: Any | None = None,
    shipping_cost: Any | None = None,
    social_proof: Any | None = None,
    scarcity_index: Any | None = None,
    seasonal_multiplier: Any | None = None,
    consideration_friction: Any | None = None,
    purchase_count: Any | None = None,
    satisfaction: Any | None = None,
    deal_hunger: Any | None = None,
    price_sensitivity: Any | None = None,
    context_key: Any | None = None,
) -> dict[str, float | str]:
    normalized_type = normalize_customer_type(customer_type)
    type_defaults = TYPE_DEFAULTS[normalized_type]
    normalized_category = normalize_product_category(product_name=product_name, raw_category=product_category)
    category_defaults = CATEGORY_DEFAULTS[normalized_category]

    market_price = max(_safe_float(price, 1.0), 1.0)
    market_discount = _clip(_safe_float(discount, 0.0), 0.0, 80.0)
    effective_price = market_price * (1 - market_discount / 100)
    effective_price = max(effective_price, 1.0)
    buyer_budget = max(_safe_float(budget, type_defaults["budget"]), 1.0)
    reference_anchor = max(
        _safe_float(reference_price, buyer_budget * type_defaults["reference_multiplier"]),
        1.0,
    )
    shipping_days_value = max(_safe_float(shipping_days, category_defaults["shipping_days"]), 0.0)
    shipping_cost_value = max(
        _safe_float(shipping_cost, effective_price * category_defaults["shipping_cost_ratio"]),
        0.0,
    )
    seasonal_multiplier_value = _safe_float(
        seasonal_multiplier,
        _seasonal_multiplier_from_context(context_key),
    )
    price_to_budget_ratio = effective_price / buyer_budget
    price_to_reference_ratio = effective_price / reference_anchor

    return {
        "price": round(market_price, 2),
        "discount": round(market_discount, 2),
        "customer_type": normalized_type,
        "product_category": normalized_category,
        "price_to_budget_ratio": round(price_to_budget_ratio, 4),
        "price_to_reference_ratio": round(price_to_reference_ratio, 4),
        "high_ticket_flag": float(
            effective_price >= category_defaults["high_ticket_threshold"]
            or (normalized_category == "electronics" and effective_price >= 320)
        ),
        "review_score": round(_clip(_safe_float(review_score, category_defaults["review_score"]), 0.15, 0.99), 4),
        "brand_trust_score": round(
            _clip(_safe_float(brand_trust_score, category_defaults["brand_trust_score"]), 0.15, 0.99),
            4,
        ),
        "shipping_days": round(min(shipping_days_value, 14.0), 2),
        "shipping_cost_ratio": round(
            _clip(shipping_cost_value / max(effective_price, 1.0), 0.0, 0.35),
            4,
        ),
        "social_proof": round(_clip(_safe_float(social_proof, 0.35), 0.0, 1.0), 4),
        "scarcity_index": round(_clip(_safe_float(scarcity_index, 0.3), 0.0, 1.0), 4),
        "seasonal_multiplier": round(_clip(seasonal_multiplier_value, 0.84, 1.28), 4),
        "consideration_friction": round(
            _clip(
                _safe_float(
                    consideration_friction,
                    category_defaults["consideration_friction"]
                    + (0.03 if effective_price >= category_defaults["high_ticket_threshold"] else 0.0),
                ),
                0.0,
                0.24,
            ),
            4,
        ),
        "purchase_count": round(max(_safe_float(purchase_count, 0.0), 0.0), 2),
        "satisfaction": round(
            _clip(_safe_float(satisfaction, type_defaults["satisfaction"]), 0.05, 0.99),
            4,
        ),
        "deal_hunger": round(
            _clip(_safe_float(deal_hunger, type_defaults["deal_hunger"]), 0.05, 0.99),
            4,
        ),
        "price_sensitivity": round(
            _clip(_safe_float(price_sensitivity, type_defaults["price_sensitivity"]), 0.05, 1.2),
            4,
        ),
    }


def enrich_feedback_frame(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame.copy()

    enriched_rows = [
        build_base_feature_row(
            price=row.get("price"),
            discount=row.get("discount"),
            customer_type=row.get("customer_type"),
            budget=row.get("budget"),
            reference_price=row.get("reference_price"),
            product_name=str(row.get("product_name") or ""),
            product_category=str(row.get("product_category") or row.get("target_category") or ""),
            review_score=row.get("target_review_score", row.get("review_score")),
            brand_trust_score=row.get("target_brand_trust_score", row.get("brand_trust_score")),
            shipping_days=row.get("target_shipping_days", row.get("shipping_days")),
            shipping_cost=row.get("target_shipping_cost", row.get("shipping_cost")),
            social_proof=row.get("social_proof"),
            scarcity_index=row.get("scarcity_index"),
            seasonal_multiplier=row.get("seasonal_multiplier"),
            consideration_friction=row.get("consideration_friction"),
            purchase_count=row.get("purchase_count"),
            satisfaction=row.get("pre_satisfaction", row.get("satisfaction", row.get("post_satisfaction"))),
            deal_hunger=row.get("deal_hunger"),
            price_sensitivity=row.get("price_sensitivity"),
            context_key=row.get("context_key"),
        )
        for row in frame.to_dict(orient="records")
    ]
    enriched = pd.DataFrame(enriched_rows, index=frame.index)
    result = frame.copy()
    for column in FEATURE_COLUMNS:
        result[column] = enriched[column]
    return result

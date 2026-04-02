from __future__ import annotations

from market_engine.models.base_features import normalize_product_category

CATEGORY_PRIORS = {
    "electronics": {
        "label": "Electronics",
        "monthly_seasonality": [0.82, 0.82, 0.9, 0.92, 0.94, 1.0, 1.04, 1.14, 1.22, 1.06, 1.14, 1.12],
        "durability_class": "durable",
        "repurchase_class": "durable",
        "payday_sensitivity": 0.78,
        "festival_uplift": {"holiday_peak": 1.32, "back_to_school": 1.22},
        "price_elasticity_class": "high",
        "durability_score": 0.86,
        "launch_weight": 0.56,
        "fresh_traffic_weight": 0.3,
        "search_weight": 0.72,
        "direct_weight": 0.52,
    },
    "fashion_accessories": {
        "label": "Fashion",
        "monthly_seasonality": [0.78, 0.82, 1.02, 1.06, 1.0, 0.94, 0.96, 1.02, 1.08, 1.04, 1.2, 1.16],
        "durability_class": "fashion",
        "repurchase_class": "fashion",
        "payday_sensitivity": 0.56,
        "festival_uplift": {"holiday_peak": 1.24, "summer_push": 1.16},
        "price_elasticity_class": "medium",
        "durability_score": 0.42,
        "launch_weight": 0.62,
        "fresh_traffic_weight": 0.58,
        "search_weight": 0.44,
        "direct_weight": 0.34,
    },
    "home_living": {
        "label": "Home",
        "monthly_seasonality": [0.98, 1.0, 1.04, 1.02, 1.0, 0.94, 0.94, 0.96, 1.0, 1.02, 1.12, 1.18],
        "durability_class": "durable",
        "repurchase_class": "replenishable",
        "payday_sensitivity": 0.42,
        "festival_uplift": {"holiday_peak": 1.18},
        "price_elasticity_class": "medium",
        "durability_score": 0.8,
        "launch_weight": 0.48,
        "fresh_traffic_weight": 0.34,
        "search_weight": 0.6,
        "direct_weight": 0.4,
    },
    "essentials": {
        "label": "Consumables",
        "monthly_seasonality": [1.0, 1.0, 1.0, 1.0, 1.02, 1.04, 1.04, 1.0, 1.0, 1.0, 1.06, 1.08],
        "durability_class": "consumable",
        "repurchase_class": "consumable",
        "payday_sensitivity": 0.28,
        "festival_uplift": {},
        "price_elasticity_class": "low",
        "durability_score": 0.18,
        "launch_weight": 0.3,
        "fresh_traffic_weight": 0.72,
        "search_weight": 0.66,
        "direct_weight": 0.28,
    },
    "beauty_personal_care": {
        "label": "Beauty",
        "monthly_seasonality": [0.96, 0.98, 1.0, 1.02, 1.04, 1.04, 1.02, 1.04, 1.0, 1.02, 1.08, 1.1],
        "durability_class": "replenishable",
        "repurchase_class": "replenishable",
        "payday_sensitivity": 0.4,
        "festival_uplift": {"holiday_peak": 1.12},
        "price_elasticity_class": "low",
        "durability_score": 0.26,
        "launch_weight": 0.4,
        "fresh_traffic_weight": 0.66,
        "search_weight": 0.62,
        "direct_weight": 0.3,
    },
    "general": {
        "label": "General",
        "monthly_seasonality": [1.0] * 12,
        "durability_class": "durable",
        "repurchase_class": "durable",
        "payday_sensitivity": 0.46,
        "festival_uplift": {"holiday_peak": 1.08},
        "price_elasticity_class": "medium",
        "durability_score": 0.54,
        "launch_weight": 0.5,
        "fresh_traffic_weight": 0.46,
        "search_weight": 0.58,
        "direct_weight": 0.38,
    },
}


DEFAULT_CATEGORY_PRIOR = CATEGORY_PRIORS["general"]


class CategoryPriorRegistry:
    def get(self, category_l2: str) -> dict[str, object]:
        normalized = normalize_product_category(raw_category=category_l2, product_name=category_l2)
        return dict(CATEGORY_PRIORS.get(normalized, DEFAULT_CATEGORY_PRIOR))

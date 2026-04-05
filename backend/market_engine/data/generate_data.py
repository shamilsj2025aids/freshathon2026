from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd

from market_engine.customer_types import CUSTOMER_ARCHETYPES, normalize_customer_family, split_family_weights
from market_engine.models.base_features import (
    CATEGORY_DEFAULTS,
    FEATURE_COLUMNS,
    FEATURE_VERSION,
    TYPE_DEFAULTS,
    build_base_feature_row,
)

CUSTOMER_TYPES = np.array(CUSTOMER_ARCHETYPES)
PRODUCT_CATEGORIES = np.array(
    [
        "electronics",
        "home_living",
        "beauty_personal_care",
        "essentials",
        "fashion_accessories",
        "sports_outdoor",
        "office_school",
        "baby_kids",
        "general",
    ]
)
CATEGORY_PRICE_ANCHORS = {
    "electronics": 420.0,
    "home_living": 185.0,
    "beauty_personal_care": 72.0,
    "essentials": 34.0,
    "fashion_accessories": 118.0,
    "sports_outdoor": 78.0,
    "office_school": 36.0,
    "baby_kids": 92.0,
    "general": 138.0,
}
SCENARIO_CATEGORY_WEIGHTS: dict[str, tuple[float, ...]] = {
    "launch_hype": (0.28, 0.12, 0.12, 0.06, 0.18, 0.08, 0.05, 0.05, 0.06),
    "flash_sale": (0.12, 0.1, 0.14, 0.22, 0.16, 0.08, 0.08, 0.04, 0.06),
    "premium_drop": (0.38, 0.1, 0.08, 0.02, 0.18, 0.08, 0.06, 0.04, 0.06),
    "scarcity_event": (0.24, 0.12, 0.12, 0.06, 0.18, 0.12, 0.06, 0.04, 0.06),
    "social_proof_spike": (0.16, 0.08, 0.18, 0.06, 0.24, 0.12, 0.06, 0.04, 0.06),
    "utility_baseline": (0.06, 0.18, 0.12, 0.22, 0.08, 0.1, 0.14, 0.06, 0.04),
    "competitor_pressure": (0.22, 0.14, 0.1, 0.1, 0.16, 0.08, 0.08, 0.04, 0.08),
    "late_adopter_recovery": (0.18, 0.16, 0.12, 0.1, 0.14, 0.12, 0.08, 0.04, 0.06),
}


def _sigmoid(values: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-values))


def _sample_customer_types(
    rng: np.random.Generator,
    rows: int,
    weights: tuple[float, float, float],
) -> np.ndarray:
    return rng.choice(CUSTOMER_TYPES, size=rows, p=split_family_weights(weights))


def _sample_budgets(rng: np.random.Generator, customer_types: np.ndarray) -> np.ndarray:
    budgets = np.empty(shape=customer_types.shape[0], dtype=float)
    for customer_type in CUSTOMER_TYPES:
        mask = customer_types == customer_type
        count = int(mask.sum())
        if not count:
            continue
        type_defaults = TYPE_DEFAULTS[str(customer_type)]
        budget_mean = type_defaults["budget"]
        budget_std = type_defaults["budget_std"]
        budgets[mask] = rng.normal(budget_mean, budget_std, count)
    return np.clip(budgets, 25, None)


def _sample_product_categories(
    rng: np.random.Generator,
    rows: int,
    scenario: str,
) -> np.ndarray:
    weights = SCENARIO_CATEGORY_WEIGHTS[scenario]
    return rng.choice(PRODUCT_CATEGORIES, size=rows, p=weights)


def _type_bias(customer_types: np.ndarray) -> np.ndarray:
    customer_families = np.array([normalize_customer_family(customer_type) for customer_type in customer_types])
    return np.select(
        [customer_families == "budget", customer_families == "premium", customer_families == "impulsive"],
        [0.16, -0.04, 0.24],
        default=0.0,
    )


def _category_fit(customer_types: np.ndarray, categories: np.ndarray) -> np.ndarray:
    customer_families = np.array([normalize_customer_family(customer_type) for customer_type in customer_types])
    budget_fit = np.where(
        np.isin(categories, ["essentials", "home_living", "general"]),
        0.08,
        np.where(categories == "electronics", -0.05, np.where(categories == "office_school", 0.06, np.where(categories == "baby_kids", 0.05, 0.0))),
    )
    premium_fit = np.where(
        np.isin(categories, ["electronics", "fashion_accessories"]),
        0.09,
        np.where(categories == "essentials", -0.05, np.where(categories == "sports_outdoor", 0.04, 0.0)),
    )
    impulsive_fit = np.where(
        np.isin(categories, ["fashion_accessories", "beauty_personal_care"]),
        0.1,
        np.where(categories == "home_living", -0.03, np.where(categories == "sports_outdoor", 0.06, np.where(categories == "office_school", -0.02, 0.0))),
    )
    return np.select(
        [customer_families == "budget", customer_families == "premium", customer_families == "impulsive"],
        [budget_fit, premium_fit, impulsive_fit],
        default=0.0,
    )


def _scenario_frame(
    scenario: str,
    rows: int,
    rng: np.random.Generator,
    *,
    weights: tuple[float, float, float],
    intercept: float,
    price_multiplier: float,
    discount_center: float,
    discount_spread: float,
    quality_lift: float,
    social_mean: float,
    scarcity_mean: float,
    season_mean: float,
) -> pd.DataFrame:
    customer_types = _sample_customer_types(rng, rows, weights)
    budgets = _sample_budgets(rng, customer_types)
    categories = _sample_product_categories(rng, rows, scenario)
    category_anchors = np.array([CATEGORY_PRICE_ANCHORS[str(category)] for category in categories], dtype=float)
    prices = np.clip(
        category_anchors * price_multiplier + rng.normal(0, category_anchors * 0.16, rows),
        12,
        None,
    )
    discounts = np.clip(rng.normal(discount_center, discount_spread, rows), 0, 70)

    reference_multipliers = np.array(
        [TYPE_DEFAULTS[str(customer_type)]["reference_multiplier"] for customer_type in customer_types],
        dtype=float,
    )
    reference_prices = np.maximum(18.0, budgets * reference_multipliers * rng.uniform(0.92, 1.08, rows))
    purchase_count = np.clip(
        np.array(
            [
                rng.poisson(
                    0.55
                    if normalize_customer_family(customer_type) == "budget"
                    else 0.78
                    if normalize_customer_family(customer_type) == "premium"
                    else 0.68
                )
                for customer_type in customer_types
            ],
            dtype=float,
        ),
        0,
        6,
    )
    satisfaction = np.array(
        [
            np.clip(rng.normal(TYPE_DEFAULTS[str(customer_type)]["satisfaction"], 0.08), 0.12, 0.98)
            for customer_type in customer_types
        ],
        dtype=float,
    )
    deal_hunger = np.array(
        [
            np.clip(rng.normal(TYPE_DEFAULTS[str(customer_type)]["deal_hunger"], 0.1), 0.05, 0.98)
            for customer_type in customer_types
        ],
        dtype=float,
    )
    price_sensitivity = np.array(
        [
            np.clip(rng.normal(TYPE_DEFAULTS[str(customer_type)]["price_sensitivity"], 0.08), 0.05, 1.12)
            for customer_type in customer_types
        ],
        dtype=float,
    )

    review_scores = np.array(
        [
            np.clip(rng.normal(CATEGORY_DEFAULTS[str(category)]["review_score"] + quality_lift, 0.07), 0.18, 0.98)
            for category in categories
        ],
        dtype=float,
    )
    brand_trust_scores = np.array(
        [
            np.clip(rng.normal(CATEGORY_DEFAULTS[str(category)]["brand_trust_score"] + quality_lift * 0.85, 0.08), 0.18, 0.98)
            for category in categories
        ],
        dtype=float,
    )
    shipping_days = np.array(
        [
            np.clip(rng.normal(CATEGORY_DEFAULTS[str(category)]["shipping_days"], 0.7), 1.0, 10.0)
            for category in categories
        ],
        dtype=float,
    )
    shipping_cost_ratios = np.array(
        [
            np.clip(rng.normal(CATEGORY_DEFAULTS[str(category)]["shipping_cost_ratio"], 0.01), 0.0, 0.18)
            for category in categories
        ],
        dtype=float,
    )
    social_proof = np.clip(rng.normal(social_mean, 0.12, rows), 0.04, 0.97)
    scarcity_index = np.clip(rng.normal(scarcity_mean, 0.12, rows), 0.04, 0.98)
    seasonal_multiplier = np.clip(rng.normal(season_mean, 0.06, rows), 0.84, 1.28)
    consideration_friction = np.array(
        [
            np.clip(
                rng.normal(
                    CATEGORY_DEFAULTS[str(category)]["consideration_friction"]
                    + (0.03 if prices[index] * (1 - discounts[index] / 100) >= CATEGORY_DEFAULTS[str(category)]["high_ticket_threshold"] else 0.0),
                    0.02,
                ),
                0.0,
                0.24,
            )
            for index, category in enumerate(categories)
        ],
        dtype=float,
    )

    feature_rows = [
        build_base_feature_row(
            price=prices[index],
            discount=discounts[index],
            customer_type=customer_types[index],
            budget=budgets[index],
            reference_price=reference_prices[index],
            product_category=str(categories[index]),
            review_score=review_scores[index],
            brand_trust_score=brand_trust_scores[index],
            shipping_days=shipping_days[index],
            shipping_cost=shipping_cost_ratios[index] * max(prices[index] * (1 - discounts[index] / 100), 1.0),
            social_proof=social_proof[index],
            scarcity_index=scarcity_index[index],
            seasonal_multiplier=seasonal_multiplier[index],
            consideration_friction=consideration_friction[index],
            purchase_count=purchase_count[index],
            satisfaction=satisfaction[index],
            deal_hunger=deal_hunger[index],
            price_sensitivity=price_sensitivity[index],
        )
        for index in range(rows)
    ]
    feature_frame = pd.DataFrame(feature_rows)

    price_to_budget_ratio = feature_frame["price_to_budget_ratio"].to_numpy(dtype=float)
    price_to_reference_ratio = feature_frame["price_to_reference_ratio"].to_numpy(dtype=float)
    high_ticket_flag = feature_frame["high_ticket_flag"].to_numpy(dtype=float)
    shipping_cost_ratio = feature_frame["shipping_cost_ratio"].to_numpy(dtype=float)
    type_bias = _type_bias(customer_types)
    category_fit = _category_fit(customer_types, categories)

    logits = (
        intercept
        - price_to_budget_ratio * 1.15
        - np.maximum(price_to_reference_ratio - 1.0, 0.0) * 1.28
        + np.maximum(1.0 - price_to_reference_ratio, 0.0) * 0.36
        + (feature_frame["discount"].to_numpy(dtype=float) / 100) * 1.82
        + review_scores * 0.34
        + brand_trust_scores * 0.3
        + social_proof * 0.26
        + scarcity_index * 0.14
        + (seasonal_multiplier - 1.0) * 0.95
        - consideration_friction * 0.88
        - shipping_cost_ratio * 1.2
        - np.maximum(shipping_days - 3.0, 0.0) * 0.045
        + purchase_count * 0.028
        + satisfaction * 0.22
        + deal_hunger * 0.16
        - price_sensitivity * np.maximum(price_to_reference_ratio - 1.0, 0.0) * 0.42
        - high_ticket_flag * np.where(customer_types == "premium", 0.06, 0.24)
        + category_fit
        + type_bias
        + rng.normal(0, 0.34, rows)
    )
    probabilities = _sigmoid(logits)
    purchases = rng.binomial(1, probabilities)

    return pd.DataFrame(
        {
            **{column: feature_frame[column] for column in FEATURE_COLUMNS},
            "budget": np.round(budgets, 2),
            "reference_price": np.round(reference_prices, 2),
            "buy": purchases,
            "scenario": scenario,
            "data_source": "synthetic",
            "dataset_source": "synthetic",
        }
    )


SCENARIOS: dict[str, Callable[[int, np.random.Generator], pd.DataFrame]] = {
    "launch_hype": lambda rows, rng: _scenario_frame(
        "launch_hype",
        rows,
        rng,
        weights=(0.26, 0.28, 0.46),
        intercept=0.24,
        price_multiplier=0.92,
        discount_center=10,
        discount_spread=6,
        quality_lift=0.04,
        social_mean=0.63,
        scarcity_mean=0.54,
        season_mean=1.03,
    ),
    "flash_sale": lambda rows, rng: _scenario_frame(
        "flash_sale",
        rows,
        rng,
        weights=(0.42, 0.14, 0.44),
        intercept=0.12,
        price_multiplier=0.72,
        discount_center=28,
        discount_spread=10,
        quality_lift=0.0,
        social_mean=0.5,
        scarcity_mean=0.48,
        season_mean=1.0,
    ),
    "premium_drop": lambda rows, rng: _scenario_frame(
        "premium_drop",
        rows,
        rng,
        weights=(0.18, 0.46, 0.36),
        intercept=0.18,
        price_multiplier=0.98,
        discount_center=14,
        discount_spread=7,
        quality_lift=0.06,
        social_mean=0.43,
        scarcity_mean=0.4,
        season_mean=1.01,
    ),
    "scarcity_event": lambda rows, rng: _scenario_frame(
        "scarcity_event",
        rows,
        rng,
        weights=(0.24, 0.22, 0.54),
        intercept=0.22,
        price_multiplier=0.9,
        discount_center=8,
        discount_spread=5,
        quality_lift=0.02,
        social_mean=0.56,
        scarcity_mean=0.67,
        season_mean=1.02,
    ),
    "social_proof_spike": lambda rows, rng: _scenario_frame(
        "social_proof_spike",
        rows,
        rng,
        weights=(0.28, 0.18, 0.54),
        intercept=0.26,
        price_multiplier=0.84,
        discount_center=16,
        discount_spread=9,
        quality_lift=0.01,
        social_mean=0.69,
        scarcity_mean=0.46,
        season_mean=1.01,
    ),
    "utility_baseline": lambda rows, rng: _scenario_frame(
        "utility_baseline",
        rows,
        rng,
        weights=(0.44, 0.18, 0.38),
        intercept=0.02,
        price_multiplier=0.8,
        discount_center=11,
        discount_spread=6,
        quality_lift=-0.01,
        social_mean=0.34,
        scarcity_mean=0.28,
        season_mean=0.99,
    ),
    "competitor_pressure": lambda rows, rng: _scenario_frame(
        "competitor_pressure",
        rows,
        rng,
        weights=(0.37, 0.19, 0.44),
        intercept=-0.02,
        price_multiplier=0.88,
        discount_center=22,
        discount_spread=8,
        quality_lift=-0.02,
        social_mean=0.38,
        scarcity_mean=0.33,
        season_mean=0.99,
    ),
    "late_adopter_recovery": lambda rows, rng: _scenario_frame(
        "late_adopter_recovery",
        rows,
        rng,
        weights=(0.34, 0.16, 0.5),
        intercept=0.08,
        price_multiplier=0.82,
        discount_center=24,
        discount_spread=7,
        quality_lift=0.02,
        social_mean=0.45,
        scarcity_mean=0.36,
        season_mean=1.02,
    ),
}


def generate_all_datasets(output_dir: Path, base_seed: int = 42) -> dict[str, object]:
    output_dir.mkdir(parents=True, exist_ok=True)
    frames: list[pd.DataFrame] = []
    summary: list[dict[str, object]] = []

    for index, (scenario_name, builder) in enumerate(SCENARIOS.items()):
        rows = 4200 if scenario_name in {"launch_hype", "flash_sale", "social_proof_spike"} else 3200
        frame = builder(rows, np.random.default_rng(base_seed + index * 17))
        frame.to_csv(output_dir / f"{scenario_name}.csv", index=False)
        frames.append(frame)
        summary.append(
            {
                "scenario": scenario_name,
                "rows": int(frame.shape[0]),
                "buy_rate": round(float(frame["buy"].mean()), 4),
            }
        )

    master = pd.concat(frames, ignore_index=True)
    master_path = output_dir / "market_training_master.csv"
    master.to_csv(master_path, index=False)
    catalog = {
        "rows": int(master.shape[0]),
        "buy_rate": round(float(master["buy"].mean()), 4),
        "feature_version": FEATURE_VERSION,
        "features": FEATURE_COLUMNS,
        "data_sources": sorted(master["data_source"].astype(str).unique().tolist()),
        "scenarios": summary,
    }
    (output_dir / "dataset_catalog.json").write_text(json.dumps(catalog, indent=2), encoding="utf-8")
    return {"master_path": master_path, "catalog": catalog}

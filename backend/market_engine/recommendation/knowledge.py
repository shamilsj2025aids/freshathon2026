from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from market_engine.recommendation.ontology import (
    infer_brand_from_product_name,
    infer_semantic_category,
    semantic_category_family,
    semantic_category_label,
)

CUSTOMER_TYPES = ["budget", "premium", "impulsive"]
VARIANT_LABELS = {"value": "Value", "core": "Core", "premium": "Signature"}


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-") or "general"


def _titleize(value: str) -> str:
    cleaned = re.sub(r"[_-]+", " ", value).strip()
    return cleaned.title() if cleaned else "General"


def _normalized(series: pd.Series) -> pd.Series:
    if series.empty:
        return series.astype(float)
    lower = float(series.min())
    upper = float(series.max())
    if upper - lower < 1e-9:
        return pd.Series(np.ones(series.shape[0]), index=series.index, dtype=float)
    return ((series.astype(float) - lower) / (upper - lower)).astype(float)


def _assign_variant_tiers(frame: pd.DataFrame) -> pd.Series:
    tiers = pd.Series("core", index=frame.index, dtype="object")
    for _, group in frame.groupby(["source_dataset", "product_group"]):
        prices = group["price"].astype(float)
        if group.shape[0] < 8 or prices.nunique() < 2:
            tiers.loc[group.index] = "core"
            continue

        lower = float(prices.quantile(0.33))
        upper = float(prices.quantile(0.67))
        group_tiers = np.where(
            prices <= lower,
            "value",
            np.where(prices >= upper, "premium", "core"),
        )
        tiers.loc[group.index] = group_tiers

    return tiers


def _expand_catalog_to_target(catalog: pd.DataFrame, target_size: int = 500) -> pd.DataFrame:
    if catalog.empty or catalog.shape[0] >= target_size:
        return catalog

    clones: list[dict[str, Any]] = []
    ranked = catalog.sort_values(
        ["organic_discovery_score", "quality_score", "popularity_score", "demand_count"],
        ascending=False,
    ).reset_index(drop=True)
    clone_round = 0
    while ranked.shape[0] + len(clones) < target_size:
        base_row = ranked.iloc[clone_round % ranked.shape[0]].to_dict()
        clone_round += 1
        clone_id = clone_round
        price_multiplier = 0.9 + ((clone_id % 7) * 0.035)
        quality_shift = ((clone_id % 5) - 2) * 0.012
        popularity_shift = ((clone_id % 9) - 4) * 0.008
        clone = dict(base_row)
        clone["base_price"] = float(np.clip(float(base_row["base_price"]) * price_multiplier, 1.0, 5000.0))
        clone["price_anchor"] = float(np.clip(float(base_row["price_anchor"]) * price_multiplier, 1.0, 5000.0))
        clone["review_score"] = float(np.clip(float(base_row["review_score"]) + quality_shift, 0.18, 0.98))
        clone["brand_trust_score"] = float(np.clip(float(base_row["brand_trust_score"]) + quality_shift * 0.8, 0.16, 0.98))
        clone["seller_reputation"] = float(np.clip(float(base_row["seller_reputation"]) + quality_shift * 0.7, 0.18, 0.98))
        clone["quality_score"] = float(np.clip(float(base_row["quality_score"]) + quality_shift, 0.18, 0.99))
        clone["organic_discovery_score"] = float(np.clip(float(base_row["organic_discovery_score"]) + popularity_shift, 0.12, 0.99))
        clone["popularity_score"] = float(np.clip(float(base_row["popularity_score"]) + popularity_shift, 0.05, 0.99))
        clone["product_id"] = f"{base_row['product_id']}:alt-{clone_id}"
        clone["product_name"] = str(base_row["product_name"])
        clone["synthetic_variant"] = True
        clones.append(clone)

    if not clones:
        return ranked
    ranked = ranked.copy()
    if "synthetic_variant" not in ranked.columns:
        ranked["synthetic_variant"] = False
    return pd.concat([ranked, pd.DataFrame(clones)], ignore_index=True)


def _infer_variant_tier_from_title(title: str) -> str:
    lowered = str(title).lower()
    premium_tokens = {"pro", "ultra", "max", "premium", "flagship", "studio", "signature"}
    value_tokens = {"lite", "mini", "budget", "basic", "essential", "entry", "value"}
    if any(token in lowered.split() for token in premium_tokens):
        return "premium"
    if any(token in lowered.split() for token in value_tokens):
        return "value"
    return "core"


def _default_reference_price(semantic_category: str) -> float:
    defaults = {
        "electronics_computing": 980.0,
        "electronics_mobile": 720.0,
        "electronics_audio": 140.0,
        "electronics_wearables": 240.0,
        "electronics_accessories": 68.0,
        "home_kitchen": 110.0,
        "home_living": 180.0,
        "home_bedding": 55.0,
        "fashion_clothing": 58.0,
        "fashion_accessories": 88.0,
        "beauty_personal_care": 26.0,
        "baby_parenting": 85.0,
        "baby_kids": 85.0,
        "sports_fitness": 75.0,
        "sports_outdoor": 75.0,
        "office_setup": 145.0,
        "office_school": 42.0,
        "essentials_daily": 22.0,
        "general": 120.0,
    }
    return float(defaults.get(semantic_category, 120.0))


def _reference_prices_from_behavior(behavior_frame: pd.DataFrame, catalog: pd.DataFrame) -> dict[str, float]:
    price_map: dict[str, float] = {}

    if not behavior_frame.empty:
        working = behavior_frame.loc[behavior_frame["buy"].astype(int) == 1].copy()
        if not working.empty:
            working["semantic_category"] = working.apply(
                lambda row: infer_semantic_category(
                    product_name=str(row.get("product_group", "")),
                    raw_category=str(row.get("category_l2", row.get("product_group", ""))),
                ),
                axis=1,
            )
            grouped = (
                working.groupby("semantic_category")["price"]
                .median()
                .clip(lower=1.0, upper=5000.0)
                .to_dict()
            )
            price_map.update({str(key): float(value) for key, value in grouped.items()})

    if not catalog.empty and {"semantic_category", "base_price"}.issubset(catalog.columns):
        grouped_catalog = (
            catalog.groupby("semantic_category")["base_price"]
            .median()
            .clip(lower=1.0, upper=5000.0)
            .to_dict()
        )
        price_map.update({str(key): float(value) for key, value in grouped_catalog.items()})

    return price_map


def _affinity_profile_for_category(semantic_category: str, variant_tier: str) -> tuple[float, float, float]:
    family = semantic_category_family(semantic_category)
    if family == "electronics":
        if variant_tier == "premium":
            return 0.16, 0.66, 0.18
        if variant_tier == "value":
            return 0.56, 0.14, 0.30
        return 0.34, 0.38, 0.28
    if family == "beauty":
        if variant_tier == "premium":
            return 0.2, 0.42, 0.38
        return 0.28, 0.24, 0.48
    if family == "fashion":
        if variant_tier == "premium":
            return 0.18, 0.46, 0.36
        return 0.32, 0.22, 0.46
    if family == "home":
        if variant_tier == "premium":
            return 0.24, 0.44, 0.32
        return 0.42, 0.2, 0.38
    if family == "sports":
        if variant_tier == "premium":
            return 0.26, 0.46, 0.28
        if variant_tier == "value":
            return 0.52, 0.12, 0.36
        return 0.38, 0.22, 0.4
    if family == "office":
        if variant_tier == "premium":
            return 0.28, 0.46, 0.26
        if variant_tier == "value":
            return 0.6, 0.12, 0.28
        return 0.5, 0.16, 0.34
    if family == "baby":
        if variant_tier == "premium":
            return 0.24, 0.48, 0.28
        if variant_tier == "value":
            return 0.52, 0.14, 0.34
        return 0.44, 0.22, 0.34
    return (0.36, 0.28, 0.36)


def _clean_brand_name(value: Any) -> str:
    brand = str(value or "").strip()
    return "" if brand.lower() in {"", "nan", "none", "null"} else brand


def _extract_hash_tokens(value: Any) -> list[str]:
    if value is None:
        return []
    return re.findall(r"[A-Fa-f0-9]{16,}", str(value))


def _build_behavior_catalog(behavior_frame: pd.DataFrame) -> pd.DataFrame:
    if behavior_frame.empty or "product_group" not in behavior_frame.columns:
        return pd.DataFrame()

    positive = behavior_frame.loc[
        (behavior_frame["buy"].astype(int) == 1)
        & (~behavior_frame.get("source_dataset", pd.Series("", index=behavior_frame.index)).astype(str).isin(["yoochoose"]))
    ].copy()
    if positive.empty:
        return pd.DataFrame()

    positive["product_group"] = positive["product_group"].fillna("general").astype(str)
    positive["variant_tier"] = _assign_variant_tiers(positive)

    repeat_orders = (
        positive.groupby(["source_dataset", "product_group", "variant_tier", "customer_key"])
        .size()
        .rename("customer_orders")
        .reset_index()
    )
    repeat_rates = (
        repeat_orders.groupby(["source_dataset", "product_group", "variant_tier"], as_index=False)
        .agg(repeat_customer_rate=("customer_orders", lambda values: float((values > 1).mean())))
    )

    aggregated = (
        positive.groupby(["source_dataset", "product_group", "variant_tier"], as_index=False)
        .agg(
            demand_count=("buy", "sum"),
            unique_customers=("customer_key", "nunique"),
            base_price=("price", "median"),
            price_std=("price", "std"),
            base_discount=("discount", "mean"),
            price_anchor=("price_anchor", "median"),
            avg_budget=("budget", "median"),
            avg_quantity=("quantity", "mean"),
            avg_recency=("recency_days", "mean"),
            avg_customer_frequency=("customer_frequency", "mean"),
            avg_price_gap=("price_gap", "mean"),
        )
        .merge(repeat_rates, on=["source_dataset", "product_group", "variant_tier"], how="left")
    )

    if aggregated.empty:
        return pd.DataFrame()

    aggregated["price_std"] = aggregated["price_std"].fillna(0.0).astype(float)
    aggregated["repeat_customer_rate"] = aggregated["repeat_customer_rate"].fillna(0.0).clip(0.0, 1.0)

    customer_mix = (
        positive.groupby(["source_dataset", "product_group", "variant_tier", "customer_type"])
        .size()
        .unstack(fill_value=0)
        .reindex(columns=CUSTOMER_TYPES, fill_value=0)
        .reset_index()
    )
    customer_mix["total"] = customer_mix[CUSTOMER_TYPES].sum(axis=1)
    for customer_type in CUSTOMER_TYPES:
        customer_mix[f"{customer_type}_affinity"] = (
            (customer_mix[customer_type] + 1) / (customer_mix["total"] + len(CUSTOMER_TYPES))
        ).clip(0.08, 0.92)

    catalog = aggregated.merge(
        customer_mix[
            [
                "source_dataset",
                "product_group",
                "variant_tier",
                "budget_affinity",
                "premium_affinity",
                "impulsive_affinity",
            ]
        ],
        on=["source_dataset", "product_group", "variant_tier"],
        how="left",
    )

    demand_norm = _normalized(catalog["demand_count"])
    customer_norm = _normalized(catalog["unique_customers"])
    quantity_norm = _normalized(catalog["avg_quantity"])
    recency_norm = _normalized(catalog["avg_recency"])
    frequency_norm = _normalized(catalog["avg_customer_frequency"])
    price_stability = (1 - (catalog["price_std"] / catalog["base_price"].replace(0, np.nan)).fillna(0.0)).clip(0.05, 0.98)
    low_discount_dependency = (1 - (catalog["base_discount"] / 40.0).clip(0.0, 1.0)).clip(0.02, 0.98)
    price_gap_penalty = np.abs(catalog["avg_price_gap"].astype(float)).clip(0.0, 1.2)

    catalog["popularity_score"] = (
        demand_norm * 0.46
        + customer_norm * 0.24
        + frequency_norm * 0.14
        + low_discount_dependency * 0.16
    ).clip(0.05, 0.99)
    catalog["review_score"] = (
        0.42
        + demand_norm * 0.14
        + catalog["repeat_customer_rate"] * 0.2
        + price_stability * 0.14
        + low_discount_dependency * 0.08
        - price_gap_penalty * 0.06
    ).clip(0.18, 0.98)
    catalog["brand_trust_score"] = (
        0.38
        + catalog["repeat_customer_rate"] * 0.2
        + customer_norm * 0.12
        + price_stability * 0.16
        + demand_norm * 0.08
        - price_gap_penalty * 0.05
    ).clip(0.16, 0.98)
    catalog["seller_reputation"] = (
        0.4
        + customer_norm * 0.18
        + frequency_norm * 0.12
        + price_stability * 0.12
        + low_discount_dependency * 0.1
    ).clip(0.18, 0.98)
    catalog["shipping_score"] = (
        0.36
        + (1 - quantity_norm) * 0.12
        + price_stability * 0.1
        + (1 - recency_norm) * 0.08
        + low_discount_dependency * 0.08
    ).clip(0.14, 0.95)
    catalog["quality_score"] = (
        catalog["review_score"] * 0.36
        + catalog["brand_trust_score"] * 0.24
        + catalog["seller_reputation"] * 0.2
        + catalog["shipping_score"] * 0.2
    ).clip(0.18, 0.99)
    catalog["organic_discovery_score"] = (
        catalog["popularity_score"] * 0.28
        + catalog["quality_score"] * 0.26
        + catalog["review_score"] * 0.16
        + catalog["brand_trust_score"] * 0.12
        + catalog["seller_reputation"] * 0.1
        + catalog["shipping_score"] * 0.08
    ).clip(0.12, 0.99)

    catalog["raw_category"] = catalog["product_group"].astype(str)
    catalog["semantic_category"] = catalog["raw_category"].apply(
        lambda value: infer_semantic_category(raw_category=str(value))
    )
    catalog["category_family"] = catalog["semantic_category"].apply(
        lambda value: semantic_category_family(str(value))
    )
    catalog["category_label"] = catalog["semantic_category"].apply(
        lambda value: semantic_category_label(str(value))
    )
    catalog["category"] = catalog["category_label"].astype(str)
    catalog["product_id"] = catalog.apply(
        lambda row: f"{row['source_dataset']}:{_slug(str(row['product_group']))}:{row['variant_tier']}",
        axis=1,
    )
    catalog["product_name"] = catalog.apply(
        lambda row: f"{_titleize(str(row['product_group']))} {VARIANT_LABELS.get(str(row['variant_tier']), str(row['variant_tier']).title())}",
        axis=1,
    )
    catalog["brand_name"] = catalog["product_name"].astype(str).apply(infer_brand_from_product_name).fillna("")
    catalog["brand_name"] = catalog["brand_name"].apply(_clean_brand_name)
    catalog["catalog_identity_locked"] = False
    catalog["source_dataset"] = catalog["source_dataset"].astype(str)
    catalog["base_discount"] = catalog["base_discount"].clip(0.0, 40.0)
    catalog["base_price"] = catalog["base_price"].clip(1.0, 5000.0)
    catalog["price_anchor"] = catalog["price_anchor"].clip(1.0, 5000.0)
    catalog["avg_budget"] = catalog["avg_budget"].clip(25.0, 4000.0)
    return catalog


def _build_amazon_esci_catalog(
    behavior_frame: pd.DataFrame,
    existing_catalog: pd.DataFrame,
    esci_examples: pd.DataFrame,
    esci_products: pd.DataFrame,
    esci_sources: pd.DataFrame,
) -> pd.DataFrame:
    if esci_examples.empty or esci_products.empty:
        return pd.DataFrame()

    relevance_map = {"Exact": 1.0, "Substitute": 0.82, "Complement": 0.58, "Irrelevant": 0.04}
    examples = esci_examples.copy()
    products = esci_products.copy().drop_duplicates(subset=["product_id", "product_locale"])
    sources = esci_sources.copy() if not esci_sources.empty else pd.DataFrame(columns=["query_id", "source"])

    examples["query_id"] = examples["query_id"].astype(str)
    examples["product_id"] = examples["product_id"].astype(str)
    examples["product_locale"] = examples["product_locale"].astype(str)
    products["product_id"] = products["product_id"].astype(str)
    products["product_locale"] = products["product_locale"].astype(str)
    if not sources.empty:
        sources["query_id"] = sources["query_id"].astype(str)

    merged = examples.merge(sources[["query_id", "source"]], on="query_id", how="left")
    merged = merged.merge(products, on=["product_id", "product_locale"], how="inner")
    if merged.empty:
        return pd.DataFrame()

    merged["esci_label"] = merged["esci_label"].fillna("Irrelevant").astype(str)
    merged["relevance_weight"] = merged["esci_label"].map(relevance_map).fillna(0.04).astype(float)
    merged["source"] = merged["source"].fillna("other").astype(str)
    merged["product_title"] = merged["product_title"].fillna("").astype(str)
    merged = merged.loc[merged["product_title"].str.len() >= 3].copy()
    if merged.empty:
        return pd.DataFrame()

    aggregated = (
        merged.groupby(
            [
                "product_id",
                "product_locale",
                "product_title",
                "product_description",
                "product_bullet_point",
                "product_brand",
                "product_color",
            ],
            as_index=False,
        )
        .agg(
            query_count=("query_id", "nunique"),
            example_count=("example_id", "count"),
            weighted_demand=("relevance_weight", "sum"),
            exact_count=("esci_label", lambda values: int((values == "Exact").sum())),
            substitute_count=("esci_label", lambda values: int((values == "Substitute").sum())),
            complement_count=("esci_label", lambda values: int((values == "Complement").sum())),
            irrelevant_count=("esci_label", lambda values: int((values == "Irrelevant").sum())),
            query_source_count=("source", "nunique"),
        )
        .sort_values(["weighted_demand", "query_count", "exact_count"], ascending=False)
        .head(900)
        .reset_index(drop=True)
    )
    if aggregated.empty:
        return pd.DataFrame()

    aggregated["brand_name"] = aggregated["product_brand"].fillna("").astype(str).str.strip().apply(_clean_brand_name)
    aggregated["brand_name"] = aggregated.apply(
        lambda row: _clean_brand_name(row["brand_name"]) or _clean_brand_name(infer_brand_from_product_name(str(row["product_title"]))),
        axis=1,
    )
    aggregated["semantic_category"] = aggregated.apply(
        lambda row: infer_semantic_category(
            product_name=" ".join(
                [
                    str(row.get("product_title", "")),
                    str(row.get("product_brand", "")),
                    str(row.get("product_bullet_point", "")),
                ]
            ),
            raw_category=str(row.get("product_description", "")),
        ),
        axis=1,
    )
    aggregated["category_family"] = aggregated["semantic_category"].apply(
        lambda value: semantic_category_family(str(value))
    )
    aggregated["category_label"] = aggregated["semantic_category"].apply(
        lambda value: semantic_category_label(str(value))
    )
    aggregated["category"] = aggregated["category_label"].astype(str)
    aggregated["raw_category"] = aggregated["product_title"].astype(str)
    aggregated["product_group"] = aggregated["product_title"].astype(str)
    aggregated["variant_tier"] = aggregated["product_title"].apply(_infer_variant_tier_from_title)

    reference_prices = _reference_prices_from_behavior(behavior_frame, existing_catalog)
    demand_norm = _normalized(aggregated["weighted_demand"])
    query_norm = _normalized(aggregated["query_count"])
    source_norm = _normalized(aggregated["query_source_count"])
    exact_rate = (aggregated["exact_count"] / aggregated["example_count"].clip(lower=1)).clip(0.0, 1.0)
    substitute_rate = (aggregated["substitute_count"] / aggregated["example_count"].clip(lower=1)).clip(0.0, 1.0)
    complement_rate = (aggregated["complement_count"] / aggregated["example_count"].clip(lower=1)).clip(0.0, 1.0)
    irrelevant_rate = (aggregated["irrelevant_count"] / aggregated["example_count"].clip(lower=1)).clip(0.0, 1.0)
    brand_presence = aggregated["brand_name"].astype(str).str.len().gt(0).astype(float)
    general_penalty = aggregated["semantic_category"].eq("general").astype(float)

    def _estimated_price(row: pd.Series) -> float:
        semantic_category = str(row["semantic_category"])
        variant_tier = str(row["variant_tier"])
        brand_name = str(row["brand_name"]).lower()
        base_price = reference_prices.get(semantic_category, _default_reference_price(semantic_category))
        multiplier = {"value": 0.82, "core": 1.0, "premium": 1.18}.get(variant_tier, 1.0)
        if brand_name in {"apple", "samsung", "sony", "bose", "garmin", "dell", "lenovo", "hp", "asus"}:
            multiplier *= 1.08 if variant_tier != "value" else 0.98
        if brand_name in {"l'oreal", "maybelline", "cetaphil", "minimalist", "nivea"}:
            multiplier *= 1.04
        return float(np.clip(base_price * multiplier, 1.0, 5000.0))

    aggregated["base_price"] = aggregated.apply(_estimated_price, axis=1)
    aggregated["price_anchor"] = aggregated["base_price"].astype(float)
    aggregated["base_discount"] = 0.0
    aggregated["price_std"] = (aggregated["base_price"] * 0.06).clip(1.0, 220.0)
    aggregated["avg_budget"] = (aggregated["base_price"] * 1.45).clip(20.0, 5000.0)
    aggregated["avg_quantity"] = 1.0
    aggregated["avg_recency"] = 18.0 - (query_norm * 8.0)
    aggregated["avg_customer_frequency"] = (0.12 + query_norm * 0.22).clip(0.08, 0.55)
    aggregated["avg_price_gap"] = 0.0
    aggregated["repeat_customer_rate"] = (
        exact_rate * 0.42 + substitute_rate * 0.16 + (1 - irrelevant_rate) * 0.08
    ).clip(0.02, 0.74)
    aggregated["demand_count"] = aggregated["weighted_demand"].round().clip(lower=1).astype(int)
    aggregated["unique_customers"] = aggregated["query_count"].clip(lower=1).astype(int)
    aggregated["popularity_score"] = (
        demand_norm * 0.58 + query_norm * 0.28 + source_norm * 0.14 - general_penalty * 0.18
    ).clip(0.08, 0.99)
    aggregated["review_score"] = (
        0.34 + exact_rate * 0.28 + substitute_rate * 0.12 + brand_presence * 0.1 + (1 - irrelevant_rate) * 0.12
        - general_penalty * 0.06
    ).clip(0.18, 0.98)
    aggregated["brand_trust_score"] = (
        0.32 + exact_rate * 0.24 + brand_presence * 0.16 + query_norm * 0.1 + (1 - irrelevant_rate) * 0.1
        - general_penalty * 0.05
    ).clip(0.16, 0.98)
    aggregated["seller_reputation"] = (0.5 + source_norm * 0.12 + brand_presence * 0.08 + query_norm * 0.06).clip(0.18, 0.96)
    aggregated["shipping_score"] = (
        0.48 + (aggregated["category_family"] == "beauty").astype(float) * 0.12 + (aggregated["category_family"] == "fashion").astype(float) * 0.08
    ).clip(0.16, 0.92)
    aggregated["quality_score"] = (
        aggregated["review_score"] * 0.38
        + aggregated["brand_trust_score"] * 0.28
        + aggregated["seller_reputation"] * 0.16
        + aggregated["shipping_score"] * 0.18
    ).clip(0.18, 0.99)
    aggregated["organic_discovery_score"] = (
        aggregated["popularity_score"] * 0.34
        + aggregated["quality_score"] * 0.28
        + exact_rate * 0.18
        + source_norm * 0.1
        + complement_rate * 0.04
        + substitute_rate * 0.06
        - general_penalty * 0.14
    ).clip(0.12, 0.99)
    affinities = aggregated.apply(
        lambda row: _affinity_profile_for_category(str(row["semantic_category"]), str(row["variant_tier"])),
        axis=1,
        result_type="expand",
    )
    affinities.columns = ["budget_affinity", "premium_affinity", "impulsive_affinity"]
    aggregated[["budget_affinity", "premium_affinity", "impulsive_affinity"]] = affinities
    aggregated["product_id"] = aggregated.apply(
        lambda row: f"amazon_esci:{row['product_id']}:{row['product_locale']}:{row['variant_tier']}",
        axis=1,
    )
    aggregated["product_name"] = aggregated["product_title"].astype(str)
    aggregated["source_dataset"] = "amazon_esci"
    aggregated["catalog_identity_locked"] = True

    aggregated = (
        aggregated.sort_values(
            ["organic_discovery_score", "quality_score", "popularity_score", "query_count"],
            ascending=False,
        )
        .groupby("semantic_category", as_index=False, group_keys=False)
        .head(28)
        .reset_index(drop=True)
    )

    desired_columns = [
        "source_dataset",
        "product_group",
        "variant_tier",
        "demand_count",
        "unique_customers",
        "base_price",
        "price_std",
        "base_discount",
        "price_anchor",
        "avg_budget",
        "avg_quantity",
        "avg_recency",
        "avg_customer_frequency",
        "avg_price_gap",
        "repeat_customer_rate",
        "budget_affinity",
        "premium_affinity",
        "impulsive_affinity",
        "popularity_score",
        "review_score",
        "brand_trust_score",
        "seller_reputation",
        "shipping_score",
        "quality_score",
        "organic_discovery_score",
        "raw_category",
        "semantic_category",
        "category_family",
        "category_label",
        "category",
        "product_id",
        "product_name",
        "brand_name",
        "catalog_identity_locked",
    ]
    return aggregated[desired_columns].copy()


def _build_amazon_m2_catalog(
    amazon_m2_stats: pd.DataFrame,
    amazon_m2_products: pd.DataFrame,
) -> pd.DataFrame:
    if amazon_m2_stats.empty or amazon_m2_products.empty:
        return pd.DataFrame()

    stats = amazon_m2_stats.copy()
    products = amazon_m2_products.copy()
    stats["next_item"] = stats["next_item"].astype(str)
    stats["locale"] = stats["locale"].astype(str)
    products["id"] = products["id"].astype(str)
    products["locale"] = products["locale"].astype(str)
    merged = stats.merge(products, left_on=["next_item", "locale"], right_on=["id", "locale"], how="inner")
    if merged.empty:
        return pd.DataFrame()

    merged["title"] = merged["title"].fillna("").astype(str)
    merged = merged.loc[merged["title"].str.len() >= 3].copy()
    if merged.empty:
        return pd.DataFrame()

    merged["brand_name"] = merged["brand"].fillna("").astype(str).str.strip().apply(_clean_brand_name)
    merged["brand_name"] = merged.apply(
        lambda row: _clean_brand_name(row["brand_name"]) or _clean_brand_name(infer_brand_from_product_name(str(row["title"]))),
        axis=1,
    )
    merged["semantic_category"] = merged.apply(
        lambda row: infer_semantic_category(
            product_name=" ".join(
                [
                    str(row.get("title", "")),
                    str(row.get("brand", "")),
                    str(row.get("model", "")),
                ]
            ),
            raw_category=str(row.get("desc", "")),
        ),
        axis=1,
    )
    merged["category_family"] = merged["semantic_category"].apply(lambda value: semantic_category_family(str(value)))
    merged["category_label"] = merged["semantic_category"].apply(lambda value: semantic_category_label(str(value)))
    merged["category"] = merged["category_label"].astype(str)
    merged["raw_category"] = merged["title"].astype(str)
    merged["product_group"] = merged["title"].astype(str)
    merged["variant_tier"] = merged["title"].apply(_infer_variant_tier_from_title)
    merged["base_price"] = pd.to_numeric(merged["price"], errors="coerce").fillna(0.0)
    merged["base_price"] = merged.apply(
        lambda row: float(np.clip(row["base_price"], 1.0, 5000.0))
        if float(row["base_price"]) > 0
        else _default_reference_price(str(row["semantic_category"])),
        axis=1,
    )
    merged["price_anchor"] = merged["base_price"].astype(float)
    merged["base_discount"] = 0.0
    merged["price_std"] = (merged["base_price"] * 0.05).clip(1.0, 250.0)
    merged["avg_budget"] = (merged["base_price"] * 1.4).clip(20.0, 5000.0)
    merged["avg_quantity"] = 1.0
    merged["avg_recency"] = (18.0 - _normalized(merged["avg_history_length"]) * 6.0).clip(6.0, 24.0)
    merged["avg_customer_frequency"] = (0.16 + _normalized(merged["session_count"]) * 0.24).clip(0.08, 0.55)
    merged["avg_price_gap"] = 0.0
    merged["repeat_customer_rate"] = (
        0.08 + _normalized(merged["avg_history_length"]) * 0.18 + _normalized(merged["session_count"]) * 0.12
    ).clip(0.02, 0.62)
    merged["demand_count"] = merged["session_count"].clip(lower=1).astype(int)
    merged["unique_customers"] = merged["session_count"].clip(lower=1).astype(int)
    demand_norm = _normalized(merged["demand_count"])
    history_norm = _normalized(merged["avg_history_length"])
    brand_presence = merged["brand_name"].astype(str).str.len().gt(0).astype(float)
    general_penalty = merged["semantic_category"].eq("general").astype(float)
    merged["popularity_score"] = (
        demand_norm * 0.62 + history_norm * 0.22 + brand_presence * 0.16 - general_penalty * 0.2
    ).clip(0.08, 0.99)
    merged["review_score"] = (
        0.32 + demand_norm * 0.18 + history_norm * 0.12 + brand_presence * 0.12 - general_penalty * 0.06
    ).clip(0.18, 0.94)
    merged["brand_trust_score"] = (
        0.3 + brand_presence * 0.18 + demand_norm * 0.16 + history_norm * 0.08 - general_penalty * 0.06
    ).clip(0.16, 0.96)
    merged["seller_reputation"] = (0.46 + demand_norm * 0.16 + brand_presence * 0.1).clip(0.18, 0.95)
    merged["shipping_score"] = (0.5 + (merged["category_family"] == "beauty").astype(float) * 0.08).clip(0.16, 0.92)
    merged["quality_score"] = (
        merged["review_score"] * 0.34
        + merged["brand_trust_score"] * 0.28
        + merged["seller_reputation"] * 0.16
        + merged["shipping_score"] * 0.22
    ).clip(0.18, 0.99)
    merged["organic_discovery_score"] = (
        merged["popularity_score"] * 0.36
        + merged["quality_score"] * 0.28
        + history_norm * 0.14
        + brand_presence * 0.08
        + demand_norm * 0.14
        - general_penalty * 0.16
    ).clip(0.12, 0.99)
    affinities = merged.apply(
        lambda row: _affinity_profile_for_category(str(row["semantic_category"]), str(row["variant_tier"])),
        axis=1,
        result_type="expand",
    )
    affinities.columns = ["budget_affinity", "premium_affinity", "impulsive_affinity"]
    merged[["budget_affinity", "premium_affinity", "impulsive_affinity"]] = affinities
    merged["product_id"] = merged.apply(
        lambda row: f"amazon_m2:{row['next_item']}:{row['locale']}:{row['variant_tier']}",
        axis=1,
    )
    merged["product_name"] = merged["title"].astype(str)
    merged["source_dataset"] = "amazon_m2"
    merged["catalog_identity_locked"] = True
    merged = (
        merged.sort_values(
            ["organic_discovery_score", "quality_score", "popularity_score", "session_count"],
            ascending=False,
        )
        .groupby("semantic_category", as_index=False, group_keys=False)
        .head(28)
        .reset_index(drop=True)
    )
    desired_columns = [
        "source_dataset",
        "product_group",
        "variant_tier",
        "demand_count",
        "unique_customers",
        "base_price",
        "price_std",
        "base_discount",
        "price_anchor",
        "avg_budget",
        "avg_quantity",
        "avg_recency",
        "avg_customer_frequency",
        "avg_price_gap",
        "repeat_customer_rate",
        "budget_affinity",
        "premium_affinity",
        "impulsive_affinity",
        "popularity_score",
        "review_score",
        "brand_trust_score",
        "seller_reputation",
        "shipping_score",
        "quality_score",
        "organic_discovery_score",
        "raw_category",
        "semantic_category",
        "category_family",
        "category_label",
        "category",
        "product_id",
        "product_name",
        "brand_name",
        "catalog_identity_locked",
    ]
    return merged[desired_columns].copy()


def _apply_coveo_price_priors(
    catalog: pd.DataFrame,
    coveo_search: pd.DataFrame,
    coveo_sku: pd.DataFrame,
) -> pd.DataFrame:
    if catalog.empty or coveo_search.empty or coveo_sku.empty:
        return catalog
    required_search_columns = {"product_skus_hash", "clicked_skus_hash"}
    required_sku_columns = {"product_sku_hash", "price_bucket"}
    if not required_search_columns.issubset(coveo_search.columns) or not required_sku_columns.issubset(coveo_sku.columns):
        return catalog

    sku_frame = coveo_sku[["product_sku_hash", "price_bucket"]].copy()
    sku_frame["product_sku_hash"] = sku_frame["product_sku_hash"].astype(str)
    sku_frame["price_bucket"] = pd.to_numeric(sku_frame["price_bucket"], errors="coerce")
    sku_frame = sku_frame.dropna(subset=["price_bucket"]).drop_duplicates(subset=["product_sku_hash"])
    if sku_frame.empty:
        return catalog

    search_frame = coveo_search[["product_skus_hash", "clicked_skus_hash"]].copy()
    search_frame["shown_skus"] = search_frame["product_skus_hash"].apply(_extract_hash_tokens)
    search_frame["clicked_skus"] = search_frame["clicked_skus_hash"].apply(_extract_hash_tokens)

    shown = search_frame[["shown_skus"]].explode("shown_skus").rename(columns={"shown_skus": "product_sku_hash"})
    shown = shown.dropna(subset=["product_sku_hash"])
    clicked = search_frame[["clicked_skus"]].explode("clicked_skus").rename(columns={"clicked_skus": "product_sku_hash"})
    clicked = clicked.dropna(subset=["product_sku_hash"])
    if shown.empty:
        return catalog

    shown_counts = shown.groupby("product_sku_hash", as_index=False).size().rename(columns={"size": "shown_count"})
    clicked_counts = (
        clicked.groupby("product_sku_hash", as_index=False).size().rename(columns={"size": "clicked_count"})
        if not clicked.empty
        else pd.DataFrame(columns=["product_sku_hash", "clicked_count"])
    )
    priors = sku_frame.merge(shown_counts, on="product_sku_hash", how="inner").merge(
        clicked_counts,
        on="product_sku_hash",
        how="left",
    )
    if priors.empty:
        return catalog

    priors["clicked_count"] = priors["clicked_count"].fillna(0).astype(float)
    priors = (
        priors.groupby("price_bucket", as_index=False)
        .agg(
            shown_count=("shown_count", "sum"),
            clicked_count=("clicked_count", "sum"),
            sku_count=("product_sku_hash", "nunique"),
        )
        .sort_values("price_bucket")
        .reset_index(drop=True)
    )
    priors["click_rate"] = priors["clicked_count"] / priors["shown_count"].clip(lower=1.0)
    priors["attention_score"] = (
        _normalized(priors["click_rate"]) * 0.72 + _normalized(priors["sku_count"]) * 0.28
    ).clip(0.0, 1.0)
    if priors.empty:
        return catalog

    bucket_count = min(max(int(priors.shape[0]), 1), max(int(catalog.shape[0]), 1))
    catalog = catalog.copy()
    bucket_labels = list(range(bucket_count))
    try:
        catalog["coveo_bucket_rank"] = pd.qcut(
            catalog["base_price"].rank(method="first"),
            q=bucket_count,
            labels=bucket_labels,
            duplicates="drop",
        ).astype(int)
    except ValueError:
        catalog["coveo_bucket_rank"] = 0

    prior_lookup = {
        int(rank): float(value)
        for rank, value in zip(range(priors.shape[0]), priors["attention_score"].tolist())
    }
    catalog["coveo_attention_prior"] = catalog["coveo_bucket_rank"].map(prior_lookup).fillna(0.5).astype(float)
    catalog["popularity_score"] = (
        catalog["popularity_score"] * 0.86 + catalog["coveo_attention_prior"] * 0.14
    ).clip(0.05, 0.99)
    catalog["organic_discovery_score"] = (
        catalog["organic_discovery_score"] * 0.82 + catalog["coveo_attention_prior"] * 0.18
    ).clip(0.12, 0.99)
    catalog = catalog.drop(columns=["coveo_bucket_rank", "coveo_attention_prior"], errors="ignore")
    return catalog


@dataclass(slots=True)
class RecommendationKnowledge:
    enabled: bool
    catalog: pd.DataFrame = field(default_factory=pd.DataFrame)
    available_sources: list[str] = field(default_factory=list)

    def metrics(self) -> dict[str, Any]:
        return {
            "recommendation_engine_enabled": self.enabled,
            "recommendation_catalog_size": int(self.catalog.shape[0]),
            "recommendation_sources": self.available_sources,
            "recommendation_categories": sorted(self.catalog["category"].astype(str).unique().tolist())
            if not self.catalog.empty
            else [],
            "recommendation_variant_tiers": sorted(self.catalog["variant_tier"].astype(str).unique().tolist())
            if not self.catalog.empty
            else [],
        }


def build_recommendation_knowledge(
    behavior_frame: pd.DataFrame,
    *,
    esci_examples: pd.DataFrame | None = None,
    esci_products: pd.DataFrame | None = None,
    esci_sources: pd.DataFrame | None = None,
    amazon_m2_stats: pd.DataFrame | None = None,
    amazon_m2_products: pd.DataFrame | None = None,
    coveo_search: pd.DataFrame | None = None,
    coveo_sku_content: pd.DataFrame | None = None,
    category_expansion_catalog: pd.DataFrame | None = None,
) -> RecommendationKnowledge:
    catalog_frames: list[pd.DataFrame] = []

    behavior_catalog = _build_behavior_catalog(behavior_frame)
    if not behavior_catalog.empty:
        catalog_frames.append(behavior_catalog)

    amazon_esci_catalog = _build_amazon_esci_catalog(
        behavior_frame=behavior_frame,
        existing_catalog=behavior_catalog,
        esci_examples=esci_examples if esci_examples is not None else pd.DataFrame(),
        esci_products=esci_products if esci_products is not None else pd.DataFrame(),
        esci_sources=esci_sources if esci_sources is not None else pd.DataFrame(),
    )
    if not amazon_esci_catalog.empty:
        catalog_frames.append(amazon_esci_catalog)

    amazon_m2_catalog = _build_amazon_m2_catalog(
        amazon_m2_stats=amazon_m2_stats if amazon_m2_stats is not None else pd.DataFrame(),
        amazon_m2_products=amazon_m2_products if amazon_m2_products is not None else pd.DataFrame(),
    )
    if not amazon_m2_catalog.empty:
        catalog_frames.append(amazon_m2_catalog)

    if category_expansion_catalog is not None and not category_expansion_catalog.empty:
        catalog_frames.append(category_expansion_catalog.copy())

    if not catalog_frames:
        return RecommendationKnowledge(enabled=False)

    catalog = pd.concat(catalog_frames, ignore_index=True, sort=False)
    catalog = _apply_coveo_price_priors(
        catalog,
        coveo_search if coveo_search is not None else pd.DataFrame(),
        coveo_sku_content if coveo_sku_content is not None else pd.DataFrame(),
    )
    if "catalog_identity_locked" not in catalog.columns:
        catalog["catalog_identity_locked"] = False
    else:
        catalog["catalog_identity_locked"] = catalog["catalog_identity_locked"].fillna(False).astype(bool)
    if "synthetic_variant" not in catalog.columns:
        catalog["synthetic_variant"] = False
    else:
        catalog["synthetic_variant"] = catalog["synthetic_variant"].fillna(False).astype(bool)

    catalog["source_dataset"] = catalog["source_dataset"].fillna("unknown").astype(str)
    catalog["brand_name"] = catalog.get("brand_name", "").fillna("").astype(str).apply(_clean_brand_name)
    catalog["base_discount"] = catalog["base_discount"].fillna(0.0).clip(0.0, 40.0)
    catalog["base_price"] = catalog["base_price"].fillna(25.0).clip(1.0, 5000.0)
    catalog["price_anchor"] = catalog["price_anchor"].fillna(catalog["base_price"]).clip(1.0, 5000.0)
    catalog["avg_budget"] = catalog["avg_budget"].fillna(catalog["base_price"] * 1.4).clip(25.0, 4000.0)

    catalog = (
        catalog.sort_values(
            ["catalog_identity_locked", "organic_discovery_score", "quality_score", "popularity_score", "demand_count"],
            ascending=[False, False, False, False, False],
        )
        .drop_duplicates(subset=["product_id"])
        .reset_index(drop=True)
    )
    catalog = _expand_catalog_to_target(catalog, target_size=500)

    return RecommendationKnowledge(
        enabled=not catalog.empty,
        catalog=catalog,
        available_sources=sorted(catalog["source_dataset"].astype(str).unique().tolist()),
    )

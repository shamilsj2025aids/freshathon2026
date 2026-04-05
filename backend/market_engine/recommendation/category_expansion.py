from __future__ import annotations

from pathlib import Path
import math

import numpy as np
import pandas as pd

from market_engine.recommendation.ontology import (
    infer_brand_from_product_name,
    infer_semantic_category,
    semantic_category_family,
    semantic_category_label,
)


CATEGORY_EXPANSION_SPECS = {
    "sports_outdoor": {
        "review_path": ("sports_and_outdoors", "review", "Sports_and_Outdoors.jsonl.gz"),
        "meta_path": ("sports_and_outdoors", "meta", "meta_Sports_and_Outdoors.jsonl.gz"),
        "source_dataset": "amazon_reviews_2023_sports",
        "target_semantic_category": "sports_outdoor",
    },
    "office_school": {
        "review_path": ("office_products", "review", "Office_Products.jsonl.gz"),
        "meta_path": ("office_products", "meta", "meta_Office_Products.jsonl.gz"),
        "source_dataset": "amazon_reviews_2023_office",
        "target_semantic_category": "office_school",
    },
    "baby_kids": {
        "review_path": ("baby_products", "review", "Baby_Products.jsonl.gz"),
        "meta_path": ("baby_products", "meta", "meta_Baby_Products.jsonl.gz"),
        "source_dataset": "amazon_reviews_2023_baby",
        "target_semantic_category": "baby_kids",
    },
}


def _normalized(series: pd.Series) -> pd.Series:
    if series.empty:
        return series.astype(float)
    lower = float(series.min())
    upper = float(series.max())
    if abs(upper - lower) < 1e-9:
        return pd.Series(np.ones(series.shape[0]), index=series.index, dtype=float)
    return ((series.astype(float) - lower) / (upper - lower)).astype(float)


def _safe_float(value: object, default: float | None = None) -> float | None:
    if value is None or value == "":
        return default
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return default
    if math.isnan(numeric):
        return default
    return numeric


def _join_list(value: object) -> str:
    if isinstance(value, (list, tuple)):
        return " ".join(str(item) for item in value if item)
    return str(value or "")


def _extract_brand(store: object, details: object, title: str) -> str:
    store_name = str(store or "").strip()
    if store_name and store_name.lower() not in {"nan", "none", "null"}:
        return store_name
    if isinstance(details, dict):
        for key in ("Brand", "Brand Name", "Manufacturer", "Brand name"):
            value = str(details.get(key, "")).strip()
            if value and value.lower() not in {"nan", "none", "null"}:
                return value
    return infer_brand_from_product_name(title)


def _infer_variant_tier(title: str, price: float | None) -> str:
    lowered = str(title).lower()
    if any(token in lowered for token in ("pro", "ultra", "max", "premium", "signature")):
        return "premium"
    if any(token in lowered for token in ("mini", "lite", "basic", "entry", "value")):
        return "value"
    if price is not None and price >= 180:
        return "premium"
    if price is not None and price <= 24:
        return "value"
    return "core"


def _default_price_for(semantic_category: str) -> float:
    defaults = {
        "sports_outdoor": 62.0,
        "office_school": 28.0,
        "baby_kids": 74.0,
    }
    return float(defaults.get(semantic_category, 40.0))


def _affinity_profile(semantic_category: str, variant_tier: str) -> tuple[float, float, float]:
    if semantic_category == "sports_outdoor":
        if variant_tier == "premium":
            return 0.26, 0.46, 0.28
        if variant_tier == "value":
            return 0.5, 0.12, 0.38
        return 0.38, 0.22, 0.4
    if semantic_category == "office_school":
        if variant_tier == "premium":
            return 0.28, 0.46, 0.26
        if variant_tier == "value":
            return 0.6, 0.12, 0.28
        return 0.5, 0.16, 0.34
    if semantic_category == "baby_kids":
        if variant_tier == "premium":
            return 0.24, 0.48, 0.28
        if variant_tier == "value":
            return 0.52, 0.14, 0.34
        return 0.44, 0.22, 0.34
    return 0.36, 0.28, 0.36


def _load_top_meta_rows(meta_path: Path, target_semantic_category: str, top_n: int = 1600) -> pd.DataFrame:
    chunks: list[pd.DataFrame] = []
    for chunk in pd.read_json(meta_path, lines=True, compression="gzip", chunksize=3500):
        working = chunk.copy()
        if "parent_asin" not in working.columns:
            continue
        working["parent_asin"] = working["parent_asin"].fillna("").astype(str)
        working = working.loc[working["parent_asin"] != ""].copy()
        if working.empty:
            continue
        working["title"] = working.get("title", "").fillna("").astype(str)
        working = working.loc[working["title"].str.len() >= 4].copy()
        if working.empty:
            continue
        working["average_rating"] = pd.to_numeric(working.get("average_rating", 0.0), errors="coerce").fillna(0.0)
        working["rating_number"] = pd.to_numeric(working.get("rating_number", 0.0), errors="coerce").fillna(0.0)
        working["price"] = pd.to_numeric(working.get("price", np.nan), errors="coerce")
        working["category_text"] = (
            working.get("main_category", "").fillna("").astype(str)
            + " "
            + working.get("title", "").fillna("").astype(str)
            + " "
            + working.get("categories", pd.Series([[]] * len(working))).apply(_join_list)
            + " "
            + working.get("description", pd.Series([[]] * len(working))).apply(_join_list)
        )
        working["semantic_category"] = working["category_text"].apply(
            lambda value: infer_semantic_category(product_name=value, raw_category=value)
        )
        working["semantic_match"] = working["semantic_category"].astype(str).eq(target_semantic_category).astype(float)
        working["meta_rank"] = (
            np.log1p(working["rating_number"].clip(lower=0.0)) * 0.7
            + (working["average_rating"].clip(lower=0.0, upper=5.0) / 5.0) * 0.3
            + working["semantic_match"] * 0.55
        )
        chunks.append(
            working.sort_values(["meta_rank", "rating_number"], ascending=False)
            .head(220)[
                [
                "parent_asin",
                "title",
                "average_rating",
                "rating_number",
                "price",
                "store",
                "categories",
                "description",
                "details",
                "semantic_category",
                "meta_rank",
                ]
            ]
        )
    if not chunks:
        return pd.DataFrame()
    combined = pd.concat(chunks, ignore_index=True)
    combined = (
        combined.sort_values(["meta_rank", "rating_number"], ascending=False)
        .drop_duplicates(subset=["parent_asin"])
        .head(top_n)
        .reset_index(drop=True)
    )
    return combined


def _load_review_stats(review_path: Path, parent_asins: set[str]) -> pd.DataFrame:
    if not parent_asins:
        return pd.DataFrame(columns=["parent_asin", "review_count", "review_rating", "verified_rate", "helpful_vote_mean"])

    aggregates: dict[str, list[float]] = {}
    for chunk in pd.read_json(review_path, lines=True, compression="gzip", chunksize=12000):
        if "parent_asin" not in chunk.columns:
            continue
        working = chunk.loc[chunk["parent_asin"].astype(str).isin(parent_asins)].copy()
        if working.empty:
            continue
        working["parent_asin"] = working["parent_asin"].astype(str)
        working["rating"] = pd.to_numeric(working.get("rating", 0.0), errors="coerce").fillna(0.0)
        working["helpful_vote"] = pd.to_numeric(working.get("helpful_vote", 0.0), errors="coerce").fillna(0.0)
        working["verified_purchase"] = working.get("verified_purchase", False).fillna(False).astype(bool)
        grouped = (
            working.groupby("parent_asin", as_index=False)
            .agg(
                review_count=("rating", "count"),
                review_rating=("rating", "mean"),
                helpful_vote_mean=("helpful_vote", "mean"),
                verified_rate=("verified_purchase", "mean"),
            )
        )
        for _, row in grouped.iterrows():
            parent_asin = str(row["parent_asin"])
            current = aggregates.setdefault(parent_asin, [0.0, 0.0, 0.0, 0.0])
            current[0] += float(row["review_count"])
            current[1] += float(row["review_rating"]) * float(row["review_count"])
            current[2] += float(row["helpful_vote_mean"]) * float(row["review_count"])
            current[3] += float(row["verified_rate"]) * float(row["review_count"])

    rows = []
    for parent_asin, values in aggregates.items():
        review_count = max(values[0], 1.0)
        rows.append(
            {
                "parent_asin": parent_asin,
                "review_count": int(review_count),
                "review_rating": values[1] / review_count,
                "helpful_vote_mean": values[2] / review_count,
                "verified_rate": values[3] / review_count,
            }
        )
    return pd.DataFrame(rows)


def _build_catalog_for_spec(meta_path: Path, review_path: Path, source_dataset: str, target_semantic_category: str) -> pd.DataFrame:
    meta_rows = _load_top_meta_rows(meta_path, target_semantic_category)
    if meta_rows.empty:
        return pd.DataFrame()

    review_stats = _load_review_stats(review_path, set(meta_rows["parent_asin"].astype(str)))
    merged = meta_rows.merge(review_stats, on="parent_asin", how="left")
    merged["review_count"] = merged["review_count"].fillna(0).astype(int)
    merged["review_rating"] = merged["review_rating"].fillna(merged["average_rating"]).astype(float)
    merged["verified_rate"] = merged["verified_rate"].fillna(0.62).astype(float)
    merged["helpful_vote_mean"] = merged["helpful_vote_mean"].fillna(0.0).astype(float)
    merged["brand_name"] = merged.apply(
        lambda row: _extract_brand(row.get("store"), row.get("details"), str(row.get("title", ""))),
        axis=1,
    )
    merged["raw_category"] = merged.apply(
        lambda row: (
            f"{_join_list(row.get('categories'))} {_join_list(row.get('description'))}"
        ).strip(),
        axis=1,
    )
    merged["semantic_category"] = merged.apply(
        lambda row: infer_semantic_category(
            product_name=str(row.get("title", "")),
            raw_category=f"{row.get('raw_category', '')} {target_semantic_category}",
        ),
        axis=1,
    )
    merged["semantic_category"] = np.where(
        merged["semantic_category"].astype(str) == "general",
        target_semantic_category,
        merged["semantic_category"].astype(str),
    )
    merged["variant_tier"] = merged.apply(
        lambda row: _infer_variant_tier(str(row.get("title", "")), _safe_float(row.get("price"), None)),
        axis=1,
    )
    merged["base_price"] = merged["price"].apply(lambda value: _safe_float(value, None))
    merged["base_price"] = merged["base_price"].fillna(_default_price_for(target_semantic_category)).clip(lower=2.5, upper=5000.0)
    merged["price_anchor"] = merged["base_price"].astype(float)
    merged["base_discount"] = 0.0
    merged["avg_budget"] = (merged["base_price"].astype(float) * 1.42).clip(lower=20.0, upper=5000.0)
    merged["avg_quantity"] = 1.0
    merged["avg_recency"] = (22.0 - _normalized(np.log1p(merged["review_count"] + merged["rating_number"])) * 10.0).clip(lower=6.0, upper=30.0)
    merged["avg_customer_frequency"] = (0.1 + _normalized(np.log1p(merged["review_count"] + merged["rating_number"])) * 0.24).clip(0.08, 0.52)
    merged["avg_price_gap"] = 0.0
    merged["price_std"] = (merged["base_price"].astype(float) * 0.05).clip(lower=0.5, upper=180.0)
    merged["demand_count"] = np.maximum(merged["review_count"].astype(float), merged["rating_number"].astype(float)).clip(lower=1.0).astype(int)
    merged["unique_customers"] = np.maximum(merged["review_count"].astype(float) * 0.9, merged["rating_number"].astype(float) * 0.8).clip(lower=1.0).astype(int)
    demand_norm = _normalized(np.log1p(merged["demand_count"].astype(float)))
    rating_norm = (merged["review_rating"].astype(float).clip(lower=0.0, upper=5.0) / 5.0)
    verified_norm = merged["verified_rate"].astype(float).clip(0.0, 1.0)
    helpful_norm = _normalized(np.log1p(merged["helpful_vote_mean"].astype(float)))
    merged["repeat_customer_rate"] = (
        rating_norm * 0.22 + verified_norm * 0.26 + demand_norm * 0.18
    ).clip(lower=0.04, upper=0.68)
    merged["popularity_score"] = (
        demand_norm * 0.58 + rating_norm * 0.18 + helpful_norm * 0.08 + verified_norm * 0.16
    ).clip(lower=0.08, upper=0.99)
    merged["review_score"] = (
        rating_norm * 0.7 + verified_norm * 0.12 + helpful_norm * 0.1 + demand_norm * 0.08
    ).clip(lower=0.2, upper=0.98)
    merged["brand_trust_score"] = (
        merged["review_score"].astype(float) * 0.58
        + verified_norm * 0.18
        + merged["brand_name"].astype(str).str.len().gt(0).astype(float) * 0.14
        + demand_norm * 0.1
    ).clip(lower=0.18, upper=0.98)
    merged["seller_reputation"] = (
        0.42
        + verified_norm * 0.18
        + merged["brand_name"].astype(str).str.len().gt(0).astype(float) * 0.1
        + rating_norm * 0.12
    ).clip(lower=0.2, upper=0.96)
    shipping_base = {
        "sports_outdoor": 0.68,
        "office_school": 0.72,
        "baby_kids": 0.64,
    }[target_semantic_category]
    merged["shipping_score"] = (shipping_base + verified_norm * 0.08 - merged["variant_tier"].eq("premium").astype(float) * 0.03).clip(lower=0.18, upper=0.94)
    merged["quality_score"] = (
        merged["review_score"].astype(float) * 0.36
        + merged["brand_trust_score"].astype(float) * 0.3
        + merged["seller_reputation"].astype(float) * 0.16
        + merged["shipping_score"].astype(float) * 0.18
    ).clip(lower=0.2, upper=0.99)
    merged["organic_discovery_score"] = (
        merged["popularity_score"].astype(float) * 0.38
        + merged["quality_score"].astype(float) * 0.28
        + verified_norm * 0.12
        + helpful_norm * 0.1
        + rating_norm * 0.12
    ).clip(lower=0.12, upper=0.99)
    affinities = merged["variant_tier"].astype(str).apply(
        lambda value: _affinity_profile(target_semantic_category, value)
    )
    merged[["budget_affinity", "premium_affinity", "impulsive_affinity"]] = pd.DataFrame(
        affinities.tolist(),
        index=merged.index,
    )
    merged["category_family"] = merged["semantic_category"].astype(str).apply(semantic_category_family)
    merged["category_label"] = merged["semantic_category"].astype(str).apply(semantic_category_label)
    merged["category"] = merged["category_label"].astype(str)
    merged["product_group"] = merged["title"].astype(str)
    merged["product_id"] = merged["parent_asin"].astype(str).apply(lambda value: f"{source_dataset}:{value}")
    merged["product_name"] = merged["title"].astype(str)
    merged["source_dataset"] = source_dataset
    merged["catalog_identity_locked"] = True
    merged = (
        merged.sort_values(
            ["organic_discovery_score", "quality_score", "popularity_score", "demand_count"],
            ascending=False,
        )
        .drop_duplicates(subset=["product_id"])
        .groupby("semantic_category", as_index=False, group_keys=False)
        .head(28)
        .reset_index(drop=True)
    )
    return merged[
        [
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
    ].copy()


def load_category_expansion_catalog(data_dir: Path) -> pd.DataFrame:
    category_root = data_dir / "real" / "category_expansion" / "amazon_reviews_2023"
    cache_root = data_dir / "real" / "category_expansion" / "cache"
    cache_root.mkdir(parents=True, exist_ok=True)
    cache_path = cache_root / "core8_category_expansion_catalog.parquet"

    source_paths = []
    for spec in CATEGORY_EXPANSION_SPECS.values():
        source_paths.append(category_root.joinpath(*spec["review_path"]))
        source_paths.append(category_root.joinpath(*spec["meta_path"]))

    if cache_path.exists() and source_paths and all(path.exists() and path.stat().st_mtime <= cache_path.stat().st_mtime for path in source_paths):
        try:
            return pd.read_parquet(cache_path).rename(columns=str.lower)
        except Exception:
            pass

    frames: list[pd.DataFrame] = []
    for spec in CATEGORY_EXPANSION_SPECS.values():
        review_path = category_root.joinpath(*spec["review_path"])
        meta_path = category_root.joinpath(*spec["meta_path"])
        if not review_path.exists() or not meta_path.exists():
            continue
        frame = _build_catalog_for_spec(
            meta_path=meta_path,
            review_path=review_path,
            source_dataset=str(spec["source_dataset"]),
            target_semantic_category=str(spec["target_semantic_category"]),
        )
        if not frame.empty:
            frames.append(frame)

    if not frames:
        return pd.DataFrame()

    catalog = pd.concat(frames, ignore_index=True, sort=False)
    try:
        catalog.to_parquet(cache_path, index=False)
    except Exception:
        pass
    return catalog

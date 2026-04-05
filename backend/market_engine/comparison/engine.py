from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from market_engine.models.base_features import normalize_product_category
from market_engine.recommendation.ontology import (
    expand_product_intent_tags,
    infer_product_type,
    semantic_category_family,
    semantic_similarity,
)
from market_engine.simulation.schemas import SimulationConfig


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _tokenize(value: str) -> set[str]:
    return {
        token
        for token in re.split(r"[^a-z0-9]+", value.lower())
        if token and len(token) > 1
    }


SEMANTIC_CATEGORY_KEYWORDS: dict[str, set[str]] = {
    "home_kitchen": {"pressure", "cooker", "kitchen", "cook", "cookware", "pot", "pan", "appliance", "household", "home", "lunch", "air", "fryer"},
    "home_living": {"sheet", "blanket", "bed", "bath", "doormat", "towel", "linen", "set", "chair", "table", "lamp", "decor", "storage", "sofa"},
    "beauty_personal_care": {"soap", "shampoo", "cream", "skin", "beauty", "care", "wash", "perfume", "serum", "cleanser", "lotion"},
    "essentials_daily": {"grocery", "food", "snack", "tea", "coffee", "daily", "detergent", "toothpaste", "essential", "household"},
    "electronics_computing": {"phone", "laptop", "tablet", "audio", "headphone", "tech", "smart", "notebook", "computer", "monitor", "keyboard", "mouse", "charger"},
    "office_school": {"study", "student", "school", "office", "stationery", "desk", "notebook", "pen", "pencil", "printer", "folder", "binder"},
    "sports_outdoor": {"sports", "football", "soccer", "basketball", "cricket", "badminton", "tennis", "volleyball", "ball", "bat", "racket", "gym", "training", "outdoor", "fitness"},
    "baby_kids": {"baby", "infant", "toddler", "newborn", "stroller", "diaper", "feeding", "bottle", "nursery", "pacifier", "wipes", "kids"},
    "fashion_accessories": {"watch", "jewelry", "fashion", "bag", "wallet", "accessory", "shoe", "sneaker", "belt", "travel"},
    "gift_lifestyle": {"gift", "premium", "luxury", "signature", "lifestyle"},
}


def _semantic_category(tokens: set[str], fallback: str = "general") -> str:
    best_category = fallback
    best_score = 0
    for category, words in SEMANTIC_CATEGORY_KEYWORDS.items():
        score = len(tokens.intersection(words))
        if score > best_score:
            best_score = score
            best_category = category
    return best_category


def _parse_budget_value(project_budget: float | str | None) -> float | None:
    if project_budget is None:
        return None
    if isinstance(project_budget, (int, float)):
        return float(project_budget)
    text = str(project_budget).strip().lower()
    if not text:
        return None
    if text in {"low", "small"}:
        return 5_000.0
    if text in {"medium", "mid"}:
        return 20_000.0
    if text in {"high", "large"}:
        return 75_000.0

    normalized = text.replace(",", "")
    if "lakh" in normalized:
        match = re.findall(r"\d+(?:\.\d+)?", normalized)
        if match:
            values = [float(item) * 100_000 for item in match]
            return float(sum(values) / len(values))
    if "k" in normalized:
        match = re.findall(r"\d+(?:\.\d+)?", normalized)
        if match:
            values = [float(item) * 1_000 for item in match]
            return float(sum(values) / len(values))
    match = re.findall(r"\d+(?:\.\d+)?", normalized)
    if not match:
        return None
    values = [float(item) for item in match]
    return float(sum(values) / len(values))


@dataclass(slots=True)
class DescriptionAnalysis:
    category: str
    semantic_category: str
    product_type: str
    target_segment: str
    features: list[str]
    positioning: str
    budget_scale: str


class ComparisonModeAnalyzer:
    def analyze(
        self,
        *,
        config: SimulationConfig,
        result_summary: dict[str, Any],
        market_summary: dict[str, Any],
        target_product: dict[str, Any],
        product_pool: pd.DataFrame,
    ) -> dict[str, Any]:
        mode = str(config.mode or "brutal")
        description = str(config.project_description or config.product_name)
        analysis = self._analyze_description(
            description=description,
            config=config,
            target_product=target_product,
        )
        frame = self._build_frame(product_pool, config=config, analysis=analysis)
        if frame.empty:
            return {
                "mode_used": mode,
                "comparable_products": [],
                "success_probability": round(float(result_summary.get("conversion_rate", 0.0)), 4),
                "competition_level": "unknown",
                "insights": [
                    "The comparison layer could not find enough catalog context, so it fell back to the raw market run."
                ],
                "extracted_category": analysis.category,
                "target_segment": analysis.target_segment,
                "budget_scale": analysis.budget_scale,
            }

        if mode == "skill_matched":
            comparison_frame = self._filter_skill_matched(
                frame=frame,
                config=config,
                analysis=analysis,
            )
        else:
            comparison_frame = frame.copy()

        comparison_frame = self._ensure_comparison_frame(comparison_frame, frame)
        success_probability, percentile = self._success_probability(
            frame=comparison_frame,
            result_summary=result_summary,
            market_summary=market_summary,
            harsh=(mode == "brutal"),
        )
        competition_level = self._competition_level(
            frame=comparison_frame,
            market_summary=market_summary,
            harsh=(mode == "brutal"),
        )
        comparable_source = comparison_frame
        comparable_sort = ["fit_score", "market_score"]
        if mode == "brutal":
            comparable_source = frame
            comparable_sort = ["fit_score", "market_score", "organic_discovery_score"]
        comparable_products = (
            comparable_source.sort_values(comparable_sort, ascending=False)
            .drop_duplicates(subset=["product_name", "brand_name", "source_dataset"], keep="first")
            .head(5)["product_name"]
            .astype(str)
            .tolist()
        )
        insights = self._build_insights(
            mode=mode,
            analysis=analysis,
            frame=comparison_frame,
            success_probability=success_probability,
            percentile=percentile,
            competition_level=competition_level,
            market_summary=market_summary,
            result_summary=result_summary,
        )
        return {
            "mode_used": mode,
            "comparable_products": comparable_products,
            "success_probability": round(success_probability, 4),
            "competition_level": competition_level,
            "insights": insights,
            "extracted_category": analysis.category,
            "semantic_category": analysis.semantic_category,
            "target_segment": analysis.target_segment,
            "budget_scale": analysis.budget_scale,
            "comparable_count": int(comparison_frame.shape[0]),
        }

    def _build_frame(self, product_pool: pd.DataFrame, *, config: SimulationConfig, analysis: DescriptionAnalysis) -> pd.DataFrame:
        if product_pool.empty:
            return pd.DataFrame()
        frame = product_pool.copy()
        effective_price = float(config.price * (1 - config.discount / 100))
        if "effective_price" in frame.columns:
            frame["effective_price"] = frame["effective_price"].astype(float)
        else:
            frame["effective_price"] = (
                frame["base_price"].astype(float)
                * (1 - (frame.get("base_discount", pd.Series(0.0, index=frame.index)).astype(float) / 100))
            ).clip(lower=1.0)
        frame["market_score"] = (
            frame["base_popularity"].astype(float) * 0.32
            + frame["quality_score"].astype(float) * 0.24
            + frame["organic_discovery_score"].astype(float) * 0.18
            + frame["review_score"].astype(float) * 0.12
            + frame["brand_trust_score"].astype(float) * 0.08
            + frame["shipping_score"].astype(float) * 0.06
        ).clip(0.05, 0.99)
        frame["price_fit"] = (1 - np.abs(frame["effective_price"] - effective_price) / max(effective_price, 1.0)).clip(-1.0, 1.0)
        if "semantic_category" in frame.columns:
            frame["semantic_category"] = frame["semantic_category"].fillna("general").astype(str)
        else:
            frame["semantic_category"] = [
                _semantic_category(
                    _tokenize(f"{row.get('category', '')} {row.get('product_name', '')}"),
                    fallback=str(row.get("category", "general")),
                )
                for _, row in frame.iterrows()
            ]
        frame["category_key"] = frame.apply(
            lambda row: normalize_product_category(
                product_name=str(row.get("product_name", "")),
                raw_category=str(row.get("raw_category", row.get("category", ""))),
            ),
            axis=1,
        )
        frame["category_family"] = frame["semantic_category"].astype(str).apply(semantic_category_family)
        frame["product_type"] = frame.apply(
            lambda row: infer_product_type(
                product_name=str(row.get("product_name", "")),
                raw_category=str(row.get("raw_category", row.get("category", ""))),
                semantic_category=str(row.get("semantic_category", "general")),
            ),
            axis=1,
        )
        target_tags = expand_product_intent_tags(
            product_name=f"{config.product_name} {config.project_description or ''}",
            raw_category=config.project_description,
            semantic_category=analysis.semantic_category,
        )
        frame["intent_overlap"] = frame.apply(
            lambda row: len(
                target_tags.intersection(
                    expand_product_intent_tags(
                        product_name=str(row.get("product_name", "")),
                        raw_category=str(row.get("raw_category", row.get("category", ""))),
                        semantic_category=str(row.get("semantic_category", "general")),
                    )
                )
            ) / max(min(len(target_tags), 12), 1),
            axis=1,
        )
        frame["product_type_match"] = frame["product_type"].astype(str).eq(analysis.product_type).astype(float)
        frame["fit_score"] = (
            frame["market_score"].astype(float) * 0.3
            + frame["price_fit"].astype(float) * 0.18
            + frame["semantic_category"].astype(str).eq(analysis.semantic_category).astype(float) * 0.2
            + frame["product_type_match"].astype(float) * 0.22
            + frame["intent_overlap"].astype(float) * 0.1
        )
        return frame

    def _analyze_description(
        self,
        *,
        description: str,
        config: SimulationConfig,
        target_product: dict[str, Any],
    ) -> DescriptionAnalysis:
        tokens = _tokenize(description)
        feature_keywords = {
            "premium": {"premium", "luxury", "high", "flagship", "signature"},
            "budget": {"budget", "affordable", "cheap", "mass", "value"},
            "smart": {"smart", "ai", "intelligent", "automated", "connected"},
            "portable": {"portable", "travel", "compact", "lightweight"},
            "family": {"family", "home", "kitchen", "household"},
            "student": {"student", "study", "campus", "college"},
            "creator": {"creator", "social", "influencer", "viral"},
            "eco": {"eco", "green", "sustainable"},
        }
        features = [
            label
            for label, words in feature_keywords.items()
            if tokens.intersection(words)
        ]
        if not features:
            features = ["general"]

        if tokens.intersection({"premium", "luxury", "flagship", "exclusive"}):
            target_segment = "premium"
        elif tokens.intersection({"budget", "affordable", "mass", "value", "daily"}):
            target_segment = "budget"
        elif tokens.intersection({"viral", "gift", "impulse", "trending", "flash"}):
            target_segment = "impulsive"
        else:
            affinities = {
                "budget": float(target_product.get("budget_affinity", 0.33)),
                "premium": float(target_product.get("premium_affinity", 0.33)),
                "impulsive": float(target_product.get("impulsive_affinity", 0.33)),
            }
            target_segment = max(affinities, key=affinities.get)

        positioning = "core"
        if tokens.intersection({"premium", "luxury", "flagship", "exclusive"}):
            positioning = "premium"
        elif tokens.intersection({"budget", "affordable", "cheap", "value"}):
            positioning = "value"
        elif float(config.price) >= float(target_product.get("effective_price", config.price)) * 1.15:
            positioning = "premium"
        elif float(config.price) <= float(target_product.get("effective_price", config.price)) * 0.85:
            positioning = "value"

        budget_value = _parse_budget_value(config.project_budget)
        reference = max(float(config.price) * 100, 12_000.0)
        if budget_value is None:
            budget_scale = "medium"
        elif budget_value <= reference * 0.6:
            budget_scale = "low"
        elif budget_value >= reference * 1.8:
            budget_scale = "high"
        else:
            budget_scale = "medium"

        category = str(target_product.get("category", "general"))
        normalized_category = normalize_product_category(
            product_name=config.product_name,
            raw_category=f"{description} {category}",
        )
        semantic_category = str(target_product.get("semantic_category") or _semantic_category(tokens, fallback=normalized_category))
        product_type = infer_product_type(
            product_name=f"{config.product_name} {description}",
            raw_category=f"{description} {category}",
            semantic_category=semantic_category,
        )
        return DescriptionAnalysis(
            category=normalized_category,
            semantic_category=semantic_category,
            product_type=product_type,
            target_segment=target_segment,
            features=features,
            positioning=positioning,
            budget_scale=budget_scale,
        )

    def _filter_skill_matched(
        self,
        *,
        frame: pd.DataFrame,
        config: SimulationConfig,
        analysis: DescriptionAnalysis,
    ) -> pd.DataFrame:
        effective_price = float(config.price * (1 - config.discount / 100))
        name_tokens = _tokenize(config.product_name)
        name_pattern = "|".join(re.escape(word) for word in name_tokens)
        name_match = (
            frame["product_name"].astype(str).str.lower().str.contains(name_pattern, regex=True)
            if name_pattern
            else pd.Series(False, index=frame.index)
        )
        filtered = frame.loc[
            (frame["semantic_category"].astype(str) == analysis.semantic_category)
            | (frame["category_key"].astype(str) == analysis.category)
            | (frame["product_type"].astype(str) == analysis.product_type)
            | name_match
        ].copy()
        if filtered.empty:
            filtered = frame.copy()

        exact_type_filtered = filtered.loc[filtered["product_type"].astype(str) == analysis.product_type].copy()
        if exact_type_filtered.shape[0] >= 3:
            filtered = exact_type_filtered

        if analysis.positioning == "premium":
            filtered = filtered.loc[filtered["variant_tier"].astype(str).isin(["core", "premium"])].copy()
        elif analysis.positioning == "value":
            filtered = filtered.loc[filtered["variant_tier"].astype(str).isin(["value", "core"])].copy()

        if analysis.target_segment in {"budget", "premium", "impulsive"}:
            affinity_column = f"{analysis.target_segment}_affinity"
            if affinity_column in filtered.columns:
                filtered = filtered.loc[filtered[affinity_column].astype(float) >= 0.28].copy()

        price_lower = effective_price * 0.62
        price_upper = effective_price * 1.45
        price_filtered = filtered.loc[
            filtered["effective_price"].astype(float).between(price_lower, price_upper)
        ].copy()
        if not price_filtered.empty:
            filtered = price_filtered

        if analysis.budget_scale == "low":
            budget_filtered = filtered.loc[
                filtered["effective_price"].astype(float) <= frame["effective_price"].astype(float).quantile(0.45)
            ].copy()
            if not budget_filtered.empty:
                filtered = budget_filtered
        elif analysis.budget_scale == "high":
            budget_filtered = filtered.loc[
                filtered["effective_price"].astype(float) >= frame["effective_price"].astype(float).quantile(0.4)
            ].copy()
            if not budget_filtered.empty:
                filtered = budget_filtered
        else:
            lower = frame["effective_price"].astype(float).quantile(0.2)
            upper = frame["effective_price"].astype(float).quantile(0.82)
            budget_filtered = filtered.loc[
                filtered["effective_price"].astype(float).between(lower, upper)
            ].copy()
            if not budget_filtered.empty:
                filtered = budget_filtered

        semantic_match = filtered["semantic_category"].astype(str).apply(
            lambda value: semantic_similarity(analysis.semantic_category, str(value))
        )
        family_match = filtered["category_family"].astype(str).eq(
            semantic_category_family(analysis.semantic_category)
        ).astype(float)
        product_type_match = filtered["product_type"].astype(str).eq(analysis.product_type).astype(float)
        filtered["fit_score"] = (
            filtered["price_fit"].astype(float) * 0.28
            + filtered["category_key"].astype(str).eq(analysis.category).astype(float) * 0.2
            + semantic_match.astype(float) * 0.12
            + product_type_match.astype(float) * 0.24
            + filtered["intent_overlap"].astype(float) * 0.12
            + family_match.astype(float) * 0.04
            + filtered.get(f"{analysis.target_segment}_affinity", pd.Series(0.33, index=filtered.index)).astype(float) * 0.16
            + (filtered["variant_tier"].astype(str) == analysis.positioning).astype(float) * 0.12
            + filtered["market_score"].astype(float) * 0.12
        )
        return (
            filtered.sort_values(["fit_score", "market_score"], ascending=False)
            .drop_duplicates(subset=["product_name", "brand_name", "source_dataset"], keep="first")
            .head(18)
        )

    def _ensure_comparison_frame(self, frame: pd.DataFrame, fallback: pd.DataFrame) -> pd.DataFrame:
        if not frame.empty:
            return frame.copy()
        if fallback.empty:
            return fallback.copy()
        fallback = fallback.copy()
        fallback["fit_score"] = fallback["market_score"].astype(float)
        return fallback.sort_values("fit_score", ascending=False).head(18)

    def _success_probability(
        self,
        *,
        frame: pd.DataFrame,
        result_summary: dict[str, Any],
        market_summary: dict[str, Any],
        harsh: bool,
    ) -> tuple[float, float]:
        conversion = float(result_summary.get("conversion_rate", 0.0))
        revenue_quality = 1.0
        gross_revenue = float(market_summary.get("gross_revenue", 0.0) or 0.0)
        refund_value = float(market_summary.get("refund_value", 0.0) or 0.0)
        if gross_revenue > 0:
            revenue_quality = _clip(1 - (refund_value / gross_revenue), 0.0, 1.0)
        base_signal = _clip(
            conversion * 0.42
            + float(market_summary.get("average_active_conversion_rate", conversion)) * 0.18
            + float(market_summary.get("target_visibility_rate", 0.0) or 0.0) * 0.12
            + float(market_summary.get("recommendation_lift", 0.0) or 0.0) * 0.08
            + float(market_summary.get("average_final_satisfaction", 0.0) or 0.0) * 0.12
            + revenue_quality * 0.08,
            0.02,
            0.98,
        )
        frame_scores = frame["market_score"].astype(float).to_numpy()
        percentile = float((frame_scores <= base_signal).mean()) if frame_scores.size else base_signal
        top_benchmark = float(np.percentile(frame_scores, 90)) if frame_scores.size else base_signal
        if harsh:
            success_probability = _clip(
                base_signal * 0.56 + percentile * 0.24 - max(0.0, top_benchmark - base_signal) * 0.26 + 0.05,
                0.04,
                0.96,
            )
        else:
            success_probability = _clip(
                base_signal * 0.58 + percentile * 0.32 + 0.08,
                0.08,
                0.98,
            )
        return success_probability, percentile

    def _competition_level(
        self,
        *,
        frame: pd.DataFrame,
        market_summary: dict[str, Any],
        harsh: bool,
    ) -> str:
        competitor_purchases = float(market_summary.get("competitor_purchases", 0.0) or 0.0)
        avg_score = float(frame["market_score"].astype(float).mean()) if not frame.empty else 0.5
        density = frame.shape[0]
        pressure = density * 0.03 + avg_score * 0.4 + competitor_purchases * 0.008 + (0.14 if harsh else 0.0)
        if pressure >= 0.95:
            return "extreme"
        if pressure >= 0.72:
            return "high"
        if pressure >= 0.48:
            return "moderate"
        return "contained"

    def _build_insights(
        self,
        *,
        mode: str,
        analysis: DescriptionAnalysis,
        frame: pd.DataFrame,
        success_probability: float,
        percentile: float,
        competition_level: str,
        market_summary: dict[str, Any],
        result_summary: dict[str, Any],
    ) -> list[str]:
        insights: list[str] = []
        if mode == "skill_matched":
            insights.append(
                f"Skill-matched mode compared this project against {frame.shape[0]} similarly positioned {analysis.category.replace('_', ' ')} offers in the {analysis.budget_scale} budget band."
            )
            insights.append(
                f"Within that fair segment, the project looks {('above average' if percentile >= 0.6 else 'competitive but improvable' if percentile >= 0.4 else 'below the stronger peers')} with a relative success probability of {success_probability:.0%}."
            )
        else:
            insights.append(
                f"Brutal mode compared the project against the full market context of {frame.shape[0]} catalog competitors, including stronger incumbents outside its natural scale."
            )
            insights.append(
                f"In that harsher view, the project still lands at {success_probability:.0%}, but the competition level is {competition_level} and the global percentile sits at {percentile:.0%}."
            )

        recommendation_lift = float(market_summary.get("recommendation_lift", 0.0) or 0.0)
        if recommendation_lift < 0.08:
            insights.append("Discovery is not pulling enough weight yet; stronger positioning or creator/channel fit would help the project separate from competitors.")
        else:
            insights.append("Marketplace visibility is helping meaningfully, which suggests the product story and discovery channels are aligned well enough to scale.")

        conversion = float(result_summary.get("conversion_rate", 0.0) or 0.0)
        if conversion < 0.35:
            insights.append("The biggest improvement lever is offer-market fit: sharpen pricing, targeting, or differentiation before expecting major market share gains.")
        elif conversion > 0.65 and mode == "brutal":
            insights.append("The core offer is strong even under harsh competition, but dominant players can still compress upside through stronger brand gravity and distribution.")
        else:
            insights.append("The current performance is credible, but tightening pricing and positioning would make the project more defensible against similar competitors.")
        return insights

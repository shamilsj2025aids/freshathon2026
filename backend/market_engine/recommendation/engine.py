from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans

from app.core.config import get_settings
from market_engine.customer_types import normalize_customer_family
from market_engine.models.behavior_layer import has_recognized_brand
from market_engine.recommendation.knowledge import RecommendationKnowledge
from market_engine.recommendation.ontology import (
    build_market_identity,
    expand_product_intent_tags,
    infer_brand_from_product_name,
    infer_product_type,
    infer_semantic_category,
    product_type_similarity,
    semantic_category_family,
    semantic_category_label,
    semantic_similarity,
)
from market_engine.recommendation.category_expansion import load_category_expansion_catalog
from market_engine.simulation.schemas import MarketState, RecommendationContext, RecommendedProduct, SimulationConfig

TARGET_PRODUCT_ID = "target:main"
CHANNELS = ("search", "ads", "recommendation", "direct", "social")
STRICT_FALLBACK_FAMILIES = {"sports", "office", "baby"}
TARGETED_FALLBACK_SOURCES = {
    "sports": {"amazon_reviews_2023_sports"},
    "office": {"amazon_reviews_2023_office"},
    "baby": {"amazon_reviews_2023_baby"},
}
POSITION_BIAS_CURVE = {
    1: 1.0,
    2: 0.68,
    3: 0.52,
    4: 0.4,
    5: 0.31,
    6: 0.24,
    7: 0.18,
    8: 0.14,
    9: 0.1,
    10: 0.08,
}


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _normalize_array(values: np.ndarray) -> np.ndarray:
    if values.size == 0:
        return values.astype(float)
    lower = float(np.min(values))
    upper = float(np.max(values))
    if abs(upper - lower) < 1e-9:
        return np.ones_like(values, dtype=float)
    return (values.astype(float) - lower) / (upper - lower)


def _softmax(values: np.ndarray, temperature: float = 0.18) -> np.ndarray:
    if values.size == 0:
        return values.astype(float)
    stabilized = (values.astype(float) - float(np.max(values))) / max(temperature, 1e-6)
    exp_values = np.exp(stabilized)
    total = float(np.sum(exp_values))
    if total <= 0:
        return np.full(values.shape, 1.0 / max(values.size, 1), dtype=float)
    return exp_values / total


def _stable_seed(value: str) -> int:
    return sum(ord(character) for character in str(value))


def _tokenize(value: str) -> set[str]:
    return {
        token
        for token in str(value).lower().replace("-", " ").split()
        if token
    }


def _has_usable_identity(product_name: str) -> bool:
    cleaned = str(product_name or "").strip()
    if cleaned.lower() in {"", "nan", "none", "null"}:
        return False
    if len(cleaned) < 3:
        return False
    return True


def _identity_source(row: pd.Series, explicit_product_name: str) -> str:
    source_dataset = str(row.get("source_dataset", ""))
    if bool(row.get("catalog_identity_locked", False)):
        return "real_catalog"
    if source_dataset in {
        "amazon_esci",
        "amazon_m2",
        "amazon_reviews_2023_sports",
        "amazon_reviews_2023_office",
        "amazon_reviews_2023_baby",
    } and _has_usable_identity(explicit_product_name):
        return "real_catalog"
    if _has_usable_identity(explicit_product_name):
        return "normalized_catalog"
    return "synthetic"


def _intent_overlap_score(target_tags: set[str], row: pd.Series) -> float:
    candidate_tags = expand_product_intent_tags(
        product_name=str(row.get("product_name", "")),
        raw_category=str(row.get("raw_category", row.get("category", ""))),
        semantic_category=str(row.get("semantic_category", "general")),
    )
    if not target_tags:
        return 0.0
    return _clip(len(target_tags.intersection(candidate_tags)) / max(min(len(target_tags), 12), 1), 0.0, 1.0)


def _selection_reason(
    *,
    target_semantic_category: str,
    target_product_type: str,
    target_price: float,
    row: pd.Series,
) -> str:
    reasons: list[str] = []
    if str(row.get("product_type", "")) == target_product_type:
        reasons.append("exact product-type match")
    elif product_type_similarity(target_product_type, str(row.get("product_type", ""))) >= 0.4:
        reasons.append("close subtype match")
    if str(row.get("semantic_category", "")) == target_semantic_category:
        reasons.append("same semantic category")
    elif semantic_category_family(str(row.get("semantic_category", "general"))) == semantic_category_family(target_semantic_category):
        reasons.append("same category family")
    price_gap = abs(float(row.get("base_price", target_price) or target_price) - target_price) / max(target_price, 1.0)
    if price_gap <= 0.18:
        reasons.append("very close price band")
    elif price_gap <= 0.4:
        reasons.append("similar price band")
    if float(row.get("quality_score", 0.0) or 0.0) >= 0.74:
        reasons.append("strong quality signal")
    if float(row.get("brand_trust_score", 0.0) or 0.0) >= 0.72:
        reasons.append("high trust signal")
    return ", ".join(reasons[:3]) if reasons else "fallback competitor"


def get_position_adjusted_visibility(base_visibility: float, rank_position: int | None) -> float:
    bias = POSITION_BIAS_CURVE.get(int(rank_position or 10), 0.05)
    return float(base_visibility * bias)


def get_browse_abandonment_multiplier(session_depth: int) -> float:
    if session_depth <= 3:
        return 1.0
    if session_depth <= 6:
        return 0.75
    if session_depth <= 9:
        return 0.55
    return 0.35


def _logistics_profile(category: str, base_price: float, variant_tier: str, source_dataset: str) -> tuple[float, float]:
    category_lower = category.lower()
    profile = "standard"
    if any(token in category_lower for token in ("moveis", "furniture", "tool", "ferramentas", "garden", "living")):
        profile = "bulky"
    elif any(token in category_lower for token in ("cama", "banho", "sheet", "blanket", "bed", "set", "home", "kitchen", "bedding")):
        profile = "home"
    elif any(token in category_lower for token in ("beauty", "beleza", "watch", "watches", "fashion", "shoe", "bag", "baby", "office", "school")):
        profile = "small"
    elif any(token in category_lower for token in ("electronics", "computing", "mobile", "informatica", "laptop", "phone", "tech", "audio", "wearables", "accessories", "sports", "outdoor")):
        profile = "tech"

    base_days = {"small": 2.4, "tech": 3.1, "home": 4.0, "bulky": 5.4, "standard": 3.6}[profile]
    base_cost = {"small": 4.3, "tech": 7.2, "home": 8.1, "bulky": 13.6, "standard": 6.4}[profile]
    jitter_seed = _stable_seed(f"{category}:{source_dataset}:{variant_tier}")
    day_jitter = ((jitter_seed % 9) - 4) * 0.18
    cost_jitter = ((jitter_seed % 11) - 5) * 0.28
    price_component = min(base_price * 0.018, 9.0)
    if variant_tier == "premium":
        base_days -= 0.45
        base_cost += 1.7
    elif variant_tier == "value":
        base_days += 0.28
        base_cost -= 0.45
    shipping_days = _clip(base_days + day_jitter, 1.2, 8.0)
    shipping_cost = _clip(base_cost + price_component + cost_jitter, 1.5, 35.0)
    return shipping_days, shipping_cost


def _risk_profile(
    *,
    quality_score: float,
    review_score: float,
    brand_trust_score: float,
    shipping_days: float,
    shipping_cost: float,
    base_price: float,
) -> tuple[float, float]:
    shipping_ratio = shipping_cost / max(base_price, 1.0)
    return_risk = _clip(
        0.026
        + max(0.0, 0.66 - quality_score) * 0.12
        + max(0.0, 0.62 - review_score) * 0.06
        + max(0.0, shipping_days - 4.2) * 0.01
        + max(0.0, shipping_ratio - 0.11) * 0.1,
        0.015,
        0.18,
    )
    cancellation_risk = _clip(
        0.014
        + max(0.0, 0.6 - brand_trust_score) * 0.08
        + max(0.0, shipping_days - 3.6) * 0.012
        + max(0.0, shipping_ratio - 0.1) * 0.08,
        0.008,
        0.12,
    )
    return return_risk, cancellation_risk


@dataclass(slots=True)
class RecommendationBatch:
    contexts: dict[str, RecommendationContext]
    target_visibility_rate: float
    average_recommendation_boost: float
    recommendation_lift: float
    product_visibility: list[dict[str, Any]]
    recommended_counts: dict[str, int]
    dominant_channel: str
    channel_mix: dict[str, float] = field(default_factory=dict)
    channel_impressions: dict[str, int] = field(default_factory=dict)
    offers: pd.DataFrame = field(default_factory=pd.DataFrame)


class MarketRecommendationEngine:
    def __init__(self, knowledge: RecommendationKnowledge | None, config: SimulationConfig, rng: np.random.Generator, top_n: int = 4) -> None:
        self.knowledge = knowledge or RecommendationKnowledge(enabled=False)
        self.config = config
        self.rng = rng
        self.top_n = int(max(3, min(top_n, 5)))
        self.enabled = bool(self.knowledge.enabled and not self.knowledge.catalog.empty)
        self.product_pool = self._build_product_pool()
        self.product_ids = self.product_pool["product_id"].astype(str).tolist() if not self.product_pool.empty else [TARGET_PRODUCT_ID]
        self.product_stats = self._build_product_stats()
        self.agent_cluster_map: dict[str, int] = {}
        self.cluster_product_scores = pd.DataFrame()
        self.agent_product_memory = pd.DataFrame()
        self.total_target_recommended = 0
        self.total_target_not_recommended = 0
        self.total_target_recommended_buys = 0
        self.total_target_not_recommended_buys = 0
        self.total_competitor_purchases = 0
        self.total_channel_impressions = {channel: 0 for channel in CHANNELS}
        self.total_channel_purchases = {channel: 0 for channel in CHANNELS}

    def _build_product_stats(self) -> pd.DataFrame:
        if self.product_pool.empty:
            return pd.DataFrame(
                {
                    "product_name": [self.config.product_name],
                    "category": [semantic_category_label("general")],
                    "product_type": ["general_product"],
                    "variant_tier": ["core"],
                    "source_dataset": ["simulation"],
                    "brand_name": ["Velaro Everyday Pick Core"],
                    "identity_source": ["simulation"],
                    "base_popularity": [0.5],
                    "quality_score": [0.55],
                    "organic_discovery_score": [0.55],
                    "shipping_days": [3.4],
                    "shipping_cost": [6.8],
                    "return_risk": [0.045],
                    "cancellation_risk": [0.025],
                    "recommendations": [0],
                    "impressions": [0],
                    "purchases": [0],
                },
                index=[TARGET_PRODUCT_ID],
            )
        return self.product_pool.set_index("product_id")[
            [
                "product_name",
                "category",
                "product_type",
                "variant_tier",
                "source_dataset",
                "brand_name",
                "identity_source",
                "base_popularity",
                "quality_score",
                "organic_discovery_score",
                "shipping_days",
                "shipping_cost",
                "return_risk",
                "cancellation_risk",
            ]
        ].assign(recommendations=0, impressions=0, purchases=0)

    def prepare_agents(self, agents: list[Any]) -> None:
        if not agents:
            return
        agent_frame = pd.DataFrame(
            [
                {
                    "agent_id": agent.agent_id,
                    "customer_type": agent.customer_type,
                    "customer_family": normalize_customer_family(agent.customer_type),
                    "budget": float(agent.budget),
                    "reference_price": float(agent.reference_price),
                    "deal_hunger": float(agent.deal_hunger),
                    "price_sensitivity": float(agent.price_sensitivity),
                    "impulse_bias": float(agent.impulse_bias),
                    "risk_aversion": float(agent.risk_aversion),
                    "trust_preference": float(getattr(agent, "trust_preference", 0.5)),
                    "review_sensitivity": float(getattr(agent, "review_sensitivity", 0.5)),
                    "shipping_preference": float(getattr(agent, "shipping_preference", 0.5)),
                }
                for agent in agents
            ]
        )
        numeric = agent_frame[
            [
                "budget",
                "reference_price",
                "deal_hunger",
                "price_sensitivity",
                "impulse_bias",
                "risk_aversion",
                "trust_preference",
                "review_sensitivity",
                "shipping_preference",
            ]
        ].astype(float)
        normalized = (numeric - numeric.mean()) / numeric.std().replace(0, 1)
        cluster_count = max(2, min(4, max(2, int(round(len(agents) ** 0.5 / 2)))))
        labels = (
            np.arange(len(agents)) % cluster_count
            if len(agents) <= cluster_count
            else KMeans(n_clusters=cluster_count, n_init=20, random_state=41).fit_predict(normalized)
        )
        agent_frame["cluster_id"] = labels
        self.agent_cluster_map = dict(zip(agent_frame["agent_id"], agent_frame["cluster_id"]))
        self.agent_product_memory = pd.DataFrame(0.0, index=agent_frame["agent_id"].astype(str), columns=self.product_ids)
        rows = []
        for cluster_id, cluster_agents in agent_frame.groupby("cluster_id"):
            mix = (
                cluster_agents["customer_family"]
                .value_counts(normalize=True)
                .reindex(["budget", "premium", "impulsive"], fill_value=0.0)
            )
            reference = float(cluster_agents["reference_price"].mean())
            budget = float(cluster_agents["budget"].mean())
            trust = float(cluster_agents["trust_preference"].mean())
            review = float(cluster_agents["review_sensitivity"].mean())
            shipping = float(cluster_agents["shipping_preference"].mean())
            row: dict[str, float | int] = {"cluster_id": int(cluster_id)}
            for _, product in self.product_pool.iterrows():
                type_affinity = (
                    float(product["budget_affinity"]) * float(mix["budget"])
                    + float(product["premium_affinity"]) * float(mix["premium"])
                    + float(product["impulsive_affinity"]) * float(mix["impulsive"])
                )
                price_alignment = _clip(1 - abs(float(product["base_price"]) - reference) / max(reference, 1.0), 0.0, 1.0)
                budget_fit = _clip(
                    1 - max(0.0, (float(product["base_price"]) / max(budget, 1.0)) - 0.72) / 0.58,
                    0.0,
                    1.0,
                )
                shipping_days = float(product["shipping_days"])
                shipping_cost = float(product["shipping_cost"])
                shipping_alignment = _clip(
                    (1 - ((shipping_days - 1.2) / 6.8)) * 0.62
                    + (1 - min(shipping_cost / max(budget, 1.0), 0.18) / 0.18) * 0.38,
                    0.0,
                    1.0,
                )
                quality_alignment = (
                    float(product["review_score"]) * review * 0.28
                    + float(product["brand_trust_score"]) * trust * 0.24
                    + float(product["seller_reputation"]) * trust * 0.18
                    + shipping_alignment * shipping * 0.12
                )
                row[str(product["product_id"])] = (
                    float(product["base_popularity"]) * 0.16
                    + float(product["organic_discovery_score"]) * 0.08
                    + type_affinity * 0.24
                    + price_alignment * 0.14
                    + budget_fit * 0.1
                    + quality_alignment * 0.2
                    + shipping_alignment * 0.08
                )
            rows.append(row)
        self.cluster_product_scores = pd.DataFrame(rows).set_index("cluster_id")

    def recommend(self, agents: list[Any], market_state: MarketState) -> RecommendationBatch:
        if not agents:
            return RecommendationBatch({}, 0.0, 0.0, 0.0, [], {}, "organic", {}, {}, pd.DataFrame())
        if not self.agent_cluster_map:
            self.prepare_agents(agents)

        agent_frame = pd.DataFrame(
            [
                {
                    "agent_id": agent.agent_id,
                    "customer_type": agent.customer_type,
                    "customer_family": normalize_customer_family(agent.customer_type),
                    "budget": float(agent.budget),
                    "reference_price": float(agent.reference_price),
                    "deal_hunger": float(agent.deal_hunger),
                    "impulse_bias": float(agent.impulse_bias),
                    "trust_preference": float(getattr(agent, "trust_preference", 0.5)),
                    "review_sensitivity": float(getattr(agent, "review_sensitivity", 0.5)),
                    "shipping_preference": float(getattr(agent, "shipping_preference", 0.5)),
                    "search_affinity": float(getattr(agent, "channel_affinity", lambda _: 0.0)("search")),
                    "ads_affinity": float(getattr(agent, "channel_affinity", lambda _: 0.0)("ads")),
                    "recommendation_affinity": float(getattr(agent, "channel_affinity", lambda _: 0.0)("recommendation")),
                    "direct_affinity": float(getattr(agent, "channel_affinity", lambda _: 0.0)("direct")),
                    "social_affinity": float(getattr(agent, "channel_affinity", lambda _: 0.0)("social")),
                }
                for agent in agents
            ]
        )
        offers = self._build_daily_offers(market_state)
        product_ids = offers["product_id"].astype(str).tolist()
        target_index = product_ids.index(TARGET_PRODUCT_ID)
        popularity_vector = offers["visibility_score"].astype(float).to_numpy()
        cluster_ids = agent_frame["agent_id"].map(self.agent_cluster_map).fillna(0).astype(int).tolist()
        collaborative = self.cluster_product_scores.reindex(cluster_ids).fillna(0.28)[product_ids].to_numpy(dtype=float)
        reference = agent_frame["reference_price"].astype(float).to_numpy()[:, None]
        budget = agent_frame["budget"].astype(float).to_numpy()[:, None]
        deal_hunger = agent_frame["deal_hunger"].astype(float).to_numpy()[:, None]
        offer_price = offers["effective_price"].astype(float).to_numpy()[None, :]
        offer_discount = offers["discount"].astype(float).to_numpy()[None, :]
        price_alignment = np.clip(1 - (np.abs(offer_price - reference) / np.maximum(reference, 1.0)), 0.0, 1.0)
        budget_fit = np.clip(1 - np.maximum(0.0, (offer_price / np.maximum(budget, 1.0)) - 0.72) / 0.62, 0.0, 1.0)
        discount_alignment = np.clip((offer_discount / 40.0) * deal_hunger, 0.0, 1.0)
        memory_matrix = self.agent_product_memory.reindex(agent_frame["agent_id"].astype(str)).fillna(0.0)[product_ids].to_numpy(dtype=float)
        category_matrix = np.array(
            [
                [float(getattr(agent, "category_affinity", lambda _: 0.0)(str(category))) for category in offers["category"].astype(str)]
                for agent in agents
            ],
            dtype=float,
        )
        category_alignment = np.clip((category_matrix + 0.35) / 0.9, 0.0, 1.0)
        brand_matrix = np.array(
            [
                [float(getattr(agent, "brand_affinity", lambda _: 0.0)(str(brand_name))) for brand_name in offers["brand_name"].astype(str)]
                for agent in agents
            ],
            dtype=float,
        )
        brand_loyalty_positive = np.clip((brand_matrix + 0.4) / 1.05, 0.0, 1.0)
        affinity_lookup = {
            "budget": offers["budget_affinity"].astype(float).to_numpy(),
            "premium": offers["premium_affinity"].astype(float).to_numpy(),
            "impulsive": offers["impulsive_affinity"].astype(float).to_numpy(),
        }
        customer_affinity = np.vstack(
            [
                affinity_lookup.get(customer_family, affinity_lookup["budget"])
                for customer_family in agent_frame["customer_family"].astype(str)
            ]
        )
        review_vector = offers["review_score"].astype(float).to_numpy()[None, :]
        brand_vector = offers["brand_trust_score"].astype(float).to_numpy()[None, :]
        seller_vector = offers["seller_reputation"].astype(float).to_numpy()[None, :]
        shipping_vector = offers["shipping_score"].astype(float).to_numpy()[None, :]
        quality_vector = offers["quality_score"].astype(float).to_numpy()[None, :]
        organic_vector = offers["organic_discovery_score"].astype(float).to_numpy()[None, :]
        shipping_days_vector = offers["shipping_days"].astype(float).to_numpy()[None, :]
        shipping_cost_vector = offers["shipping_cost"].astype(float).to_numpy()[None, :]
        trust = agent_frame["trust_preference"].astype(float).to_numpy()[:, None]
        review = agent_frame["review_sensitivity"].astype(float).to_numpy()[:, None]
        shipping = agent_frame["shipping_preference"].astype(float).to_numpy()[:, None]
        impulse = agent_frame["impulse_bias"].astype(float).to_numpy()[:, None]
        quality_alignment = (
            review_vector * review * 0.34
            + brand_vector * trust * 0.28
            + seller_vector * trust * 0.22
            + shipping_vector * shipping * 0.16
        ).clip(0.0, 1.0)
        delivery_speed = np.clip(1 - ((shipping_days_vector - 1.2) / 6.8), 0.0, 1.0)
        shipping_cost_fit = np.clip(
            1 - np.maximum(0.0, (shipping_cost_vector / np.maximum(budget, 1.0)) - 0.04) / 0.16,
            0.0,
            1.0,
        )
        shipping_alignment = (delivery_speed * 0.58 + shipping_cost_fit * 0.42) * shipping
        content_alignment = (
            customer_affinity * 0.24
            + price_alignment * 0.18
            + budget_fit * 0.14
            + discount_alignment * 0.08
            + category_alignment * 0.14
            + memory_matrix * 0.1
            + brand_loyalty_positive * 0.12
        ).clip(0.0, 1.0)

        search_channel = market_state.channel_mix.get("search", 0.0) * agent_frame["search_affinity"].astype(float).to_numpy()[:, None] * (
            price_alignment * 0.34 + budget_fit * 0.18 + quality_vector * 0.18 + customer_affinity * 0.16 + organic_vector * 0.14
        )
        ads_channel = market_state.channel_mix.get("ads", 0.0) * agent_frame["ads_affinity"].astype(float).to_numpy()[:, None] * (
            discount_alignment * 0.32 + popularity_vector[None, :] * 0.22 + quality_vector * 0.16 + (offer_discount / 35.0) * 0.16 + market_state.social_proof * 0.14
        )
        recommendation_channel = market_state.channel_mix.get("recommendation", 0.0) * agent_frame["recommendation_affinity"].astype(float).to_numpy()[:, None] * (
            popularity_vector[None, :] * 0.24 + collaborative * 0.24 + content_alignment * 0.18 + quality_alignment * 0.16 + organic_vector * 0.18
        )
        direct_channel = market_state.channel_mix.get("direct", 0.0) * agent_frame["direct_affinity"].astype(float).to_numpy()[:, None] * (
            brand_loyalty_positive * 0.34 + brand_vector * 0.22 + seller_vector * 0.18 + quality_vector * 0.14 + memory_matrix.clip(-0.1, 1.0) * 0.12
        )
        social_channel = market_state.channel_mix.get("social", 0.0) * agent_frame["social_affinity"].astype(float).to_numpy()[:, None] * (
            market_state.social_proof * 0.28 + popularity_vector[None, :] * 0.24 + organic_vector * 0.2 + customer_affinity * 0.14 + np.maximum(impulse, 0.0) * 0.14
        )
        channel_stack = np.stack([search_channel, ads_channel, recommendation_channel, direct_channel, social_channel], axis=2)
        channel_alignment = channel_stack.sum(axis=2)
        exploration = self.rng.normal(0.0, 0.016, size=(len(agents), len(product_ids))) * (1 + np.maximum(impulse, 0.0))
        scores = (
            popularity_vector[None, :] * 0.17
            + collaborative * 0.2
            + content_alignment * 0.2
            + quality_alignment * 0.16
            + channel_alignment * 0.18
            + shipping_alignment * 0.06
            + quality_vector * 0.06
            + organic_vector * 0.05
            + brand_matrix * 0.04
            + exploration
        )
        target_family = semantic_category_family(str(offers.iloc[target_index].get("semantic_category", "general")))
        target_brand_name = str(offers.iloc[target_index].get("brand_name", ""))
        target_base_price = float(offers.iloc[target_index].get("base_price", self.config.price) or self.config.price)
        target_bias = (
            0.018
            + price_alignment[:, target_index] * 0.042
            + budget_fit[:, target_index] * 0.026
            + quality_alignment[:, target_index] * 0.03
            + brand_loyalty_positive[:, target_index] * 0.016
        ) * (0.94 + max(0.0, 1 - float(self.config.competition_intensity)) * 0.08)
        if target_family == "electronics" and target_base_price <= 60:
            target_bias += 0.012
        if target_family in {"sports", "office", "baby"} and not has_recognized_brand(target_brand_name):
            target_bias *= 0.72 if target_family == "office" else 0.76
        scores[:, target_index] = scores[:, target_index] + target_bias
        scores = np.clip(scores, 0.01, 0.99)
        return self._build_batch(
            agents,
            offers,
            scores,
            collaborative,
            content_alignment,
            category_matrix,
            brand_matrix,
            channel_stack,
            review_vector,
            brand_vector,
            shipping_vector,
            quality_vector,
            organic_vector,
            trust,
            review,
            shipping,
            impulse,
            target_index,
            market_state.channel_mix,
        )

    def _build_batch(
        self,
        agents: list[Any],
        offers: pd.DataFrame,
        scores: np.ndarray,
        collaborative: np.ndarray,
        content: np.ndarray,
        category_matrix: np.ndarray,
        brand_matrix: np.ndarray,
        channel_stack: np.ndarray,
        review_vector: np.ndarray,
        brand_vector: np.ndarray,
        shipping_vector: np.ndarray,
        quality_vector: np.ndarray,
        organic_vector: np.ndarray,
        trust: np.ndarray,
        review: np.ndarray,
        shipping: np.ndarray,
        impulse: np.ndarray,
        target_index: int,
        channel_mix: dict[str, float],
    ) -> RecommendationBatch:
        product_ids = offers["product_id"].astype(str).tolist()
        counts = {product_id: 0 for product_id in product_ids}
        contexts: dict[str, RecommendationContext] = {}
        boosts: list[float] = []
        target_recommended_total = 0
        channel_impressions = {channel: 0 for channel in CHANNELS}

        for agent_index, agent in enumerate(agents):
            ranked = self._sample_ranked_indices(scores[agent_index], impulse_bias=float(impulse[agent_index, 0]))
            target_recommended = target_index in ranked
            target_rank = int(np.where(ranked == target_index)[0][0]) + 1 if target_recommended else None
            position_bias = get_position_adjusted_visibility(1.0, target_rank)
            if target_recommended:
                target_recommended_total += 1
            target_score = float(scores[agent_index, target_index])
            target_quality = float(quality_vector[0, target_index])
            target_review = float(review_vector[0, target_index])
            target_brand = float(brand_vector[0, target_index])
            target_shipping = float(shipping_vector[0, target_index])
            target_semantic_category = str(offers.iloc[target_index].get("semantic_category", "general"))
            target_family = semantic_category_family(target_semantic_category)
            target_brand_loyalty = float(brand_matrix[agent_index, target_index])
            target_channel_index = int(np.argmax(channel_stack[agent_index, target_index]))
            primary_channel = CHANNELS[target_channel_index]
            channel_impressions[primary_channel] += 1
            target_channel_strength = float(channel_stack[agent_index, target_index, target_channel_index])
            browse_multiplier = get_browse_abandonment_multiplier(len(ranked))
            top_comp_index = next((int(idx) for idx in ranked if int(idx) != target_index), int(ranked[0]))
            top_comp = offers.iloc[top_comp_index]
            top_comp_score = float(scores[agent_index, top_comp_index])
            top_comp_quality = float(quality_vector[0, top_comp_index])
            top_comp_review = float(review_vector[0, top_comp_index])
            top_comp_brand = float(brand_vector[0, top_comp_index])
            top_comp_channel_strength = float(np.max(channel_stack[agent_index, top_comp_index]))
            category_affinity = float(category_matrix[agent_index, target_index])
            category_affinity_effect = _clip(category_affinity * 0.055, -0.03, 0.05)
            brand_loyalty_effect = _clip(target_brand_loyalty * 0.11, -0.03, 0.06)
            channel_effect = _clip((target_channel_strength - 0.12) * 0.16, -0.015, 0.05)
            trust_effect = _clip((target_brand * float(trust[agent_index, 0]) - 0.28) * 0.09, -0.015, 0.04)
            review_effect = _clip((target_review * float(review[agent_index, 0]) - 0.28) * 0.08, -0.015, 0.04)
            shipping_effect = _clip((target_shipping * float(shipping[agent_index, 0]) - 0.22) * 0.055, -0.012, 0.028)
            organic_effect = _clip((float(organic_vector[0, target_index]) - 0.45) * 0.045 + max(0.0, float(impulse[agent_index, 0])) * 0.01, -0.012, 0.03)
            competition_drag = 1 - float(self.config.competition_intensity) * 0.22
            budget_drag = 0.88 if self.config.budget_constraint_enabled else 1.0
            boost = 0.0
            if target_recommended:
                boost = _clip(
                    0.006
                    + target_score * 0.016
                    + max(0.0, target_review - 0.64) * 0.01
                    + max(0.0, target_brand - 0.62) * 0.009
                    + position_bias * 0.01
                    - (((target_rank or 1) - 1) * 0.012),
                    0.0,
                    0.042,
                )
            boost *= {
                "electronics": 0.92,
                "home": 0.96,
                "beauty": 0.84,
                "essentials": 1.02,
                "fashion": 0.9,
                "sports": 1.04,
                "office": 0.82,
                "baby": 1.0,
            }.get(target_family, 0.94)
            boost *= browse_multiplier * competition_drag * budget_drag
            score_gap = max(0.0, top_comp_score - target_score)
            quality_gap = max(0.0, top_comp_quality - target_quality)
            trust_gap = max(0.0, top_comp_brand - target_brand)
            review_gap = max(0.0, top_comp_review - target_review)
            channel_gap = max(0.0, top_comp_channel_strength - target_channel_strength)
            competitor_pressure = _clip(
                score_gap * 0.16
                + quality_gap * 0.08
                + trust_gap * 0.06
                + review_gap * 0.05
                + channel_gap * 0.07
                + (0.015 if not target_recommended else 0.0)
                + max(0.0, 0.45 - position_bias) * 0.08,
                0.0,
                0.18,
            )
            competitor_pressure = _clip(
                competitor_pressure * (0.92 + float(self.config.competition_intensity) * 0.26),
                0.0,
                0.22,
            )
            competitor_pressure = _clip(
                competitor_pressure
                * {
                    "electronics": 0.94,
                    "home": 0.9,
                    "beauty": 1.02,
                    "essentials": 0.82,
                    "fashion": 0.94,
                    "sports": 0.8,
                    "office": 1.06,
                    "baby": 0.82,
                }.get(target_family, 0.94),
                0.0,
                0.22,
            )
            switch_hint = _clip(
                score_gap * 0.22
                + quality_gap * 0.1
                + trust_gap * 0.08
                + review_gap * 0.05
                + channel_gap * 0.06
                + max(0.0, 0.03 - category_affinity_effect)
                + max(0.0, 0.4 - position_bias) * 0.08,
                0.0,
                0.34,
            )
            switch_hint = _clip(
                switch_hint
                * {
                    "electronics": 0.94,
                    "home": 0.92,
                    "beauty": 1.0,
                    "essentials": 0.84,
                    "fashion": 0.94,
                    "sports": 0.82,
                    "office": 1.02,
                    "baby": 0.84,
                }.get(target_family, 0.94),
                0.0,
                0.34,
            )
            boosts.append(boost)
            recommendations: list[RecommendedProduct] = []
            for product_index in ranked:
                row = offers.iloc[int(product_index)]
                product_id = str(row["product_id"])
                counts[product_id] += 1
                recommendations.append(
                    RecommendedProduct(
                        product_id=product_id,
                        product_name=str(row["product_name"]),
                        category=str(row["category"]),
                        product_type=str(row.get("product_type", "")),
                        source_dataset=str(row["source_dataset"]),
                        variant_tier=str(row["variant_tier"]),
                        brand_name=str(row["brand_name"]),
                        identity_source=str(row.get("identity_source", "")),
                        effective_price=round(float(row["effective_price"]), 2),
                        discount=round(float(row["discount"]), 2),
                        score=round(float(scores[agent_index, int(product_index)]), 4),
                        shipping_days=round(float(row["shipping_days"]), 2),
                        shipping_cost=round(float(row["shipping_cost"]), 2),
                        return_risk=round(float(row["return_risk"]), 4),
                        cancellation_risk=round(float(row["cancellation_risk"]), 4),
                        popularity_score=round(float(row["visibility_score"]), 4),
                        collaborative_score=round(float(collaborative[agent_index, int(product_index)]), 4),
                        content_score=round(float(content[agent_index, int(product_index)]), 4),
                        review_score=round(float(row["review_score"]), 4),
                        brand_trust_score=round(float(row["brand_trust_score"]), 4),
                        seller_reputation=round(float(row["seller_reputation"]), 4),
                        shipping_score=round(float(row["shipping_score"]), 4),
                        quality_score=round(float(row["quality_score"]), 4),
                        organic_discovery_score=round(float(row["organic_discovery_score"]), 4),
                        selection_reason=str(row.get("selection_reason", "")),
                    )
                )
            contexts[agent.agent_id] = RecommendationContext(
                target_product_id=TARGET_PRODUCT_ID,
                target_category=str(offers.iloc[target_index]["category"]),
                target_product_type=str(offers.iloc[target_index].get("product_type", "")),
                target_recommended=target_recommended,
                primary_channel=primary_channel,
                target_rank=target_rank,
                recommendation_boost=round(boost, 4),
                competitor_pressure=round(competitor_pressure, 4),
                category_affinity_effect=round(category_affinity_effect, 4),
                brand_loyalty_effect=round(brand_loyalty_effect, 4),
                channel_effect=round(channel_effect, 4),
                trust_effect=round(trust_effect, 4),
                review_effect=round(review_effect, 4),
                shipping_effect=round(shipping_effect, 4),
                organic_discovery_effect=round(organic_effect, 4),
                switch_probability_hint=round(switch_hint, 4),
                target_brand_name=str(offers.iloc[target_index]["brand_name"]),
                target_shipping_days=round(float(offers.iloc[target_index]["shipping_days"]), 2),
                target_shipping_cost=round(float(offers.iloc[target_index]["shipping_cost"]), 2),
                target_return_risk=round(float(offers.iloc[target_index]["return_risk"]), 4),
                target_cancellation_risk=round(float(offers.iloc[target_index]["cancellation_risk"]), 4),
                target_score=round(target_score, 4),
                target_quality_score=round(target_quality, 4),
                target_review_score=round(target_review, 4),
                target_brand_trust_score=round(target_brand, 4),
                top_competitor_score=round(top_comp_score, 4),
                top_competitor_id=str(top_comp["product_id"]),
                top_competitor_name=str(top_comp["product_name"]),
                top_competitor_category=str(top_comp["category"]),
                top_competitor_product_type=str(top_comp.get("product_type", "")),
                top_competitor_brand_name=str(top_comp["brand_name"]),
                top_competitor_shipping_days=round(float(top_comp["shipping_days"]), 2),
                top_competitor_shipping_cost=round(float(top_comp["shipping_cost"]), 2),
                top_competitor_quality_score=round(top_comp_quality, 4),
                top_competitor_review_score=round(top_comp_review, 4),
                top_competitor_brand_trust_score=round(top_comp_brand, 4),
                top_competitor_selection_reason=str(top_comp.get("selection_reason", "")),
                recommended_products=recommendations,
            )

        self.total_target_recommended += target_recommended_total
        self.total_target_not_recommended += len(agents) - target_recommended_total
        for channel, count in channel_impressions.items():
            self.total_channel_impressions[channel] += int(count)
        visibility = [
            {
                "product_id": str(row["product_id"]),
                "product_name": str(row["product_name"]),
                "category": str(row["category"]),
                "product_type": str(row.get("product_type", "")),
                "variant_tier": str(row["variant_tier"]),
                "source_dataset": str(row["source_dataset"]),
                "brand_name": str(row["brand_name"]),
                "identity_source": str(row.get("identity_source", "")),
                "recommendations": int(counts.get(str(row["product_id"]), 0)),
                "visibility_score": round(float(row["visibility_score"]), 4),
                "effective_price": round(float(row["effective_price"]), 2),
                "shipping_days": round(float(row["shipping_days"]), 2),
                "shipping_cost": round(float(row["shipping_cost"]), 2),
            }
            for _, row in offers.iterrows()
        ]
        dominant_channel = max(channel_impressions, key=lambda channel: channel_impressions[channel]) if channel_impressions else "organic"
        return RecommendationBatch(
            contexts=contexts,
            target_visibility_rate=round(target_recommended_total / max(len(agents), 1), 4),
            average_recommendation_boost=round(float(np.mean(boosts)) if boosts else 0.0, 4),
            recommendation_lift=0.0,
            product_visibility=sorted(visibility, key=lambda row: row["recommendations"], reverse=True),
            recommended_counts=counts,
            dominant_channel=dominant_channel,
            channel_mix={key: round(float(value), 4) for key, value in channel_mix.items()},
            channel_impressions=channel_impressions,
            offers=offers,
        )

    def _sample_ranked_indices(self, score_row: np.ndarray, *, impulse_bias: float) -> np.ndarray:
        candidate_count = min(score_row.size, max(self.top_n + 3, 7))
        candidate_pool = np.argsort(score_row)[::-1][:candidate_count]
        if candidate_pool.size <= self.top_n:
            return candidate_pool.astype(int)

        temperature = _clip(0.2 + max(0.0, impulse_bias) * 0.08, 0.18, 0.3)
        probabilities = _softmax(score_row[candidate_pool], temperature=temperature)
        chosen = self.rng.choice(candidate_pool, size=self.top_n, replace=False, p=probabilities)
        chosen_scores = score_row[chosen]
        return chosen[np.argsort(chosen_scores)[::-1]].astype(int)

    def record_outcomes(self, agents: list[Any], decisions: list[Any], batch: RecommendationBatch) -> dict[str, Any]:
        cluster_updates: dict[tuple[int, str], float] = {}
        competitor_purchases = 0
        target_recommended_buyers = 0
        target_not_recommended_buyers = 0
        for product_id, recommended_count in batch.recommended_counts.items():
            if product_id in self.product_stats.index:
                self.product_stats.loc[product_id, "recommendations"] += int(recommended_count)
                self.product_stats.loc[product_id, "impressions"] += int(recommended_count)
        for agent, decision in zip(agents, decisions):
            context = batch.contexts.get(agent.agent_id)
            if not context:
                continue
            cluster_id = int(self.agent_cluster_map.get(agent.agent_id, 0))
            rec_ids = [product.product_id for product in context.recommended_products]
            if rec_ids:
                self.agent_product_memory.loc[agent.agent_id, rec_ids] += 0.008
            if decision.action == "buy":
                self.product_stats.loc[TARGET_PRODUCT_ID, "purchases"] += 1
                cluster_updates[(cluster_id, TARGET_PRODUCT_ID)] = cluster_updates.get((cluster_id, TARGET_PRODUCT_ID), 0.0) + 0.04
                self.agent_product_memory.loc[agent.agent_id, TARGET_PRODUCT_ID] += 0.08
                agent.reinforce_category_preference(context.target_category, 0.08 if context.target_recommended else 0.05)
                agent.reinforce_brand_loyalty(context.target_brand_name, 0.09 if context.target_recommended else 0.06)
                self.total_channel_purchases[context.primary_channel] += 1
                if context.target_recommended:
                    target_recommended_buyers += 1
                    self.total_target_recommended_buys += 1
                else:
                    target_not_recommended_buyers += 1
                    self.total_target_not_recommended_buys += 1
            elif decision.selected_competitor and decision.selected_product_id and context.top_competitor_category:
                product_id = str(decision.selected_product_id)
                if product_id in self.product_stats.index:
                    self.product_stats.loc[product_id, "purchases"] += 1
                cluster_updates[(cluster_id, product_id)] = cluster_updates.get((cluster_id, product_id), 0.0) + 0.035
                self.agent_product_memory.loc[agent.agent_id, product_id] += 0.07
                self.agent_product_memory.loc[agent.agent_id, TARGET_PRODUCT_ID] -= 0.02
                agent.reinforce_category_preference(context.top_competitor_category, 0.07)
                agent.reinforce_category_preference(context.target_category, -0.035)
                agent.reinforce_brand_loyalty(context.top_competitor_brand_name, 0.08)
                agent.reinforce_brand_loyalty(context.target_brand_name, -0.03)
                competitor_purchases += 1
                self.total_competitor_purchases += 1
            elif context.target_recommended:
                self.agent_product_memory.loc[agent.agent_id, TARGET_PRODUCT_ID] -= 0.005
                cluster_updates[(cluster_id, TARGET_PRODUCT_ID)] = cluster_updates.get((cluster_id, TARGET_PRODUCT_ID), 0.0) - 0.006
                agent.reinforce_category_preference(context.target_category, -0.012)
                if context.primary_channel in {"direct", "recommendation"}:
                    agent.reinforce_brand_loyalty(context.target_brand_name, -0.01)
        for (cluster_id, product_id), delta in cluster_updates.items():
            if cluster_id in self.cluster_product_scores.index and product_id in self.cluster_product_scores.columns:
                self.cluster_product_scores.loc[cluster_id, product_id] = _clip(float(self.cluster_product_scores.loc[cluster_id, product_id]) + delta, 0.02, 1.15)
        target_recommended_total = sum(1 for context in batch.contexts.values() if context.target_recommended)
        target_not_recommended_total = len(batch.contexts) - target_recommended_total
        recommended_rate = target_recommended_buyers / max(target_recommended_total, 1)
        nonrecommended_rate = target_not_recommended_buyers / max(target_not_recommended_total, 1)
        dominant_channel = max(batch.channel_impressions, key=lambda channel: batch.channel_impressions[channel]) if batch.channel_impressions else "organic"
        return {
            "competitor_purchases": competitor_purchases,
            "target_visibility_rate": round(target_recommended_total / max(len(batch.contexts), 1), 4),
            "average_recommendation_boost": batch.average_recommendation_boost,
            "recommendation_lift": round(recommended_rate - nonrecommended_rate, 4),
            "dominant_channel": dominant_channel,
            "channel_mix": batch.channel_mix,
        }

    def summary(self) -> dict[str, Any]:
        recommended_rate = self.total_target_recommended_buys / max(self.total_target_recommended, 1)
        nonrecommended_rate = self.total_target_not_recommended_buys / max(self.total_target_not_recommended, 1)
        visibility = self.product_stats.reset_index(names="product_id").assign(
            visibility_rate=lambda frame: (
                frame["recommendations"].astype(float) / max(self.total_target_recommended + self.total_target_not_recommended, 1)
            ).round(4)
        ).sort_values(["purchases", "recommendations", "quality_score", "organic_discovery_score"], ascending=False)
        channel_performance = [
            {
                "channel": channel,
                "impressions": int(self.total_channel_impressions.get(channel, 0)),
                "purchases": int(self.total_channel_purchases.get(channel, 0)),
                "conversion": round(self.total_channel_purchases.get(channel, 0) / max(self.total_channel_impressions.get(channel, 0), 1), 4),
            }
            for channel in CHANNELS
            if self.total_channel_impressions.get(channel, 0) > 0
        ]
        return {
            "recommendation_engine_enabled": self.enabled,
            "target_visibility_rate": round(self.total_target_recommended / max(self.total_target_recommended + self.total_target_not_recommended, 1), 4),
            "recommendation_lift": round(recommended_rate - nonrecommended_rate, 4),
            "competitor_purchases": int(self.total_competitor_purchases),
            "distinct_products_recommended": int((visibility["recommendations"] > 0).sum()) if not visibility.empty else 0,
            "product_visibility": visibility.head(8).to_dict(orient="records"),
            "channel_performance": channel_performance,
        }

    def _prepare_catalog(self, catalog: pd.DataFrame) -> pd.DataFrame:
        if catalog.empty:
            return catalog

        prepared = catalog.copy()
        if "raw_category" not in prepared.columns:
            prepared["raw_category"] = prepared.get("product_group", prepared.get("category", "general")).fillna("general").astype(str)
        else:
            prepared["raw_category"] = prepared["raw_category"].fillna("general").astype(str)

        if "semantic_category" not in prepared.columns:
            prepared["semantic_category"] = prepared.apply(
                lambda row: infer_semantic_category(
                    product_name=str(row.get("product_name", "")),
                    raw_category=str(row.get("raw_category", row.get("category", "general"))),
                ),
                axis=1,
            )
        else:
            prepared["semantic_category"] = prepared["semantic_category"].fillna("general").astype(str)
        prepared["title_semantic_category"] = prepared["product_name"].astype(str).apply(
            lambda value: infer_semantic_category(product_name=value, raw_category="")
        )
        prepared["title_product_type"] = prepared.apply(
            lambda row: infer_product_type(
                product_name=str(row.get("product_name", "")),
                raw_category="",
                semantic_category=str(row.get("title_semantic_category", "general")),
            ),
            axis=1,
        )
        prepared["revalidated_semantic_category"] = prepared.apply(
            lambda row: infer_semantic_category(
                product_name=str(row.get("product_name", "")),
                raw_category=str(row.get("raw_category", row.get("category", "general"))),
            ),
            axis=1,
        )
        title_override_mask = (
            prepared["title_semantic_category"].astype(str).ne("general")
            & prepared["semantic_category"].astype(str)
            .apply(semantic_category_family)
            .ne(prepared["title_semantic_category"].astype(str).apply(semantic_category_family))
        )
        prepared.loc[title_override_mask, "semantic_category"] = prepared.loc[title_override_mask, "title_semantic_category"]
        override_mask = (
            prepared["revalidated_semantic_category"].astype(str).ne("general")
            & (
                prepared["title_semantic_category"].astype(str).eq("general")
                | ~prepared["product_name"].astype(str).apply(_has_usable_identity)
            )
            & (
                prepared["semantic_category"].astype(str).eq("general")
                | (
                    prepared["semantic_category"].astype(str)
                    .apply(semantic_category_family)
                    .ne(prepared["revalidated_semantic_category"].astype(str).apply(semantic_category_family))
                )
            )
        )
        prepared.loc[override_mask, "semantic_category"] = prepared.loc[override_mask, "revalidated_semantic_category"]
        ambiguous_real_title_sources = {
            "amazon_esci",
            "amazon_m2",
            "amazon_reviews_2023_sports",
            "amazon_reviews_2023_office",
            "amazon_reviews_2023_baby",
        }
        ambiguous_mask = (
            prepared["source_dataset"].astype(str).isin(ambiguous_real_title_sources)
            & prepared["title_semantic_category"].astype(str).eq("general")
        )
        prepared.loc[ambiguous_mask, "semantic_category"] = "general"
        category_expansion_family_targets = {
            "amazon_reviews_2023_sports": "sports_outdoor",
            "amazon_reviews_2023_office": "office_school",
            "amazon_reviews_2023_baby": "baby_kids",
        }
        for source_dataset, semantic_target in category_expansion_family_targets.items():
            source_mask = prepared["source_dataset"].astype(str).eq(source_dataset)
            family_target = semantic_category_family(semantic_target)
            family_mismatch = prepared["semantic_category"].astype(str).apply(semantic_category_family).ne(family_target)
            prepared.loc[source_mask & family_mismatch, "semantic_category"] = semantic_target
        prepared = prepared.drop(columns=["revalidated_semantic_category"], errors="ignore")

        prepared["category_family"] = prepared["semantic_category"].apply(
            lambda value: semantic_category_family(str(value))
        )
        prepared["category_label"] = prepared["semantic_category"].apply(
            lambda value: semantic_category_label(str(value))
        )
        prepared["category"] = prepared["category_label"].astype(str)
        prepared["recomputed_product_type"] = prepared.apply(
            lambda row: infer_product_type(
                product_name=str(row.get("product_name", "")),
                raw_category=(
                    str(row.get("product_name", ""))
                    if _has_usable_identity(str(row.get("product_name", "")))
                    else str(row.get("raw_category", row.get("category", "general")))
                ),
                semantic_category=str(row.get("semantic_category", "general")),
            ),
            axis=1,
        )
        if "product_type" not in prepared.columns:
            prepared["product_type"] = prepared["recomputed_product_type"].astype(str)
        else:
            prepared["product_type"] = prepared["product_type"].fillna("").astype(str)
            stale_product_type_mask = (
                prepared["product_type"].eq("")
                | (
                    prepared["recomputed_product_type"].astype(str).ne("general_product")
                    & prepared["product_type"].astype(str).eq("general_product")
                )
                | (
                    prepared["category_family"].astype(str).isin(STRICT_FALLBACK_FAMILIES)
                    & prepared["recomputed_product_type"].astype(str).ne("general_product")
                    & prepared["title_product_type"].astype(str).eq(prepared["recomputed_product_type"].astype(str))
                    & prepared["product_type"].astype(str).ne(prepared["recomputed_product_type"].astype(str))
                )
            )
            prepared.loc[stale_product_type_mask, "product_type"] = prepared.loc[
                stale_product_type_mask, "recomputed_product_type"
            ].astype(str)
        prepared = prepared.drop(columns=["recomputed_product_type"], errors="ignore")
        if "catalog_identity_locked" not in prepared.columns:
            prepared["catalog_identity_locked"] = False
        prepared["catalog_identity_locked"] = prepared["catalog_identity_locked"].fillna(False).astype(bool)
        if "synthetic_variant" not in prepared.columns:
            prepared["synthetic_variant"] = False
        prepared["synthetic_variant"] = prepared["synthetic_variant"].fillna(False).astype(bool)
        prepared["identity_source"] = prepared.apply(
            lambda row: _identity_source(row, str(row.get("product_name", "") or "").strip()),
            axis=1,
        )
        return prepared

    def _runtime_category_expansion_catalog(self) -> pd.DataFrame:
        settings = get_settings()
        try:
            catalog = load_category_expansion_catalog(settings.data_dir)
        except Exception:
            return pd.DataFrame()
        if catalog.empty:
            return catalog
        return self._prepare_catalog(catalog)

    def _build_product_pool(self) -> pd.DataFrame:
        if not self.enabled:
            return self._enriched_rows(
                pd.DataFrame(
                    [
                        {
                            "product_id": TARGET_PRODUCT_ID,
                            "product_name": self.config.product_name,
                            "raw_category": "general",
                            "semantic_category": "general",
                            "category_family": "general",
                            "category_label": semantic_category_label("general"),
                            "category": semantic_category_label("general"),
                            "product_type": "general_product",
                            "variant_tier": "core",
                            "source_dataset": "simulation",
                            "base_price": float(self.config.price),
                            "base_discount": float(self.config.discount),
                            "price_anchor": float(self.config.price),
                            "base_popularity": 0.45,
                            "budget_affinity": 0.34,
                            "premium_affinity": 0.33,
                            "impulsive_affinity": 0.33,
                            "review_score": 0.58,
                            "brand_trust_score": 0.56,
                            "seller_reputation": 0.57,
                            "shipping_score": 0.52,
                            "quality_score": 0.56,
                            "organic_discovery_score": 0.54,
                        }
                    ]
                )
            )
        catalog = self._prepare_catalog(self.knowledge.catalog.copy())
        category_expansion_catalog = self._runtime_category_expansion_catalog()
        if not category_expansion_catalog.empty:
            catalog = (
                pd.concat([catalog, category_expansion_catalog], ignore_index=True, sort=False)
                .drop_duplicates(subset=["product_id"], keep="first")
                .reset_index(drop=True)
            )
        if catalog.empty:
            self.enabled = False
            return self._build_product_pool()
        target_template = self._infer_target_template(catalog)
        target_semantic_category = str(target_template.get("semantic_category", "general"))
        target_product_type = str(
            target_template.get(
                "product_type",
                infer_product_type(
                    product_name=f"{self.config.product_name} {self.config.project_description or ''}",
                    raw_category=self.config.project_description,
                    semantic_category=target_semantic_category,
                ),
            )
        )
        target_family = semantic_category_family(target_semantic_category)
        target_known_brand = infer_brand_from_product_name(self.config.product_name)
        target_price_anchor = float(target_template.get("price_anchor", target_template.get("base_price", self.config.price)) or self.config.price)
        if float(self.config.price) <= min(target_price_anchor * 0.82, 60.0):
            target_variant_tier = "value"
        elif float(self.config.price) >= max(target_price_anchor * 1.22, 120.0):
            target_variant_tier = "premium"
        else:
            target_variant_tier = "core"
        launch_brand_seed = next(
            (
                token.title()
                for token in str(self.config.product_name).replace("-", " ").split()
                if token.isalpha() and len(token) >= 4
            ),
            semantic_category_label(target_semantic_category).split(">")[0].strip(),
        )
        target_display_brand, _ = build_market_identity(
            semantic_category=target_semantic_category,
            variant_tier=target_variant_tier,
            seed=self.config.product_name,
        )
        if not target_known_brand:
            target_display_brand = (
                f"{launch_brand_seed} Labs"
                if target_family == "electronics"
                else f"{launch_brand_seed} Collective"
            )
        recognized_brand_boost = 0.0
        if target_known_brand:
            recognized_brand_boost = 0.08 if target_family == "electronics" else 0.06 if target_family in {"beauty", "baby"} else 0.05
        launch_boost = 0.03
        if target_family == "beauty":
            launch_boost = 0.05
        elif target_family in {"essentials", "fashion"}:
            launch_boost = 0.045
        elif target_family == "electronics":
            launch_boost = 0.05
        elif target_family == "sports":
            launch_boost = 0.028
        elif target_family == "office":
            launch_boost = 0.022
        elif target_family == "baby":
            launch_boost = 0.024
        emerging_brand_penalty = 0.0
        if not target_known_brand and target_family in {"sports", "office", "baby"}:
            emerging_brand_penalty = 0.09 if target_family == "office" else 0.075 if target_family == "baby" else 0.07
        target_row = target_template.to_dict()
        target_row.update(
            {
                "product_id": TARGET_PRODUCT_ID,
                "product_name": self.config.product_name,
                "source_dataset": "simulation",
                "raw_category": str(target_template.get("raw_category", target_template.get("category", "general"))),
                "semantic_category": target_semantic_category,
                "category_family": semantic_category_family(target_semantic_category),
                "category_label": semantic_category_label(target_semantic_category),
                "category": semantic_category_label(target_semantic_category),
                "product_type": target_product_type,
                "variant_tier": target_variant_tier,
                "base_price": float(self.config.price),
                "base_discount": float(self.config.discount),
                "price_anchor": target_price_anchor,
                "base_popularity": _clip(
                    float(target_template["popularity_score"])
                    + (0.0 if emerging_brand_penalty else 0.02)
                    + launch_boost * 0.6
                    + recognized_brand_boost * 0.35
                    - emerging_brand_penalty * 0.52,
                    0.08,
                    0.9,
                ),
                "organic_discovery_score": _clip(
                    float(target_template["organic_discovery_score"])
                    + launch_boost * 0.34
                    + recognized_brand_boost * 0.25
                    - emerging_brand_penalty * 0.44,
                    0.12,
                    0.96,
                ),
                "brand_trust_score": _clip(
                    float(target_template.get("brand_trust_score", 0.6))
                    + launch_boost * 0.25
                    + recognized_brand_boost
                    - emerging_brand_penalty * 0.5,
                    0.18,
                    0.98,
                ),
                "quality_score": _clip(
                    float(target_template.get("quality_score", 0.58))
                    + launch_boost * 0.28
                    + recognized_brand_boost * 0.72
                    - emerging_brand_penalty * 0.32,
                    0.18,
                    0.98,
                ),
                "review_score": _clip(
                    float(target_template.get("review_score", 0.58))
                    + launch_boost * 0.12
                    + recognized_brand_boost * 0.4
                    - emerging_brand_penalty * 0.18,
                    0.12,
                    0.98,
                ),
                "brand_name": target_known_brand or target_display_brand,
                "identity_source": "simulation",
            }
        )
        catalog = catalog.loc[catalog["product_id"] != str(target_template["product_id"])].copy()
        target_tags = expand_product_intent_tags(
            product_name=f"{self.config.product_name} {self.config.project_description or ''}",
            raw_category=self.config.project_description,
            semantic_category=target_semantic_category,
        )
        catalog["semantic_similarity"] = catalog["semantic_category"].astype(str).apply(
            lambda value: semantic_similarity(target_semantic_category, str(value))
        )
        catalog["product_type_similarity"] = catalog["product_type"].astype(str).apply(
            lambda value: product_type_similarity(target_product_type, str(value))
        )
        catalog["exact_product_type_match"] = catalog["product_type"].astype(str).eq(target_product_type).astype(float)
        catalog["strict_product_type_match"] = (
            catalog["title_product_type"].astype(str).eq(target_product_type)
            | (
                catalog["exact_product_type_match"].astype(float).gt(0.0)
                & catalog["title_product_type"].astype(str).eq("general_product")
                & ~catalog["identity_source"].astype(str).eq("real_catalog")
            )
        ).astype(float)
        catalog["family_match"] = (catalog["category_family"].astype(str) == target_family).astype(float)
        catalog["title_family_match"] = (
            catalog["title_semantic_category"].astype(str).apply(semantic_category_family).eq(target_family).astype(float)
        )
        catalog["intent_overlap"] = catalog.apply(lambda row: _intent_overlap_score(target_tags, row), axis=1)
        price_distance = (catalog["base_price"].astype(float) - float(self.config.price)).abs()
        distance_score = 1 - _normalize_array(price_distance.to_numpy())
        catalog["price_band_match"] = (
            catalog["base_price"].astype(float).between(float(self.config.price) * 0.58, float(self.config.price) * 1.72)
        ).astype(float)
        catalog["identity_priority"] = catalog["identity_source"].map(
            {"real_catalog": 1.0, "normalized_catalog": 0.62, "synthetic": 0.18}
        ).fillna(0.18)
        strict_family_fallback = target_family in STRICT_FALLBACK_FAMILIES
        targeted_source_match = catalog["source_dataset"].astype(str).isin(
            TARGETED_FALLBACK_SOURCES.get(target_family, set())
        )
        catalog["targeted_source_match"] = targeted_source_match.astype(float)
        synthetic_penalty = catalog["synthetic_variant"].astype(bool).astype(float) * 0.08
        wrong_type_penalty = (
            ((catalog["family_match"].astype(float) > 0.0) & (catalog["strict_product_type_match"].astype(float) == 0.0)).astype(float)
            * 0.16
        )
        catalog["selection_score"] = (
            catalog["strict_product_type_match"].astype(float) * 0.34
            + catalog["product_type_similarity"].astype(float) * 0.12
            + catalog["semantic_similarity"].astype(float) * 0.18
            + catalog["intent_overlap"].astype(float) * 0.14
            + distance_score * 0.1
            + catalog["price_band_match"].astype(float) * 0.06
            + catalog["quality_score"].astype(float) * 0.05
            + catalog["organic_discovery_score"].astype(float) * 0.05
            + catalog["brand_trust_score"].astype(float) * 0.04
            + catalog["identity_priority"].astype(float) * 0.08
            + catalog["family_match"].astype(float) * 0.02
            + catalog["targeted_source_match"].astype(float) * (0.05 if strict_family_fallback else 0.0)
            - wrong_type_penalty
            - synthetic_penalty
        )
        fallback_precision_mask = pd.Series(True, index=catalog.index)
        if strict_family_fallback:
            fallback_precision_mask = (
                catalog["category_family"].astype(str).eq(target_family)
                & (
                    catalog["semantic_category"].astype(str).eq(target_semantic_category)
                    | catalog["title_semantic_category"].astype(str).eq(target_semantic_category)
                    | (
                        targeted_source_match
                        & (
                            catalog["title_family_match"].astype(float).gt(0.0)
                            | catalog["intent_overlap"].astype(float).ge(0.12)
                            | catalog["product_type_similarity"].astype(float).ge(0.28)
                        )
                    )
                    | (
                        catalog["product_type_similarity"].astype(float).ge(0.42)
                        & catalog["intent_overlap"].astype(float).ge(0.12)
                    )
                )
            )
        exact_type_group = catalog.loc[catalog["strict_product_type_match"].astype(float) > 0.0].sort_values(
            ["selection_score", "identity_priority", "quality_score"],
            ascending=False,
        )
        if strict_family_fallback:
            same_semantic_mask = (
                (catalog["semantic_similarity"].astype(float) >= 0.95)
                & (catalog["strict_product_type_match"].astype(float) == 0.0)
                & fallback_precision_mask
            )
            family_group_mask = (
                (catalog["family_match"].astype(float) > 0.0)
                & (catalog["semantic_similarity"].astype(float) < 0.95)
                & fallback_precision_mask
                & (
                    catalog["title_family_match"].astype(float).gt(0.0)
                    | catalog["targeted_source_match"].astype(float).gt(0.0)
                    | catalog["product_type_similarity"].astype(float).ge(0.42)
                    | catalog["intent_overlap"].astype(float).ge(0.14)
                )
            )
        else:
            same_semantic_mask = (
                (catalog["semantic_similarity"].astype(float) >= 0.95)
                & (catalog["strict_product_type_match"].astype(float) == 0.0)
                & (
                    catalog["title_semantic_category"].astype(str).eq(target_semantic_category)
                    | ~catalog["identity_source"].astype(str).eq("real_catalog")
                )
            )
            family_group_mask = (
                (catalog["family_match"].astype(float) > 0.0)
                & (catalog["semantic_similarity"].astype(float) < 0.95)
                & (
                    catalog["title_semantic_category"].astype(str).apply(semantic_category_family).eq(target_family)
                    | ~catalog["identity_source"].astype(str).eq("real_catalog")
                )
            )
        same_semantic_group = catalog.loc[same_semantic_mask].sort_values(
            ["selection_score", "identity_priority"], ascending=False
        )
        family_group = catalog.loc[family_group_mask].sort_values(
            ["selection_score", "identity_priority"], ascending=False
        )
        if strict_family_fallback and targeted_source_match.any():
            targeted_exact_type_group = exact_type_group.loc[targeted_source_match.loc[exact_type_group.index]].sort_values(
                ["selection_score", "identity_priority", "quality_score"],
                ascending=False,
            )
            targeted_same_semantic_group = same_semantic_group.loc[
                targeted_source_match.loc[same_semantic_group.index]
            ].sort_values(["selection_score", "identity_priority"], ascending=False)
            targeted_family_group = family_group.loc[targeted_source_match.loc[family_group.index]].sort_values(
                ["selection_score", "identity_priority"], ascending=False
            )
            if targeted_same_semantic_group.shape[0] >= 2:
                same_semantic_group = targeted_same_semantic_group
            if targeted_family_group.shape[0] >= 2:
                family_group = targeted_family_group
            if targeted_exact_type_group.shape[0] >= 2 or (
                targeted_exact_type_group.shape[0] >= 1 and targeted_same_semantic_group.shape[0] >= 3
            ):
                exact_type_group = targeted_exact_type_group

        competitor_parts: list[pd.DataFrame] = []
        if exact_type_group.shape[0] >= 5:
            competitor_parts.append(exact_type_group.head(6))
        elif exact_type_group.shape[0] >= 3:
            competitor_parts.append(exact_type_group.head(5))
            competitor_parts.append(same_semantic_group.head(2))
        elif exact_type_group.shape[0] >= 1:
            competitor_parts.append(exact_type_group.head(4))
            competitor_parts.append(same_semantic_group.head(3))
            competitor_parts.append(family_group.head(1))
        else:
            competitor_parts.append(same_semantic_group.head(5))
            competitor_parts.append(family_group.head(2))

        competitors = (
            pd.concat(competitor_parts, ignore_index=True)
            .sort_values(["selection_score", "identity_priority"], ascending=False)
            .drop_duplicates(subset=["product_id"])
            .drop_duplicates(subset=["product_name", "brand_name", "source_dataset"])
        )
        if competitors.empty:
            if strict_family_fallback:
                fallback_catalog = catalog.loc[fallback_precision_mask].copy()
                if fallback_catalog.empty:
                    fallback_catalog = catalog.loc[catalog["category_family"].astype(str).eq(target_family)].copy()
                if not fallback_catalog.empty:
                    competitors = (
                        fallback_catalog.sort_values(["selection_score", "identity_priority"], ascending=False)
                        .drop_duplicates(subset=["product_name", "brand_name", "source_dataset"])
                        .head(6)
                    )
            if competitors.empty:
                competitors = (
                    catalog.sort_values(["selection_score", "identity_priority"], ascending=False)
                    .drop_duplicates(subset=["product_name", "brand_name", "source_dataset"])
                    .head(6)
                )
        competitors["selection_reason"] = competitors.apply(
            lambda row: _selection_reason(
                target_semantic_category=target_semantic_category,
                target_product_type=target_product_type,
                target_price=float(self.config.price),
                row=row,
            ),
            axis=1,
        )
        competitors = competitors[
            [
                "product_id",
                "product_name",
                "category",
                "category_label",
                "raw_category",
                "semantic_category",
                "category_family",
                "product_type",
                "variant_tier",
                "source_dataset",
                "identity_source",
                "base_price",
                "base_discount",
                "price_anchor",
                "popularity_score",
                "budget_affinity",
                "premium_affinity",
                "impulsive_affinity",
                "review_score",
                "brand_trust_score",
                "seller_reputation",
                "shipping_score",
                "quality_score",
                "organic_discovery_score",
                "selection_reason",
            ]
        ].rename(columns={"popularity_score": "base_popularity"})
        return self._enriched_rows(pd.concat([pd.DataFrame([target_row]), competitors], ignore_index=True))

    def _enriched_rows(self, frame: pd.DataFrame) -> pd.DataFrame:
        if frame.empty:
            return frame
        enriched = frame.copy()
        brand_names: list[str] = []
        display_names: list[str] = []
        identity_sources: list[str] = []
        shipping_days: list[float] = []
        shipping_costs: list[float] = []
        return_risks: list[float] = []
        cancellation_risks: list[float] = []
        for _, row in enriched.iterrows():
            category = str(row["category"])
            semantic_category = str(row.get("semantic_category", infer_semantic_category(raw_category=category)))
            source_dataset = str(row["source_dataset"])
            variant_tier = str(row["variant_tier"])
            base_price = float(row["base_price"])
            explicit_brand = str(row.get("brand_name", "") or "").strip()
            if explicit_brand.lower() in {"nan", "none", "null"}:
                explicit_brand = ""
            explicit_product_name = str(row.get("product_name", "") or "").strip()
            row_identity_source = _identity_source(row, explicit_product_name)
            preserve_catalog_identity = row_identity_source != "synthetic"
            if str(row["product_id"]) == TARGET_PRODUCT_ID:
                brand_name = explicit_brand or infer_brand_from_product_name(self.config.product_name)
                if not brand_name:
                    brand_name, _ = build_market_identity(
                        semantic_category=semantic_category,
                        variant_tier=variant_tier,
                        seed=self.config.product_name,
                    )
                display_name = str(row.get("product_name", self.config.product_name))
                row_identity_source = "simulation"
            else:
                if preserve_catalog_identity and explicit_product_name:
                    brand_name = explicit_brand or infer_brand_from_product_name(explicit_product_name)
                    display_name = explicit_product_name
                    if not brand_name:
                        generated_brand, _ = build_market_identity(
                            semantic_category=semantic_category,
                            variant_tier=variant_tier,
                            seed=f"{row.get('product_id', '')}:{row.get('raw_category', category)}:{source_dataset}",
                            exclude_brands=[infer_brand_from_product_name(self.config.product_name)],
                        )
                        brand_name = generated_brand
                else:
                    brand_name, display_name = build_market_identity(
                        semantic_category=semantic_category,
                        variant_tier=variant_tier,
                        seed=f"{row.get('product_id', '')}:{row.get('raw_category', category)}:{source_dataset}",
                        exclude_brands=[infer_brand_from_product_name(self.config.product_name)],
                    )
                    row_identity_source = "synthetic"
            days, cost = _logistics_profile(category, base_price, variant_tier, source_dataset)
            return_risk, cancellation_risk = _risk_profile(
                quality_score=float(row["quality_score"]),
                review_score=float(row["review_score"]),
                brand_trust_score=float(row["brand_trust_score"]),
                shipping_days=days,
                shipping_cost=cost,
                base_price=base_price,
            )
            brand_names.append(brand_name)
            display_names.append(display_name)
            identity_sources.append(row_identity_source)
            shipping_days.append(days)
            shipping_costs.append(cost)
            return_risks.append(return_risk)
            cancellation_risks.append(cancellation_risk)
        enriched["product_name"] = display_names
        enriched["brand_name"] = brand_names
        enriched["identity_source"] = identity_sources
        enriched["shipping_days"] = shipping_days
        enriched["shipping_cost"] = shipping_costs
        enriched["return_risk"] = return_risks
        enriched["cancellation_risk"] = cancellation_risks
        return enriched

    def _infer_target_template(self, catalog: pd.DataFrame) -> pd.Series:
        target_text = f"{self.config.product_name} {self.config.project_description or ''}"
        tokens = _tokenize(target_text)
        scored = catalog.copy()
        inferred_semantic_category = infer_semantic_category(
            product_name=target_text,
            raw_category=self.config.project_description,
        )
        inferred_product_type = infer_product_type(
            product_name=target_text,
            raw_category=self.config.project_description,
            semantic_category=inferred_semantic_category,
        )
        exact_semantic_matches = scored["semantic_category"].astype(str) == inferred_semantic_category
        if int(exact_semantic_matches.sum()) >= 2:
            scored = scored.loc[exact_semantic_matches].copy()
        exact_type_matches = scored["product_type"].astype(str) == inferred_product_type
        if int(exact_type_matches.sum()) >= 2:
            scored = scored.loc[exact_type_matches].copy()
        scored["token_overlap"] = scored.apply(
            lambda row: len(
                tokens.intersection(
                    _tokenize(f"{row.get('product_name', '')} {row.get('raw_category', '')} {row.get('brand_name', '')}")
                )
            ),
            axis=1,
        )
        scored["semantic_match"] = scored["semantic_category"].astype(str).apply(
            lambda value: semantic_similarity(inferred_semantic_category, str(value))
        )
        scored["product_type_match"] = scored["product_type"].astype(str).apply(
            lambda value: product_type_similarity(inferred_product_type, str(value))
        )
        target_tags = expand_product_intent_tags(
            product_name=target_text,
            raw_category=self.config.project_description,
            semantic_category=inferred_semantic_category,
        )
        scored["intent_overlap"] = scored.apply(lambda row: _intent_overlap_score(target_tags, row), axis=1)
        scored["price_distance"] = (scored["base_price"].astype(float) - float(self.config.price)).abs()
        scored["identity_priority"] = scored["identity_source"].map(
            {"real_catalog": 1.0, "normalized_catalog": 0.62, "synthetic": 0.18}
        ).fillna(0.18)
        scored["match_score"] = (
            scored["product_type_match"].astype(float) * 0.34
            + scored["semantic_match"].astype(float) * 0.24
            + scored["intent_overlap"].astype(float) * 0.14
            + scored["token_overlap"].astype(float) * 0.08
            + (1 - _normalize_array(scored["price_distance"].to_numpy())) * 0.1
            + scored["identity_priority"].astype(float) * 0.06
            + scored["organic_discovery_score"].astype(float) * 0.02
            + scored["quality_score"].astype(float) * 0.02
            - scored["synthetic_variant"].astype(bool).astype(float) * 0.08
        )
        return scored.sort_values("match_score", ascending=False).iloc[0]

    def _build_daily_offers(self, market_state: MarketState) -> pd.DataFrame:
        offers = self.product_pool.copy()
        momentum_boost = _clip(market_state.momentum * 0.06, 0.0, 0.06)
        seasonal_boost = max(0.0, market_state.seasonal_multiplier - 1.0) * 0.08
        purchase_signal = self.product_stats.reindex(offers["product_id"].astype(str))["purchases"].fillna(0).astype(float).to_numpy()
        recommendation_signal = self.product_stats.reindex(offers["product_id"].astype(str))["recommendations"].fillna(0).astype(float).to_numpy()
        purchase_norm = _normalize_array(purchase_signal) if np.any(purchase_signal) else np.zeros_like(purchase_signal)
        recommendation_norm = _normalize_array(recommendation_signal) if np.any(recommendation_signal) else np.zeros_like(recommendation_signal)
        competition_drag = 1 - float(self.config.competition_intensity) * 0.18
        budget_drag = 0.9 if self.config.budget_constraint_enabled else 1.0
        paid_bias = 1 + max(0.0, float(self.config.traffic_channel_mix) - 0.5) * 0.12
        offers["visibility_score"] = np.clip(
            (
                offers["base_popularity"].astype(float).to_numpy() * 0.18
                + offers["organic_discovery_score"].astype(float).to_numpy() * 0.17
                + offers["quality_score"].astype(float).to_numpy() * 0.15
                + purchase_norm * 0.14
                + recommendation_norm * 0.06
                + momentum_boost
                + seasonal_boost
                + market_state.social_proof * 0.08
            )
            * competition_drag
            * budget_drag
            * paid_bias,
            0.02,
            0.82,
        )
        noise = self.rng.normal(0.0, 0.02, size=offers.shape[0])
        offers["price"] = (offers["base_price"].astype(float) * (1 + noise - (market_state.social_proof * 0.01) - seasonal_boost * 0.08)).clip(lower=5.0)
        offers["discount"] = (offers["base_discount"].astype(float) + market_state.social_proof * 3.4 + max(0.0, market_state.payday_effect) * 10 + max(0.0, market_state.festival_effect) * 12 + self.rng.normal(0.0, 1.5, size=offers.shape[0])).clip(lower=0.0, upper=35.0)
        offers.loc[offers["product_id"] == TARGET_PRODUCT_ID, "price"] = float(market_state.price)
        offers.loc[offers["product_id"] == TARGET_PRODUCT_ID, "discount"] = float(market_state.discount)
        offers["effective_price"] = offers["price"].astype(float) * (1 - offers["discount"].astype(float) / 100)
        return offers

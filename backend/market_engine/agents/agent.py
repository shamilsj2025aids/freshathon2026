from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd

from market_engine.customer_types import normalize_customer_family, normalize_customer_type
from market_engine.data.category_priors import CategoryPriorRegistry
from market_engine.models.behavior_layer import _price_band, compute_contextual_cap, has_recognized_brand
from market_engine.models.base_features import build_base_feature_row, normalize_product_category
from market_engine.simulation.schemas import (
    AgentDecision,
    AgentSnapshot,
    CustomerType,
    DecisionExplanation,
    MarketState,
    RecommendationContext,
)

MAX_MEMORY_SHIFT_PER_SIGNAL = 0.05
MEMORY_HALF_LIFE_DAYS = 7
MIN_CORROBORATION_FOR_LARGE_SHIFT = 2
TTR_DISTRIBUTIONS = {
    "consumable": {"dist": "normal", "mean": 21, "std": 5},
    "replenishable": {"dist": "normal", "mean": 60, "std": 15},
    "durable": {"dist": "weibull", "shape": 2.0, "scale": 730.0},
    "fashion": {"dist": "normal", "mean": 120, "std": 30},
}
CATEGORY_PRIOR_REGISTRY = CategoryPriorRegistry()

CUSTOMER_TYPE_WEIGHTS: dict[CustomerType, dict[str, float]] = {
    "deal_hunter": {
        "budget_mean": 230,
        "budget_std": 75,
        "satisfaction": 0.55,
        "impulse_bias": -0.05,
        "trend_sensitivity": 0.2,
        "price_sensitivity": 0.99,
        "patience": 0.9,
        "risk_aversion": 0.63,
        "deal_hunger": 0.78,
        "trust_preference": 0.68,
        "review_sensitivity": 0.72,
        "shipping_preference": 0.42,
        "attention_span": 0.58,
        "reference_low": 0.46,
        "reference_high": 0.74,
        "channel_search": 0.82,
        "channel_ads": 0.68,
        "channel_recommendation": 0.52,
        "channel_direct": 0.28,
        "channel_social": 0.36,
    },
    "careful_planner": {
        "budget_mean": 320,
        "budget_std": 95,
        "satisfaction": 0.58,
        "impulse_bias": -0.12,
        "trend_sensitivity": 0.14,
        "price_sensitivity": 0.76,
        "patience": 0.93,
        "risk_aversion": 0.71,
        "deal_hunger": 0.44,
        "trust_preference": 0.76,
        "review_sensitivity": 0.78,
        "shipping_preference": 0.5,
        "attention_span": 0.62,
        "reference_low": 0.52,
        "reference_high": 0.78,
        "channel_search": 0.8,
        "channel_ads": 0.38,
        "channel_recommendation": 0.44,
        "channel_direct": 0.4,
        "channel_social": 0.24,
    },
    "essentials_guardian": {
        "budget_mean": 200,
        "budget_std": 60,
        "satisfaction": 0.52,
        "impulse_bias": -0.14,
        "trend_sensitivity": 0.1,
        "price_sensitivity": 0.98,
        "patience": 0.86,
        "risk_aversion": 0.69,
        "deal_hunger": 0.38,
        "trust_preference": 0.74,
        "review_sensitivity": 0.72,
        "shipping_preference": 0.47,
        "attention_span": 0.55,
        "reference_low": 0.48,
        "reference_high": 0.7,
        "channel_search": 0.76,
        "channel_ads": 0.34,
        "channel_recommendation": 0.42,
        "channel_direct": 0.36,
        "channel_social": 0.2,
    },
    "quality_seeker": {
        "budget_mean": 1550,
        "budget_std": 430,
        "satisfaction": 0.64,
        "impulse_bias": 0.0,
        "trend_sensitivity": 0.22,
        "price_sensitivity": 0.41,
        "patience": 0.84,
        "risk_aversion": 0.44,
        "deal_hunger": 0.32,
        "trust_preference": 0.73,
        "review_sensitivity": 0.69,
        "shipping_preference": 0.71,
        "attention_span": 0.46,
        "reference_low": 0.68,
        "reference_high": 0.9,
        "channel_search": 0.55,
        "channel_ads": 0.26,
        "channel_recommendation": 0.58,
        "channel_direct": 0.78,
        "channel_social": 0.34,
    },
    "brand_loyalist": {
        "budget_mean": 1350,
        "budget_std": 380,
        "satisfaction": 0.66,
        "impulse_bias": -0.02,
        "trend_sensitivity": 0.18,
        "price_sensitivity": 0.36,
        "patience": 0.87,
        "risk_aversion": 0.48,
        "deal_hunger": 0.24,
        "trust_preference": 0.82,
        "review_sensitivity": 0.66,
        "shipping_preference": 0.68,
        "attention_span": 0.42,
        "reference_low": 0.7,
        "reference_high": 0.9,
        "channel_search": 0.48,
        "channel_ads": 0.22,
        "channel_recommendation": 0.56,
        "channel_direct": 0.84,
        "channel_social": 0.28,
    },
    "convenience_buyer": {
        "budget_mean": 1650,
        "budget_std": 480,
        "satisfaction": 0.62,
        "impulse_bias": 0.06,
        "trend_sensitivity": 0.26,
        "price_sensitivity": 0.3,
        "patience": 0.74,
        "risk_aversion": 0.36,
        "deal_hunger": 0.21,
        "trust_preference": 0.7,
        "review_sensitivity": 0.56,
        "shipping_preference": 0.82,
        "attention_span": 0.38,
        "reference_low": 0.62,
        "reference_high": 0.88,
        "channel_search": 0.46,
        "channel_ads": 0.28,
        "channel_recommendation": 0.64,
        "channel_direct": 0.72,
        "channel_social": 0.4,
    },
    "trend_chaser": {
        "budget_mean": 540,
        "budget_std": 170,
        "satisfaction": 0.51,
        "impulse_bias": 0.18,
        "trend_sensitivity": 0.66,
        "price_sensitivity": 0.54,
        "patience": 0.72,
        "risk_aversion": 0.4,
        "deal_hunger": 0.54,
        "trust_preference": 0.5,
        "review_sensitivity": 0.49,
        "shipping_preference": 0.36,
        "attention_span": 0.72,
        "reference_low": 0.5,
        "reference_high": 0.82,
        "channel_search": 0.38,
        "channel_ads": 0.74,
        "channel_recommendation": 0.72,
        "channel_direct": 0.22,
        "channel_social": 0.82,
    },
    "aspirational_buyer": {
        "budget_mean": 760,
        "budget_std": 210,
        "satisfaction": 0.56,
        "impulse_bias": 0.11,
        "trend_sensitivity": 0.52,
        "price_sensitivity": 0.63,
        "patience": 0.79,
        "risk_aversion": 0.5,
        "deal_hunger": 0.61,
        "trust_preference": 0.62,
        "review_sensitivity": 0.58,
        "shipping_preference": 0.44,
        "attention_span": 0.68,
        "reference_low": 0.56,
        "reference_high": 0.86,
        "channel_search": 0.46,
        "channel_ads": 0.62,
        "channel_recommendation": 0.68,
        "channel_direct": 0.3,
        "channel_social": 0.76,
    },
}


def _clamp(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _apply_memory_effect(memory_signal: float, days_ago: int, corroboration_count: int = 1) -> float:
    if corroboration_count < MIN_CORROBORATION_FOR_LARGE_SHIFT:
        memory_signal = float(
            np.clip(
                memory_signal,
                -MAX_MEMORY_SHIFT_PER_SIGNAL / 2,
                MAX_MEMORY_SHIFT_PER_SIGNAL / 2,
            )
        )
    memory_signal = float(
        np.clip(
            memory_signal,
            -MAX_MEMORY_SHIFT_PER_SIGNAL,
            MAX_MEMORY_SHIFT_PER_SIGNAL,
        )
    )
    decay = 0.5 ** (days_ago / MEMORY_HALF_LIFE_DAYS)
    return float(memory_signal * decay)


def sample_time_to_repurchase(repurchase_class: str, rng: np.random.Generator) -> int:
    params = TTR_DISTRIBUTIONS.get(repurchase_class, TTR_DISTRIBUTIONS["durable"])
    if params["dist"] == "normal":
        return max(1, int(rng.normal(params["mean"], params["std"])))
    return max(30, int(rng.weibull(params["shape"]) * params["scale"]))


@dataclass(slots=True)
class CustomerAgent:
    agent_id: str
    customer_type: CustomerType
    budget: float
    satisfaction: float
    memory: list[dict[str, Any]] = field(default_factory=list)
    patience: float = 0.8
    impulse_bias: float = 0.0
    trend_sensitivity: float = 0.0
    price_sensitivity: float = 0.0
    risk_aversion: float = 0.0
    reference_price: float = 0.0
    deal_hunger: float = 0.0
    trust_preference: float = 0.0
    review_sensitivity: float = 0.0
    shipping_preference: float = 0.0
    category_preferences: dict[str, float] = field(default_factory=dict)
    brand_loyalty: dict[str, float] = field(default_factory=dict)
    channel_preferences: dict[str, float] = field(default_factory=dict)
    purchase_cooldown: int = 0
    attention_span: float = 0.5
    exposure_count: int = 0
    days_since_last_exposure: int = 0
    missed_hit_memory: dict[str, float] = field(default_factory=dict)
    population_memory: dict[str, float] = field(default_factory=dict)
    purchase_count: int = 0
    wait_streak: int = 0
    regret_count: int = 0
    active: bool = True
    owns_product: bool = False
    last_action: str = "wait"
    last_probability: float = 0.0
    last_decision_explanation: DecisionExplanation | None = None

    @classmethod
    def random(
        cls,
        agent_id: str,
        customer_type: CustomerType,
        rng: np.random.Generator,
        population_memory: dict[str, float] | None = None,
    ) -> "CustomerAgent":
        customer_type = normalize_customer_type(customer_type)  # type: ignore[assignment]
        traits = CUSTOMER_TYPE_WEIGHTS[customer_type]
        budget = max(30.0, rng.normal(traits["budget_mean"], traits["budget_std"]))
        satisfaction = _clamp(rng.normal(traits["satisfaction"], 0.06), 0.25, 0.9)
        patience = _clamp(rng.normal(traits["patience"], 0.08), 0.15, 1.0)
        impulse_bias = _clamp(rng.normal(traits["impulse_bias"], 0.05), -0.2, 0.3)
        trend_sensitivity = _clamp(rng.normal(traits["trend_sensitivity"], 0.08), 0.0, 1.0)
        price_sensitivity = _clamp(rng.normal(traits["price_sensitivity"], 0.09), 0.15, 1.1)
        risk_aversion = _clamp(rng.normal(traits["risk_aversion"], 0.08), 0.12, 0.95)
        deal_hunger = _clamp(rng.normal(traits["deal_hunger"], 0.1), 0.05, 0.95)
        trust_preference = _clamp(rng.normal(traits["trust_preference"], 0.08), 0.12, 0.95)
        review_sensitivity = _clamp(rng.normal(traits["review_sensitivity"], 0.08), 0.12, 0.95)
        shipping_preference = _clamp(rng.normal(traits["shipping_preference"], 0.08), 0.08, 0.95)
        attention_span = _clamp(rng.normal(traits["attention_span"], 0.09), 0.12, 0.95)
        channel_preferences = {
            "search": _clamp(rng.normal(traits["channel_search"], 0.08), 0.05, 1.0),
            "ads": _clamp(rng.normal(traits["channel_ads"], 0.08), 0.05, 1.0),
            "recommendation": _clamp(rng.normal(traits["channel_recommendation"], 0.08), 0.05, 1.0),
            "direct": _clamp(rng.normal(traits["channel_direct"], 0.08), 0.05, 1.0),
            "social": _clamp(rng.normal(traits["channel_social"], 0.08), 0.05, 1.0),
        }
        reference_price = max(18.0, budget * rng.uniform(traits["reference_low"], traits["reference_high"]))
        return cls(
            agent_id=agent_id,
            customer_type=customer_type,
            budget=round(budget, 2),
            satisfaction=satisfaction,
            patience=patience,
            impulse_bias=impulse_bias,
            trend_sensitivity=trend_sensitivity,
            price_sensitivity=price_sensitivity,
            risk_aversion=risk_aversion,
            reference_price=round(reference_price, 2),
            deal_hunger=deal_hunger,
            trust_preference=trust_preference,
            review_sensitivity=review_sensitivity,
            shipping_preference=shipping_preference,
            channel_preferences=channel_preferences,
            attention_span=attention_span,
            days_since_last_exposure=int(rng.integers(1, 4)),
            population_memory=population_memory or {},
        )

    def advance_day(self) -> None:
        if not self.active:
            return
        if self.purchase_cooldown > 0:
            self.purchase_cooldown -= 1
        self.days_since_last_exposure = min(self.days_since_last_exposure + 1, 30)
        self.patience = _clamp(self.patience + 0.01, 0.05, 1.0)

    def memory_breakdown(self, context_key: str) -> dict[str, float]:
        regret_effect = 0.0
        population_effect = 0.0
        recent_experience_effect = 0.0

        if context_key in self.missed_hit_memory:
            regret_effect += _apply_memory_effect(self.missed_hit_memory[context_key] * 0.035, 0, 2)

        if context_key in self.population_memory:
            population_effect += _apply_memory_effect(self.population_memory[context_key] * 0.012, 0, 2)

        context_parts = set(context_key.split("|"))
        for remembered_key, weight in self.missed_hit_memory.items():
            if remembered_key == context_key:
                continue
            overlap = len(context_parts.intersection(remembered_key.split("|")))
            if overlap:
                regret_effect += _apply_memory_effect(weight * overlap * 0.008, 3, 1)

        for remembered_key, weight in self.population_memory.items():
            if remembered_key == context_key:
                continue
            overlap = len(context_parts.intersection(remembered_key.split("|")))
            if overlap:
                population_effect += _apply_memory_effect(weight * overlap * 0.003, 4, 1)

        recent_events = self.memory[-5:]
        recent_event_count = 0
        for index, event in enumerate(reversed(recent_events), start=1):
            if event["context_key"] == context_key:
                recent_event_count += 1
                recent_experience_effect += _apply_memory_effect(event["reward"] * 0.02, index - 1, recent_event_count)

        unclamped_total = regret_effect + population_effect + recent_experience_effect
        total = _clamp(unclamped_total, -0.08, 0.1)

        if unclamped_total != 0 and total != unclamped_total:
            scale = total / unclamped_total
            regret_effect *= scale
            population_effect *= scale
            recent_experience_effect *= scale

        return {
            "missed_hit_effect": regret_effect,
            "population_effect": population_effect,
            "recent_experience_effect": recent_experience_effect,
            "total": total,
        }

    def memory_score(self, context_key: str) -> float:
        return self.memory_breakdown(context_key)["total"]

    def category_affinity(self, category: str) -> float:
        return float(self.category_preferences.get(category, 0.0))

    def reinforce_category_preference(self, category: str, delta: float) -> None:
        if not category:
            return
        current = float(self.category_preferences.get(category, 0.0))
        next_value = _clamp(current + delta, -0.35, 0.55)
        if abs(next_value) < 0.01:
            self.category_preferences.pop(category, None)
            return
        self.category_preferences[category] = round(next_value, 4)

    def brand_affinity(self, brand_name: str) -> float:
        if not brand_name:
            return 0.0
        return float(self.brand_loyalty.get(brand_name, 0.0))

    def reinforce_brand_loyalty(self, brand_name: str, delta: float) -> None:
        if not brand_name:
            return
        current = float(self.brand_loyalty.get(brand_name, 0.0))
        next_value = _clamp(current + delta, -0.4, 0.65)
        if abs(next_value) < 0.01:
            self.brand_loyalty.pop(brand_name, None)
            return
        self.brand_loyalty[brand_name] = round(next_value, 4)

    def channel_affinity(self, channel_name: str) -> float:
        if not channel_name:
            return 0.0
        return float(self.channel_preferences.get(channel_name, 0.0))

    def exposure_weight(self, market_state: MarketState) -> float:
        dominant_channel = max(market_state.channel_mix, key=market_state.channel_mix.get) if market_state.channel_mix else "organic"
        channel_fit = self.channel_affinity(dominant_channel)
        revisit_bonus = min(self.days_since_last_exposure, 4) * 0.05
        fatigue_penalty = min(self.exposure_count, 7) * 0.055
        traffic_multiplier = {"cold": 0.88, "warm": 1.0, "retargeted": 1.08}.get(market_state.traffic_type, 0.9)
        weight = (
            0.18
            + self.attention_span * 0.27
            + channel_fit * 0.15
            + self.patience * 0.09
            + max(self.satisfaction - 0.45, -0.18) * 0.06
            + market_state.social_proof * self.trend_sensitivity * 0.08
            + revisit_bonus
            - fatigue_penalty
        ) * traffic_multiplier
        if self.purchase_cooldown > 0:
            weight -= 0.18
        return _clamp(weight, 0.03, 1.02)

    def register_exposure(self) -> None:
        self.exposure_count += 1
        self.days_since_last_exposure = 0

    @staticmethod
    def _join_labels(labels: list[str]) -> str:
        if not labels:
            return "the signal stayed mostly balanced"
        if len(labels) == 1:
            return labels[0]
        return ", ".join(labels[:-1]) + f" and {labels[-1]}"

    def _build_reason_summary(
        self,
        *,
        action: str,
        previous_action: str | None,
        changed_mind: bool,
        adjusted_probability: float,
        buy_threshold: float,
        leave_threshold: float,
        positive_drivers: list[str],
        negative_drivers: list[str],
    ) -> str:
        if action == "buy":
            trigger = (
                f"final confidence reached {adjusted_probability:.0%}, above the buy line of "
                f"{buy_threshold:.0%}"
            )
            driver_clause = self._join_labels(positive_drivers[:2])
            counter_clause = (
                f" despite {self._join_labels(negative_drivers[:1])}" if negative_drivers else ""
            )
        elif action == "leave":
            trigger = (
                f"confidence slipped to {adjusted_probability:.0%}, below the leave line of "
                f"{leave_threshold:.0%}"
            )
            driver_clause = self._join_labels(negative_drivers[:2])
            counter_clause = (
                f" even though {self._join_labels(positive_drivers[:1])}" if positive_drivers else ""
            )
        else:
            trigger = (
                f"confidence settled at {adjusted_probability:.0%}, between the buy line of "
                f"{buy_threshold:.0%} and leave line of {leave_threshold:.0%}"
            )
            focus = positive_drivers[:1] + negative_drivers[:1]
            driver_clause = self._join_labels(focus)
            counter_clause = ""

        if changed_mind and previous_action:
            return (
                f"The agent shifted from {previous_action} to {action} because {driver_clause}{counter_clause}, "
                f"and {trigger}."
            )

        return f"The agent chose to {action} because {driver_clause}{counter_clause}, and {trigger}."

    def decision_feature_row(self) -> dict[str, float | str]:
        return {
            "customer_type": self.customer_type,
            "budget": float(self.budget),
            "purchase_count": float(self.purchase_count),
            "deal_hunger": float(self.deal_hunger),
            "satisfaction": float(self.satisfaction),
            "price_sensitivity": float(self.price_sensitivity),
            "reference_price": float(self.reference_price),
            "purchase_cooldown": float(self.purchase_cooldown),
        }

    def decide(
        self,
        market_state: MarketState,
        model_bundle: dict[str, Any],
        rng: np.random.Generator,
        recommendation_context: RecommendationContext | None = None,
    ) -> AgentDecision:
        if not self.active or self.owns_product:
            self.last_action = "wait"
            self.last_probability = 0.0
            self.last_decision_explanation = DecisionExplanation(
                previous_action=None,
                changed_mind=False,
                change_score=0.0,
                reason_summary="The agent already owned the product or had exited the market, so it stayed inactive.",
                explanation_lines=[
                    "No new evaluation was made because this customer was already inactive for the current product.",
                ],
            )
            return AgentDecision(
                agent_id=self.agent_id,
                action="wait",
                base_probability=0.0,
                adjusted_probability=0.0,
                memory_effect=0.0,
                explanation=self.last_decision_explanation,
            )

        feature_columns = model_bundle.get("feature_columns")
        features = pd.DataFrame(
            [
                build_base_feature_row(
                    price=market_state.price,
                    discount=market_state.discount,
                    customer_type=self.customer_type,
                    budget=self.budget,
                    reference_price=self.reference_price,
                    social_proof=market_state.social_proof,
                    scarcity_index=market_state.scarcity_index,
                    seasonal_multiplier=market_state.seasonal_multiplier,
                    consideration_friction=market_state.consideration_friction,
                    purchase_count=self.purchase_count,
                    satisfaction=self.satisfaction,
                    deal_hunger=self.deal_hunger,
                    price_sensitivity=self.price_sensitivity,
                    context_key=market_state.context_key,
                )
            ]
        )
        model = model_bundle["model"]
        synthetic_probability = float(model.predict_proba(features[feature_columns])[0][1])
        behavior_layer = model_bundle.get("behavior_layer")
        effective_price = market_state.effective_price
        behavior_probability = synthetic_probability
        behavior_sensitivity = self.price_sensitivity
        calibration_adjustment = 0.0
        inferred_segment = self.customer_type
        if behavior_layer and getattr(behavior_layer, "enabled", False):
            product_context = {
                "price": market_state.price,
                "discount": market_state.discount,
                "effective_price": effective_price,
                "social_proof": market_state.social_proof,
                "scarcity_index": market_state.scarcity_index,
            }
            inferred_segment = behavior_layer.infer_customer_segment(self, product_context)
            behavior_probability = behavior_layer.predict_buy_probability(self, product_context)
            behavior_sensitivity = behavior_layer.predict_price_sensitivity(self, product_context)
            calibration_adjustment = behavior_layer.calibration_adjustment(
                self,
                product_context,
                behavior_probability,
            )

        return self.decide_with_signals(
            market_state,
            rng,
            synthetic_probability=synthetic_probability,
            behavior_probability=behavior_probability,
            behavior_sensitivity=behavior_sensitivity,
            inferred_segment=str(inferred_segment),
            calibration_adjustment=calibration_adjustment,
            recommendation_context=recommendation_context,
        )

    def decide_with_signals(
        self,
        market_state: MarketState,
        rng: np.random.Generator,
        *,
        synthetic_probability: float,
        behavior_probability: float,
        behavior_sensitivity: float,
        inferred_segment: str,
        calibration_adjustment: float,
        recommendation_context: RecommendationContext | None = None,
    ) -> AgentDecision:
        memory_breakdown = self.memory_breakdown(market_state.context_key)
        memory_effect = memory_breakdown["total"]
        effective_price = market_state.effective_price
        recommendation_boost = (
            float(np.clip(recommendation_context.recommendation_boost, 0.0, 0.045))
            if recommendation_context
            else 0.0
        )
        competitor_pressure = float(recommendation_context.competitor_pressure) if recommendation_context else 0.0
        category_affinity_effect = float(recommendation_context.category_affinity_effect) if recommendation_context else 0.0
        brand_loyalty_effect = float(recommendation_context.brand_loyalty_effect) if recommendation_context else 0.0
        channel_effect = float(recommendation_context.channel_effect) if recommendation_context else 0.0
        trust_effect = float(recommendation_context.trust_effect) if recommendation_context else 0.0
        review_effect = float(recommendation_context.review_effect) if recommendation_context else 0.0
        shipping_effect = float(recommendation_context.shipping_effect) if recommendation_context else 0.0
        organic_discovery_effect = float(recommendation_context.organic_discovery_effect) if recommendation_context else 0.0
        switch_probability_hint = float(recommendation_context.switch_probability_hint) if recommendation_context else 0.0
        primary_channel = str(recommendation_context.primary_channel) if recommendation_context else "organic"
        target_recommended = bool(recommendation_context.target_recommended) if recommendation_context else False
        recommendation_rank = recommendation_context.target_rank if recommendation_context else None
        recommended_products = recommendation_context.recommended_products if recommendation_context else []
        target_brand_name = str(recommendation_context.target_brand_name) if recommendation_context else ""
        target_shipping_days = float(recommendation_context.target_shipping_days) if recommendation_context else 0.0
        target_shipping_cost = float(recommendation_context.target_shipping_cost) if recommendation_context else 0.0
        target_return_risk = float(recommendation_context.target_return_risk) if recommendation_context else 0.0
        target_cancellation_risk = float(recommendation_context.target_cancellation_risk) if recommendation_context else 0.0
        target_score = float(recommendation_context.target_score) if recommendation_context else 0.0
        target_quality_score = float(recommendation_context.target_quality_score) if recommendation_context else 0.0
        target_review_score = float(recommendation_context.target_review_score) if recommendation_context else 0.0
        target_brand_trust_score = float(recommendation_context.target_brand_trust_score) if recommendation_context else 0.0
        top_competitor_name = (
            str(recommendation_context.top_competitor_name) if recommendation_context and recommendation_context.top_competitor_name else ""
        )
        top_competitor_brand_name = (
            str(recommendation_context.top_competitor_brand_name)
            if recommendation_context and recommendation_context.top_competitor_brand_name
            else ""
        )
        top_competitor_shipping_days = float(recommendation_context.top_competitor_shipping_days) if recommendation_context else 0.0
        top_competitor_shipping_cost = float(recommendation_context.top_competitor_shipping_cost) if recommendation_context else 0.0
        top_competitor_score = float(recommendation_context.top_competitor_score) if recommendation_context else 0.0
        top_competitor_quality_score = float(recommendation_context.top_competitor_quality_score) if recommendation_context else 0.0
        top_competitor_review_score = float(recommendation_context.top_competitor_review_score) if recommendation_context else 0.0
        top_competitor_brand_trust_score = float(recommendation_context.top_competitor_brand_trust_score) if recommendation_context else 0.0
        top_competitor_id = recommendation_context.top_competitor_id if recommendation_context else None
        top_competitor_category = recommendation_context.top_competitor_category if recommendation_context else None
        normalized_target_category = normalize_product_category(raw_category=recommendation_context.target_category) if recommendation_context else "general"
        category_prior = CATEGORY_PRIOR_REGISTRY.get(
            str(recommendation_context.target_category) if recommendation_context else normalized_target_category
        )
        recommendation_weight = float(category_prior.get("recommendation_weight", 0.48))
        review_importance = float(category_prior.get("review_importance", 0.56))
        trust_importance = float(category_prior.get("trust_importance", 0.56))
        shipping_importance = float(category_prior.get("shipping_importance", 0.46))
        launch_weight = float(category_prior.get("launch_weight", 0.5))
        elasticity_class = str(category_prior.get("price_elasticity_class", "medium"))
        price_penalty_coef = {"high": 2.5, "medium": 1.5, "low": 0.8}.get(elasticity_class, 1.5)
        category_context_scale = {
            "electronics": 0.96,
            "home_living": 0.99,
            "beauty_personal_care": 0.9,
            "essentials": 1.02,
            "fashion_accessories": 0.97,
            "sports_outdoor": 1.04,
            "office_school": 0.9,
            "baby_kids": 1.04,
        }.get(normalized_target_category, 0.96)
        category_recommendation_scale = {
            "electronics": 0.94,
            "home_living": 0.98,
            "beauty_personal_care": 0.82,
            "essentials": 0.92,
            "fashion_accessories": 0.74,
            "sports_outdoor": 0.92,
            "office_school": 0.9,
            "baby_kids": 0.94,
        }.get(normalized_target_category, 0.94)
        category_competitor_scale = {
            "electronics": 0.86,
            "home_living": 1.04,
            "beauty_personal_care": 1.02,
            "essentials": 0.88,
            "fashion_accessories": 1.14,
            "sports_outdoor": 0.9,
            "office_school": 0.96,
            "baby_kids": 0.86,
        }.get(normalized_target_category, 0.92)
        category_trust_review_scale = {
            "electronics": 1.02,
            "home_living": 0.98,
            "beauty_personal_care": 0.92,
            "essentials": 0.94,
            "fashion_accessories": 0.98,
            "sports_outdoor": 0.98,
            "office_school": 0.9,
            "baby_kids": 1.05,
        }.get(normalized_target_category, 0.96)
        durable_high_ticket = (
            (normalized_target_category == "electronics" and effective_price >= 120)
            or (normalized_target_category == "home_living" and effective_price >= 150)
            or (market_state.durability_score >= 0.72 and effective_price >= 220)
        )
        recognized_brand = has_recognized_brand(target_brand_name)
        customer_family = normalize_customer_family(self.customer_type)
        inferred_family = normalize_customer_family(inferred_segment)
        category_affinity_effect *= 0.9 + recommendation_weight * 0.18
        brand_loyalty_effect *= 0.9 + trust_importance * 0.1
        channel_effect *= 0.88 + recommendation_weight * 0.12
        trust_effect *= 0.86 + trust_importance * 0.22
        review_effect *= 0.86 + review_importance * 0.2
        shipping_effect *= 0.86 + shipping_importance * 0.18
        organic_discovery_effect *= 0.88 + recommendation_weight * 0.18
        recommendation_boost *= 0.9 + recommendation_weight * 0.14
        category_affinity_effect *= category_context_scale
        brand_loyalty_effect *= category_context_scale
        channel_effect *= category_context_scale
        trust_effect *= category_trust_review_scale
        review_effect *= category_trust_review_scale
        shipping_effect *= 0.94 + shipping_importance * 0.1
        organic_discovery_effect *= category_context_scale
        recommendation_boost *= category_recommendation_scale
        competitor_pressure *= category_competitor_scale
        switch_probability_hint *= category_competitor_scale

        probability_cap = compute_contextual_cap(
            category=normalized_target_category,
            price_band=_price_band(effective_price),
            traffic_type=market_state.traffic_type,
            trust_score=target_brand_trust_score,
            review_score=target_review_score,
            recognized_brand=recognized_brand,
        )
        synthetic_cap_multiplier = (
            1.6
            if durable_high_ticket and recognized_brand
            else 1.35
            if durable_high_ticket
            else 1.18
            if normalized_target_category == "electronics"
            else 1.08
            if normalized_target_category in {"beauty_personal_care", "essentials"}
            else 1.15
        )
        synthetic_probability = min(synthetic_probability, probability_cap * synthetic_cap_multiplier + 0.015)
        behavior_probability = min(behavior_probability, probability_cap)
        positive_calibration_cap = 0.018 if market_state.traffic_type == "cold" else 0.032 if market_state.traffic_type == "warm" else 0.05
        calibration_adjustment = float(np.clip(calibration_adjustment, -0.08, positive_calibration_cap))
        synthetic_weight = (
            0.42
            if durable_high_ticket
            else 0.38
            if normalized_target_category == "electronics"
            else 0.28
            if normalized_target_category in {"beauty_personal_care", "essentials"}
            else 0.34
        )
        behavior_weight = 1.0 - synthetic_weight

        base_probability = _clamp(
            (synthetic_probability * synthetic_weight) + (behavior_probability * behavior_weight) + calibration_adjustment,
            0.005,
            min(0.94, probability_cap + (0.11 if durable_high_ticket else 0.05 if normalized_target_category in {"beauty_personal_care", "essentials"} else 0.07)),
        )
        affordability_ratio = effective_price / max(self.budget, 1.0)
        affordability_anchor = float(self.budget)
        if durable_high_ticket:
            affordability_anchor = max(
                affordability_anchor,
                self.reference_price * (1.16 if normalized_target_category == "electronics" else 1.08),
            )
            affordability_anchor *= 1 + max(0.0, trust_effect) * 0.75 + max(0.0, review_effect) * 0.55
            if normalized_target_category == "electronics" and recognized_brand:
                affordability_anchor *= 1.14 + max(0.0, market_state.discount - 10) / 100 * 0.18
            if customer_family == "premium":
                affordability_anchor *= 1.14
            elif inferred_family == "premium":
                affordability_anchor *= 1.08
            elif customer_family == "impulsive" and market_state.discount >= 14:
                affordability_anchor *= 1.06
        adjusted_affordability_ratio = effective_price / max(affordability_anchor, 1.0)
        satisfaction_effect = (self.satisfaction - 0.5) * 0.22
        trend_effect = market_state.social_proof * self.trend_sensitivity * 0.17
        scarcity_effect = market_state.scarcity_index * max(self.impulse_bias, 0.0) * 0.16
        reference_gap = (effective_price - self.reference_price) / max(self.reference_price, 1.0)
        reference_effect = float(np.clip((-reference_gap * 0.18) + (self.deal_hunger * market_state.discount / 100 * 0.12), -0.18, 0.2))
        cooldown_penalty = 0.07 if self.purchase_cooldown > 0 else 0.0
        affordability_gap = max(0.0, adjusted_affordability_ratio - (0.94 if durable_high_ticket else 0.86))
        seasonality_effect = float(
            np.clip(
                (market_state.seasonal_multiplier - 1.0) * (0.11 + (self.trend_sensitivity * 0.05))
                + market_state.payday_effect * (0.05 + self.deal_hunger * 0.05)
                + market_state.festival_effect * (0.04 + max(self.impulse_bias, 0.0) * 0.05)
                + market_state.school_season_effect * 0.03
                + market_state.weather_effect * 0.035,
                -0.03,
                0.08,
            )
        )
        effective_price_sensitivity = _clamp(
            (self.price_sensitivity * 0.55) + (behavior_sensitivity * 0.7),
            0.12,
            1.2,
        )
        too_good_to_be_true_penalty = 0.0
        if durable_high_ticket:
            suspicious_ratio = effective_price / max(self.reference_price, effective_price)
            if suspicious_ratio < 0.62:
                too_good_to_be_true_penalty = _clamp((0.62 - suspicious_ratio) * 0.22, 0.0, 0.12)
        price_penalty = affordability_gap * (
            0.12 + effective_price_sensitivity * 0.42 + self.risk_aversion * 0.18
        ) * price_penalty_coef * market_state.price_elasticity_multiplier
        if normalized_target_category == "essentials":
            price_penalty *= 0.82 if effective_price <= 28 else 0.9
        elif normalized_target_category == "sports_outdoor":
            price_penalty *= 0.9 if effective_price <= 45 else 0.94
        elif normalized_target_category == "baby_kids":
            price_penalty *= 0.88 if effective_price <= 24 else 0.94
        elif normalized_target_category == "home_living":
            price_penalty *= 0.72 if effective_price <= 180 else 0.82
        elif normalized_target_category == "fashion_accessories":
            price_penalty *= 1.08 if effective_price <= 45 else 1.04
        elif normalized_target_category == "office_school":
            price_penalty *= 1.02 if effective_price <= 35 else 1.0
        elif normalized_target_category == "beauty_personal_care":
            price_penalty *= 1.04 if effective_price <= 50 else 1.0
        elif durable_high_ticket and recognized_brand and market_state.discount >= 12:
            price_penalty *= 0.82 if normalized_target_category == "electronics" else 0.92
        consideration_penalty = float(
            np.clip(
                market_state.consideration_friction
                * (
                    0.48
                    + self.risk_aversion * 0.34
                    + self.review_sensitivity * 0.16
                    + self.trust_preference * 0.08
                    - max(self.impulse_bias, 0.0) * 0.18
                    - market_state.social_proof * 0.08
                )
                * (0.72 if self.last_action == "wait" else 1.0),
                0.0,
                0.22,
            )
        )
        if normalized_target_category == "sports_outdoor":
            consideration_penalty *= 0.82 if effective_price <= 45 else 0.9
        elif normalized_target_category == "office_school":
            consideration_penalty *= 0.76 if effective_price <= 40 else 0.84
        elif normalized_target_category == "baby_kids":
            consideration_penalty *= 0.88 if target_review_score >= 0.58 and target_brand_trust_score >= 0.58 else 0.94
        elif normalized_target_category == "fashion_accessories":
            consideration_penalty *= 0.95
        elif normalized_target_category == "essentials":
            consideration_penalty *= 0.78
        elif normalized_target_category == "home_living":
            consideration_penalty *= 0.8 if effective_price <= 180 else 0.88
        elif normalized_target_category == "beauty_personal_care":
            consideration_penalty *= 1.06 if market_state.traffic_type == "cold" else 1.0
        elif normalized_target_category == "electronics" and recognized_brand and target_brand_trust_score >= 0.6:
            consideration_penalty *= 0.8
        fit_bonus = 0.0
        if customer_family == "premium":
            if 0.38 <= adjusted_affordability_ratio <= 1.02:
                fit_bonus += 0.08
            if market_state.discount <= 18 and market_state.social_proof >= 0.28:
                fit_bonus += 0.03
        elif customer_family == "budget":
            if adjusted_affordability_ratio <= 0.62:
                fit_bonus += 0.05
            elif adjusted_affordability_ratio >= 0.95:
                fit_bonus -= 0.03
        else:
            if market_state.social_proof >= 0.45 or market_state.scarcity_index >= 0.58:
                fit_bonus += 0.06
        if durable_high_ticket and target_brand_trust_score >= 0.6 and target_review_score >= 0.6:
            if adjusted_affordability_ratio <= 1.08:
                fit_bonus += 0.035
            elif adjusted_affordability_ratio <= 1.16 and market_state.discount >= 12:
                fit_bonus += 0.02
        if inferred_family != customer_family:
            if inferred_family == "premium" and adjusted_affordability_ratio <= 1.02:
                fit_bonus += 0.035
            elif inferred_family == "budget" and adjusted_affordability_ratio >= 0.84:
                fit_bonus -= 0.035
            elif inferred_family == "impulsive" and market_state.social_proof >= 0.35:
                fit_bonus += 0.03
        brand_confidence_bonus = 0.0
        if durable_high_ticket and recognized_brand:
            brand_confidence_bonus += 0.035
        if durable_high_ticket and target_brand_trust_score >= 0.64:
            brand_confidence_bonus += 0.03
        if durable_high_ticket and target_review_score >= 0.62:
            brand_confidence_bonus += 0.02
        if (
            normalized_target_category == "electronics"
            and target_quality_score >= max(0.56, top_competitor_quality_score - 0.03)
            and target_brand_trust_score >= 0.52
        ):
            brand_confidence_bonus += 0.018
        saturation_penalty = 0.0
        if market_state.adoption_target_upper > 0:
            saturation_ratio = market_state.adoption_rate / market_state.adoption_target_upper
            if normalized_target_category == "beauty_personal_care":
                trigger_ratio = 0.45
                penalty_scale = 0.26
            elif normalized_target_category == "essentials":
                trigger_ratio = 0.55
                penalty_scale = 0.2
            else:
                trigger_ratio = 0.72
                penalty_scale = 0.12 if durable_high_ticket else 0.15
            if saturation_ratio > trigger_ratio:
                saturation_penalty = _clamp((saturation_ratio - trigger_ratio) * penalty_scale, 0.0, 0.24)

        context_effects = {
            "category_affinity_effect": category_affinity_effect,
            "brand_loyalty_effect": brand_loyalty_effect,
            "channel_effect": channel_effect,
            "trust_effect": trust_effect,
            "review_effect": review_effect,
            "shipping_effect": shipping_effect,
            "organic_discovery_effect": organic_discovery_effect,
            "recommendation_boost": recommendation_boost,
        }
        positive_context_total = sum(max(0.0, value) for value in context_effects.values())
        positive_context_cap = 0.09 if durable_high_ticket else 0.12
        if normalized_target_category in {"sports_outdoor", "office_school", "baby_kids"}:
            positive_context_cap += 0.01
        elif normalized_target_category in {"beauty_personal_care", "fashion_accessories"}:
            positive_context_cap += 0.015
        if normalized_target_category in {"beauty_personal_care", "office_school"}:
            positive_context_cap -= 0.018
        elif normalized_target_category in {"home_living", "essentials", "sports_outdoor", "baby_kids"}:
            positive_context_cap += 0.005
        if positive_context_total > positive_context_cap:
            context_scale = positive_context_cap / positive_context_total
            for key, value in list(context_effects.items()):
                if value > 0:
                    context_effects[key] = value * context_scale
        category_affinity_effect = float(context_effects["category_affinity_effect"])
        brand_loyalty_effect = float(context_effects["brand_loyalty_effect"])
        channel_effect = float(context_effects["channel_effect"])
        trust_effect = float(context_effects["trust_effect"])
        review_effect = float(context_effects["review_effect"])
        shipping_effect = float(context_effects["shipping_effect"])
        organic_discovery_effect = float(context_effects["organic_discovery_effect"])
        recommendation_boost = float(context_effects["recommendation_boost"])

        noise_scale = 0.018 if normalized_target_category in {"electronics", "office_school"} else 0.02
        noise = float(rng.normal(0.0, noise_scale))

        adjusted_probability = _clamp(
            base_probability
            + memory_effect
            + satisfaction_effect
            + trend_effect
            + scarcity_effect
            + reference_effect
            + fit_bonus
            + brand_confidence_bonus
            + seasonality_effect
            + category_affinity_effect
            + brand_loyalty_effect
            + channel_effect
            + trust_effect
            + review_effect
            + shipping_effect
            + organic_discovery_effect
            + recommendation_boost
            - price_penalty
            - consideration_penalty
            - too_good_to_be_true_penalty
            - competitor_pressure
            - saturation_penalty
            - cooldown_penalty
            + noise,
            0.01,
            0.99,
        )
        if self.wait_streak > 0:
            wait_decay = 0.965 ** self.wait_streak
            urgency_counterweight = min(
                0.04,
                max(0.0, market_state.scarcity_index - 0.55) * 0.05 + max(0.0, market_state.discount - 12) / 100 * 0.04,
            )
            adjusted_probability = _clamp(adjusted_probability * wait_decay + urgency_counterweight, 0.01, 0.99)
        if durable_high_ticket:
            intent_scale = (
                0.95
                if recognized_brand and target_brand_trust_score >= 0.6 and market_state.discount >= 12
                else 0.91
                if recognized_brand and target_brand_trust_score >= 0.6
                else 0.78
            )
        elif normalized_target_category == "beauty_personal_care":
            intent_scale = 0.68 if market_state.traffic_type == "cold" else 0.76 if market_state.traffic_type == "warm" else 0.84
        elif normalized_target_category == "essentials":
            intent_scale = 0.66 if market_state.traffic_type == "cold" else 0.74 if market_state.traffic_type == "warm" else 0.8
        elif normalized_target_category == "electronics":
            if effective_price <= 60:
                intent_scale = 0.8 if market_state.traffic_type == "cold" else 0.86 if market_state.traffic_type == "warm" else 0.9
            else:
                intent_scale = 0.76 if recognized_brand else 0.71
        elif normalized_target_category == "sports_outdoor":
            intent_scale = 0.58 if market_state.traffic_type == "cold" else 0.66 if market_state.traffic_type == "warm" else 0.74
        elif normalized_target_category == "office_school":
            intent_scale = 0.58 if market_state.traffic_type == "cold" else 0.64 if market_state.traffic_type == "warm" else 0.7
        elif normalized_target_category == "baby_kids":
            intent_scale = 0.6 if market_state.traffic_type == "cold" else 0.66 if market_state.traffic_type == "warm" else 0.74
        elif normalized_target_category == "fashion_accessories":
            intent_scale = 0.6 if market_state.traffic_type == "cold" else 0.67 if market_state.traffic_type == "warm" else 0.74
        elif normalized_target_category == "home_living":
            intent_scale = 0.8 if market_state.traffic_type == "cold" else 0.84 if market_state.traffic_type == "warm" else 0.88
        else:
            intent_scale = 0.6
        market_stress = max(0.0, 0.6 - float(getattr(market_state, "market_temperature", 0.62))) + max(
            0.0,
            float(getattr(market_state, "volatility", 0.08)) - 0.08,
        ) * 1.6
        if market_state.traffic_type == "cold" and market_stress > 0:
            if normalized_target_category == "electronics" and durable_high_ticket:
                intent_scale -= market_stress * 0.28
            elif normalized_target_category == "beauty_personal_care":
                intent_scale += market_stress * 0.22
            elif normalized_target_category == "essentials":
                intent_scale += market_stress * 0.4
            elif normalized_target_category == "sports_outdoor":
                intent_scale += market_stress * 0.5
            elif normalized_target_category == "baby_kids":
                intent_scale += market_stress * 0.24
            elif normalized_target_category in {"fashion_accessories", "home_living"}:
                intent_scale += market_stress * 0.08
        market_relief = max(0.0, float(getattr(market_state, "market_temperature", 0.62)) - 0.68) + max(
            0.0,
            0.08 - float(getattr(market_state, "volatility", 0.08)),
        ) * 1.2
        if market_state.traffic_type == "cold" and market_relief > 0:
            if normalized_target_category == "electronics" and durable_high_ticket:
                intent_scale -= market_relief * 0.28
            elif normalized_target_category == "office_school":
                intent_scale -= market_relief * 0.18
            elif normalized_target_category == "baby_kids":
                intent_scale -= market_relief * 0.22
            elif normalized_target_category == "essentials":
                intent_scale += market_relief * 0.18
        intent_scale += launch_weight * 0.015 + recommendation_weight * 0.01
        adjusted_probability = _clamp(adjusted_probability * intent_scale, 0.01, 0.99)

        buy_threshold = _clamp(
            0.23
            - (self.impulse_bias * 0.07)
            - (max(self.satisfaction - 0.55, 0.0) * 0.04)
            - (memory_effect * 0.1)
            - (reference_effect * 0.07)
            - (fit_bonus * 0.1)
            - (seasonality_effect * 0.04)
            - (category_affinity_effect * 0.05)
            - (brand_loyalty_effect * 0.06)
            - (channel_effect * 0.04)
            - (trust_effect * 0.05)
            - (review_effect * 0.04)
            - (recommendation_boost * 0.03),
            0.18,
            0.46,
        )
        buy_threshold = _clamp(
            buy_threshold
            + market_state.consideration_friction * (0.18 + self.risk_aversion * 0.08)
            + (0.035 if durable_high_ticket else 0.01)
            + too_good_to_be_true_penalty * 0.8,
            0.18,
            0.5,
        )
        if durable_high_ticket and recognized_brand:
            buy_threshold = _clamp(
                buy_threshold
                - 0.065
                - max(0.0, target_brand_trust_score - 0.6) * 0.05
                - max(0.0, target_review_score - 0.6) * 0.04,
                0.16,
                0.48,
            )
        leave_threshold = _clamp(
            0.11
            + max(0.0, 0.56 - self.satisfaction) * 0.18
            + max(0.0, 0.5 - self.patience) * 0.12
            + max(0.0, affordability_gap - 0.06) * 0.18
            + max(0.0, reference_gap) * self.risk_aversion * 0.12
            + (competitor_pressure * 0.24)
            + too_good_to_be_true_penalty * 0.3
            - max(0.0, seasonality_effect) * 0.08
            - (recommendation_boost * 0.02)
            - (brand_loyalty_effect * 0.04)
            - (channel_effect * 0.03)
            - (trust_effect * 0.04)
            - (review_effect * 0.04)
            - (market_state.consideration_friction * 0.04)
            - max(0.0, fit_bonus) * 0.12,
            0.08,
            0.28,
        )
        if durable_high_ticket and recognized_brand:
            leave_threshold = _clamp(leave_threshold - 0.04, 0.06, 0.24)
        elif normalized_target_category == "beauty_personal_care":
            buy_threshold = _clamp(buy_threshold - 0.015, 0.17, 0.44)
            leave_threshold = _clamp(leave_threshold + 0.004, 0.07, 0.24)
        elif normalized_target_category == "essentials":
            buy_threshold = _clamp(buy_threshold - (0.01 if effective_price <= 30 else 0.006), 0.17, 0.43)
            leave_threshold = _clamp(leave_threshold - 0.002, 0.06, 0.23)
        elif normalized_target_category == "sports_outdoor":
            buy_threshold = _clamp(buy_threshold - (0.008 if effective_price <= 40 else 0.004), 0.17, 0.43)
            leave_threshold = _clamp(leave_threshold - 0.004, 0.06, 0.23)
        elif normalized_target_category == "electronics" and effective_price <= 60:
            buy_threshold = _clamp(buy_threshold - 0.018, 0.16, 0.42)
            leave_threshold = _clamp(leave_threshold - 0.008, 0.06, 0.24)
        elif normalized_target_category == "office_school":
            buy_threshold = _clamp(buy_threshold - (0.004 if effective_price <= 35 else 0.0), 0.17, 0.44)
            leave_threshold = _clamp(leave_threshold - 0.002, 0.06, 0.23)
        elif normalized_target_category == "baby_kids":
            buy_threshold = _clamp(
                buy_threshold - (0.012 if target_review_score >= 0.6 and target_brand_trust_score >= 0.6 else 0.006),
                0.16,
                0.42,
            )
            leave_threshold = _clamp(leave_threshold - 0.006, 0.06, 0.22)
        elif normalized_target_category == "fashion_accessories":
            buy_threshold = _clamp(buy_threshold - 0.012, 0.17, 0.44)
            leave_threshold = _clamp(leave_threshold - 0.001, 0.06, 0.23)
        elif normalized_target_category == "home_living":
            buy_threshold = _clamp(buy_threshold - 0.012, 0.17, 0.44)
            leave_threshold = _clamp(leave_threshold - 0.006, 0.06, 0.22)
        if market_state.traffic_type == "cold" and market_stress > 0:
            if normalized_target_category == "essentials" and effective_price <= 30:
                buy_threshold = _clamp(buy_threshold - market_stress * 0.14, 0.16, 0.42)
                leave_threshold = _clamp(leave_threshold - market_stress * 0.04, 0.06, 0.22)
            elif normalized_target_category == "sports_outdoor" and effective_price <= 40:
                buy_threshold = _clamp(buy_threshold - market_stress * 0.2, 0.16, 0.42)
                leave_threshold = _clamp(leave_threshold - market_stress * 0.06, 0.06, 0.22)
        if market_state.traffic_type == "cold" and market_relief > 0:
            if normalized_target_category == "electronics" and durable_high_ticket:
                buy_threshold = _clamp(buy_threshold + market_relief * 0.08, 0.18, 0.46)
                leave_threshold = _clamp(leave_threshold + market_relief * 0.03, 0.06, 0.24)
            elif normalized_target_category == "office_school":
                buy_threshold = _clamp(buy_threshold + market_relief * 0.08, 0.18, 0.45)
            elif normalized_target_category == "baby_kids":
                buy_threshold = _clamp(buy_threshold + market_relief * 0.06, 0.17, 0.43)
            elif normalized_target_category == "essentials" and effective_price <= 30:
                buy_threshold = _clamp(buy_threshold - market_relief * 0.08, 0.16, 0.42)
                leave_threshold = _clamp(leave_threshold - market_relief * 0.02, 0.06, 0.22)
        competitor_switch_gate = 0.05
        if normalized_target_category == "home_living":
            competitor_switch_gate = 0.006
        elif normalized_target_category == "fashion_accessories":
            competitor_switch_gate = 0.01
        elif normalized_target_category in {"office_school", "baby_kids"}:
            competitor_switch_gate = 0.008
        if durable_high_ticket and recognized_brand and market_state.discount >= 12:
            buy_threshold = _clamp(buy_threshold - 0.015, 0.16, 0.46)
        if self.wait_streak > 0:
            leave_threshold = _clamp(leave_threshold + min(self.wait_streak, 4) * 0.018, 0.08, 0.34)
            buy_threshold = _clamp(buy_threshold + min(self.wait_streak, 4) * 0.012, 0.18, 0.56)

        if adjusted_probability >= buy_threshold:
            action = "buy"
        elif adjusted_probability <= leave_threshold:
            action = "leave"
        else:
            action = "wait"
        if durable_high_ticket and self.last_action == "wait" and action == "buy" and adjusted_probability < (buy_threshold + 0.05):
            action = "wait"

        selected_competitor = False
        selected_product_id: str | None = None
        selected_product_name: str | None = None
        selected_product_category: str | None = None
        if (
            action != "buy"
            and top_competitor_id
            and top_competitor_name
            and competitor_pressure >= competitor_switch_gate
        ):
            competitor_switch_probability = _clamp(
                switch_probability_hint
                + max(0.0, top_competitor_score - adjusted_probability) * 0.1
                + max(0.0, top_competitor_quality_score - target_quality_score) * 0.05
                + max(0.0, top_competitor_brand_trust_score - target_brand_trust_score) * 0.04
                + (0.03 if not target_recommended else 0.0),
                0.0,
                0.32,
            )
            if rng.random() < competitor_switch_probability:
                action = "leave"
                selected_competitor = True
                selected_product_id = str(top_competitor_id)
                selected_product_name = top_competitor_name
                selected_product_category = str(top_competitor_category) if top_competitor_category else None

        previous_action = self.last_action if self.memory else None
        changed_mind = previous_action is not None and previous_action != action

        positive_contributions: list[tuple[float, str]] = []
        negative_contributions: list[tuple[float, str]] = []
        drivers = [
            (
                behavior_probability - synthetic_probability,
                "real-world behavior learning from Olist and Online Retail purchase patterns",
            ),
            (
                calibration_adjustment,
                "calibration toward real-world price and demand patterns",
            ),
            (memory_breakdown["missed_hit_effect"], "regret from missing similar hit products"),
            (memory_breakdown["population_effect"], "crowd memory showing similar offers performed well"),
            (memory_breakdown["recent_experience_effect"], "recent personal experience in the same market context"),
            (satisfaction_effect, "current satisfaction with recent outcomes"),
            (trend_effect, "strong social proof from other customers"),
            (scarcity_effect, "scarcity pressure and impulse response"),
            (
                reference_effect,
                "the offer landing near or below the agent's internal reference price",
            ),
            (fit_bonus, "the offer matching this persona's natural buying style"),
            (brand_confidence_bonus, "brand familiarity and product credibility reducing hesitation"),
            (seasonality_effect, f"seasonal timing from {market_state.season_name.replace('_', ' ')} and payday/festival effects"),
            (category_affinity_effect, "past category taste making this item feel familiar"),
            (brand_loyalty_effect, "existing trust in this brand from prior wins"),
            (channel_effect, f"discovery through the {primary_channel} channel matching this agent"),
            (trust_effect, "brand trust and seller confidence supporting the purchase"),
            (review_effect, "review quality improving confidence"),
            (shipping_effect, "shipping speed and cost matching the agent's urgency"),
            (organic_discovery_effect, "organic discovery pull from marketplace browsing"),
            (
                recommendation_boost,
                "platform recommendations increasing this product's visibility",
            ),
            (-price_penalty, "price pressure against the agent's budget comfort zone"),
            (
                -consideration_penalty,
                "durable-product caution creating a slower, more deliberate buying process",
            ),
            (
                -competitor_pressure,
                "recommended competing products pulling attention away",
            ),
            (
                -too_good_to_be_true_penalty,
                "a suspiciously cheap premium-style price raising scam or refurbished concern",
            ),
            (-cooldown_penalty, "cooldown after a recent purchase"),
            (noise, "a small human-style unpredictable reaction"),
        ]
        for value, label in drivers:
            if value >= 0.015:
                positive_contributions.append((value, label))
            elif value <= -0.015:
                negative_contributions.append((value, label))

        positive_contributions.sort(key=lambda item: item[0], reverse=True)
        negative_contributions.sort(key=lambda item: item[0])
        positive_labels = [label for _, label in positive_contributions]
        negative_labels = [label for _, label in negative_contributions]

        reason_summary = self._build_reason_summary(
            action=action,
            previous_action=previous_action,
            changed_mind=changed_mind,
            adjusted_probability=adjusted_probability,
            buy_threshold=buy_threshold,
            leave_threshold=leave_threshold,
            positive_drivers=positive_labels,
            negative_drivers=negative_labels,
        )
        if selected_competitor and selected_product_name:
            reason_summary += f" It ultimately drifted toward {selected_product_name} after stronger recommendation pressure from alternatives."

        explanation_lines = [
            (
                f"The hybrid ML layer started at {base_probability:.0%}: synthetic engine {synthetic_probability:.0%}, "
                f"real-data behavior layer {behavior_probability:.0%}, and calibration {calibration_adjustment:+.0%}."
            ),
            (
                f"The recommendation engine showed the target product {'inside' if target_recommended else 'outside'} the top {max(len(recommended_products), 1)} slots, "
                f"adding {recommendation_boost:+.0%} of visibility boost and {competitor_pressure:+.0%} of competitor pressure."
            ),
            (
                "Memory contributed "
                f"{memory_effect:+.0%}: regret {memory_breakdown['missed_hit_effect']:+.0%}, "
                f"crowd memory {memory_breakdown['population_effect']:+.0%}, and recent personal experience "
                f"{memory_breakdown['recent_experience_effect']:+.0%}."
            ),
            (
                f"The real-world segment model read this customer as {inferred_segment}, with a learned price sensitivity "
                f"hint of {behavior_sensitivity:.0%}."
            ),
            (
                f"Marketplace quality signals for the target were review {target_review_score:.0%}, brand trust {target_brand_trust_score:.0%}, "
                f"and overall quality {target_quality_score:.0%}."
            ),
            (
                f"Seasonality was {market_state.season_name.replace('_', ' ')}, with multiplier {market_state.seasonal_multiplier:.2f}, "
                f"payday {market_state.payday_effect:+.0%}, festival {market_state.festival_effect:+.0%}, "
                f"school {market_state.school_season_effect:+.0%}, and weather {market_state.weather_effect:+.0%}."
            ),
            (
                f"The product reached this customer mainly through {primary_channel}, adding channel effect {channel_effect:+.0%}, "
                f"brand loyalty {brand_loyalty_effect:+.0%}, and shipping effect {shipping_effect:+.0%}."
            ),
            (
                f"Shipping expectation was {target_shipping_days:.1f} days at ${target_shipping_cost:.2f}, with return risk {target_return_risk:.0%} "
                f"and cancellation risk {target_cancellation_risk:.0%}."
            ),
            (
                f"Effective price was ${effective_price:.2f}, which is {affordability_ratio:.0%} of budget and "
                f"{((effective_price - self.reference_price) / max(self.reference_price, 1.0)):+.0%} versus the "
                f"agent's reference price of ${self.reference_price:.2f}."
            ),
            (
                "Behavioral adjustments were "
                f"satisfaction {satisfaction_effect:+.0%}, social proof {trend_effect:+.0%}, "
                f"scarcity {scarcity_effect:+.0%}, reference-price {reference_effect:+.0%}, "
                f"persona fit {fit_bonus:+.0%}, brand confidence {brand_confidence_bonus:+.0%}, seasonality {seasonality_effect:+.0%}, category affinity {category_affinity_effect:+.0%}, "
                f"brand loyalty {brand_loyalty_effect:+.0%}, channel {channel_effect:+.0%}, "
                f"trust {trust_effect:+.0%}, reviews {review_effect:+.0%}, shipping {shipping_effect:+.0%}, "
                f"organic discovery {organic_discovery_effect:+.0%}, recommendation boost {recommendation_boost:+.0%}, "
                f"consideration {-consideration_penalty:+.0%}, "
                f"competitor pressure {-competitor_pressure:+.0%}, suspicious-pricing {-too_good_to_be_true_penalty:+.0%}, saturation {-saturation_penalty:+.0%}, price pressure {-price_penalty:+.0%}, "
                f"cooldown {-cooldown_penalty:+.0%}, and noise {noise:+.0%}."
            ),
            (
                f"Final confidence landed at {adjusted_probability:.0%}. The buy threshold was {buy_threshold:.0%} "
                f"and the leave threshold was {leave_threshold:.0%}, so the agent chose to {action}."
            ),
        ]
        if recommended_products:
            recommendation_line = "Top recommendations were " + ", ".join(
                f"{product.product_name} ({product.score:.0%})" for product in recommended_products[:3]
            ) + "."
            explanation_lines.insert(2, recommendation_line)
        if selected_competitor and selected_product_name:
            explanation_lines.append(
                f"The agent did not buy the main product and instead switched attention to {selected_product_name}."
            )
        if changed_mind and previous_action:
            explanation_lines.insert(
                1,
                f"Yesterday this agent was leaning to {previous_action}, but the blended signal changed enough to move it to {action}.",
            )

        self.last_action = action
        self.last_probability = adjusted_probability
        self.last_decision_explanation = DecisionExplanation(
            previous_action=previous_action,  # type: ignore[arg-type]
            changed_mind=changed_mind,
            change_score=round(adjusted_probability - synthetic_probability, 4),
            reason_summary=reason_summary,
            explanation_lines=explanation_lines,
            market_price=round(market_state.price, 2),
            discount=round(market_state.discount, 2),
            effective_price=round(effective_price, 2),
            affordability_ratio=round(affordability_ratio, 4),
            reference_price=round(self.reference_price, 2),
            social_proof=round(market_state.social_proof, 4),
            scarcity_index=round(market_state.scarcity_index, 4),
            context_key=market_state.context_key,
            season_name=market_state.season_name,
            seasonal_multiplier=round(market_state.seasonal_multiplier, 4),
            payday_effect=round(market_state.payday_effect, 4),
            festival_effect=round(market_state.festival_effect, 4),
            school_season_effect=round(market_state.school_season_effect, 4),
            weather_effect=round(market_state.weather_effect, 4),
            buy_threshold=round(buy_threshold, 4),
            leave_threshold=round(leave_threshold, 4),
            noise=round(noise, 4),
            missed_hit_effect=round(memory_breakdown["missed_hit_effect"], 4),
            population_effect=round(memory_breakdown["population_effect"], 4),
            recent_experience_effect=round(memory_breakdown["recent_experience_effect"], 4),
            satisfaction_effect=round(satisfaction_effect, 4),
            trend_effect=round(trend_effect, 4),
            scarcity_effect=round(scarcity_effect, 4),
            reference_effect=round(reference_effect, 4),
            fit_bonus=round(fit_bonus, 4),
            price_penalty=round(price_penalty, 4),
            cooldown_penalty=round(cooldown_penalty, 4),
            consideration_penalty=round(consideration_penalty, 4),
            seasonality_effect=round(seasonality_effect, 4),
            target_recommended=target_recommended,
            primary_channel=primary_channel,
            recommendation_rank=recommendation_rank,
            recommendation_boost=round(recommendation_boost, 4),
            competitor_pressure=round(competitor_pressure, 4),
            category_affinity_effect=round(category_affinity_effect, 4),
            brand_loyalty_effect=round(brand_loyalty_effect, 4),
            channel_effect=round(channel_effect, 4),
            trust_effect=round(trust_effect, 4),
            review_effect=round(review_effect, 4),
            shipping_effect=round(shipping_effect, 4),
            organic_discovery_effect=round(organic_discovery_effect, 4),
            switch_probability_hint=round(switch_probability_hint, 4),
            target_brand_name=target_brand_name,
            target_shipping_days=round(target_shipping_days, 2),
            target_shipping_cost=round(target_shipping_cost, 2),
            target_return_risk=round(target_return_risk, 4),
            target_cancellation_risk=round(target_cancellation_risk, 4),
            target_score=round(target_score, 4),
            target_quality_score=round(target_quality_score, 4),
            target_review_score=round(target_review_score, 4),
            target_brand_trust_score=round(target_brand_trust_score, 4),
            top_competitor_name=top_competitor_name,
            top_competitor_brand_name=top_competitor_brand_name,
            top_competitor_shipping_days=round(top_competitor_shipping_days, 2),
            top_competitor_shipping_cost=round(top_competitor_shipping_cost, 2),
            top_competitor_score=round(top_competitor_score, 4),
            top_competitor_quality_score=round(top_competitor_quality_score, 4),
            top_competitor_review_score=round(top_competitor_review_score, 4),
            top_competitor_brand_trust_score=round(top_competitor_brand_trust_score, 4),
            selected_product_name=selected_product_name or "",
            recommended_products=recommended_products,
        )
        return AgentDecision(
            agent_id=self.agent_id,
            action=action,
            base_probability=round(base_probability, 4),
            adjusted_probability=round(adjusted_probability, 4),
            memory_effect=round(memory_effect, 4),
            recommendation_boost=round(recommendation_boost, 4),
            competitor_pressure=round(competitor_pressure, 4),
            target_recommended=target_recommended,
            recommended_products=recommended_products,
            selected_product_id=selected_product_id,
            selected_product_name=selected_product_name,
            selected_product_category=selected_product_category,
            selected_competitor=selected_competitor,
            explanation=self.last_decision_explanation,
        )

    def apply_outcome(self, market_state: MarketState, decision: AgentDecision, market_hit: bool) -> None:
        reward = 0.0
        if decision.selected_competitor:
            reward = 0.1
            self.satisfaction = _clamp(self.satisfaction + 0.015, 0.05, 1.0)
            self.patience = _clamp(self.patience + 0.02, 0.05, 1.0)
            self.wait_streak = 0
            self.active = False
        elif decision.action == "buy":
            self.purchase_count += 1
            reward = 1.0 + (0.25 if market_hit else -0.08)
            self.satisfaction = _clamp(self.satisfaction + 0.09 + (0.06 if market_hit else -0.02), 0.05, 1.0)
            self.patience = _clamp(self.patience + 0.04, 0.05, 1.0)
            self.wait_streak = 0
            repurchase_rng = np.random.default_rng(sum(ord(character) for character in self.agent_id) + self.purchase_count)
            self.purchase_cooldown = sample_time_to_repurchase(market_state.repurchase_class, repurchase_rng)
            self.owns_product = True
            self.active = False
        elif decision.action == "leave":
            reward = -0.45
            self.satisfaction = _clamp(self.satisfaction - 0.07, 0.05, 1.0)
            self.patience = _clamp(self.patience - 0.08, 0.05, 1.0)
            self.wait_streak = 0
            self.active = False
        else:
            reward = -0.08
            self.patience = _clamp(self.patience - 0.04, 0.05, 1.0)
            self.wait_streak += 1
            max_wait_streak = 5 if market_state.durability_score >= 0.72 else 3
            if self.wait_streak >= max_wait_streak:
                self.active = False

        if market_hit and decision.action != "buy" and not decision.selected_competitor:
            self.regret_count += 1
            self.satisfaction = _clamp(self.satisfaction - 0.025, 0.05, 1.0)
            self.missed_hit_memory[market_state.context_key] = _clamp(
                self.missed_hit_memory.get(market_state.context_key, 0.0) + 1.0,
                -3.0,
                4.0,
            )
            reward -= 0.2
        elif decision.action == "buy" and market_hit:
            self.missed_hit_memory[market_state.context_key] = _clamp(
                self.missed_hit_memory.get(market_state.context_key, 0.0) - 0.2,
                -3.0,
                4.0,
            )

        self.memory.append(
            {
                "context_key": market_state.context_key,
                "action": decision.action,
                "reward": round(reward, 4),
                "market_hit": market_hit,
            }
        )
        if len(self.memory) > 18:
            self.memory = self.memory[-18:]

        self.reference_price = round(
            _clamp((self.reference_price * 0.92) + (market_state.effective_price * 0.08), 12.0, self.budget * 1.15),
            2,
        )

        for context_key in list(self.missed_hit_memory):
            self.missed_hit_memory[context_key] = round(self.missed_hit_memory[context_key] * 0.96, 4)
            if abs(self.missed_hit_memory[context_key]) < 0.02:
                del self.missed_hit_memory[context_key]

    def apply_post_purchase_issue(
        self,
        *,
        issue_type: str,
        context_key: str,
        brand_name: str = "",
        category: str = "",
        product_durability: float = 0.5,
    ) -> None:
        if issue_type == "cancellation":
            self.satisfaction = _clamp(self.satisfaction - 0.065, 0.05, 1.0)
            self.patience = _clamp(self.patience - 0.045, 0.05, 1.0)
            self.reinforce_brand_loyalty(brand_name, -0.07)
            self.reinforce_category_preference(category, -0.025)
        else:
            self.satisfaction = _clamp(self.satisfaction - 0.12, 0.05, 1.0)
            self.patience = _clamp(self.patience - 0.085, 0.05, 1.0)
            self.reinforce_brand_loyalty(brand_name, -0.13)
            self.reinforce_category_preference(category, -0.055)

        self.owns_product = False
        durable_cooldown = int(
            round((1 if issue_type == "cancellation" else 2) + (product_durability * (3 if issue_type == "cancellation" else 4)))
        )
        self.purchase_cooldown = max(self.purchase_cooldown, durable_cooldown)
        activation_satisfaction = 0.18 + (product_durability * (0.08 if issue_type == "cancellation" else 0.12))
        activation_patience = 0.15 + (product_durability * (0.06 if issue_type == "cancellation" else 0.1))
        self.active = self.satisfaction >= activation_satisfaction and self.patience >= activation_patience
        if product_durability >= 0.75 and issue_type == "return":
            self.active = False
        self.last_action = "wait" if self.active else "leave"
        self.memory.append(
            {
                "context_key": context_key,
                "action": issue_type,
                "reward": -0.42 if issue_type == "return" else -0.24,
                "market_hit": False,
            }
        )
        if len(self.memory) > 18:
            self.memory = self.memory[-18:]

    def snapshot(self, context_key: str) -> AgentSnapshot:
        return AgentSnapshot(
            agent_id=self.agent_id,
            customer_type=self.customer_type,
            budget=round(self.budget, 2),
            satisfaction=round(self.satisfaction, 3),
            patience=round(self.patience, 3),
            risk_aversion=round(self.risk_aversion, 3),
            deal_hunger=round(self.deal_hunger, 3),
            reference_price=round(self.reference_price, 2),
            active=self.active,
            owns_product=self.owns_product,
            last_action=self.last_action,  # type: ignore[arg-type]
            buy_probability=round(self.last_probability, 4),
            memory_score=round(self.memory_score(context_key), 4),
            missed_hit_count=self.regret_count,
            purchases=self.purchase_count,
            target_recommended=bool(self.last_decision_explanation.target_recommended) if self.last_decision_explanation else False,
            recommendation_boost=round(self.last_decision_explanation.recommendation_boost, 4) if self.last_decision_explanation else 0.0,
            selected_product_name=self.last_decision_explanation.selected_product_name if self.last_decision_explanation else None,
            recommended_products=list(self.last_decision_explanation.recommended_products) if self.last_decision_explanation else [],
            decision_explanation=self.last_decision_explanation,
        )

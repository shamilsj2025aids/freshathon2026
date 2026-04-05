from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

CustomerType = Literal[
    "deal_hunter",
    "careful_planner",
    "essentials_guardian",
    "quality_seeker",
    "brand_loyalist",
    "convenience_buyer",
    "trend_chaser",
    "aspirational_buyer",
]
ActionType = Literal["buy", "wait", "leave"]


@dataclass(slots=True)
class SimulationConfig:
    price: float
    discount: float
    days: int = 14
    agent_count: int = 180
    market_temperature: float = 0.62
    volatility: float = 0.08
    product_name: str = "Nebula Core"
    start_month: int = 3
    mode: Literal["skill_matched", "brutal"] = "brutal"
    project_description: str | None = None
    project_budget: float | str | None = None
    competition_intensity: float = 0.5
    price_elasticity_preset: Literal["low", "calibrated", "high"] = "calibrated"
    budget_constraint_enabled: bool = True
    traffic_channel_mix: float = 0.5
    repeat_run_count: int = 0
    seed_offset: int = 0
    record_learning: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class MarketState:
    day: int
    price: float
    discount: float
    social_proof: float
    scarcity_index: float
    momentum: float
    context_key: str
    season_name: str = "evergreen"
    seasonal_multiplier: float = 1.0
    payday_effect: float = 0.0
    festival_effect: float = 0.0
    school_season_effect: float = 0.0
    weather_effect: float = 0.0
    channel_mix: dict[str, float] = field(default_factory=dict)
    discovery_intensity: float = 0.4
    fresh_traffic_share: float = 0.2
    durability_score: float = 0.5
    consideration_friction: float = 0.0
    repurchase_class: str = "durable"
    traffic_type: str = "cold"
    price_elasticity_multiplier: float = 1.0
    adoption_rate: float = 0.0
    adoption_target_upper: float = 0.0
    market_temperature: float = 0.62
    volatility: float = 0.08

    @property
    def effective_price(self) -> float:
        return round(self.price * (1 - self.discount / 100), 2)


@dataclass(slots=True)
class RecommendedProduct:
    product_id: str
    product_name: str
    category: str
    source_dataset: str
    variant_tier: str
    brand_name: str
    effective_price: float
    discount: float
    score: float
    product_type: str = ""
    identity_source: str = ""
    shipping_days: float = 0.0
    shipping_cost: float = 0.0
    return_risk: float = 0.0
    cancellation_risk: float = 0.0
    popularity_score: float = 0.0
    collaborative_score: float = 0.0
    content_score: float = 0.0
    review_score: float = 0.0
    brand_trust_score: float = 0.0
    seller_reputation: float = 0.0
    shipping_score: float = 0.0
    quality_score: float = 0.0
    organic_discovery_score: float = 0.0
    selection_reason: str = ""


@dataclass(slots=True)
class RecommendationContext:
    target_product_id: str
    target_category: str
    target_recommended: bool
    target_product_type: str = ""
    primary_channel: str = "organic"
    target_rank: int | None = None
    recommendation_boost: float = 0.0
    competitor_pressure: float = 0.0
    category_affinity_effect: float = 0.0
    brand_loyalty_effect: float = 0.0
    channel_effect: float = 0.0
    trust_effect: float = 0.0
    review_effect: float = 0.0
    shipping_effect: float = 0.0
    organic_discovery_effect: float = 0.0
    switch_probability_hint: float = 0.0
    target_brand_name: str = ""
    target_shipping_days: float = 0.0
    target_shipping_cost: float = 0.0
    target_return_risk: float = 0.0
    target_cancellation_risk: float = 0.0
    target_score: float = 0.0
    target_quality_score: float = 0.0
    target_review_score: float = 0.0
    target_brand_trust_score: float = 0.0
    top_competitor_score: float = 0.0
    top_competitor_id: str | None = None
    top_competitor_name: str | None = None
    top_competitor_category: str | None = None
    top_competitor_product_type: str | None = None
    top_competitor_brand_name: str = ""
    top_competitor_shipping_days: float = 0.0
    top_competitor_shipping_cost: float = 0.0
    top_competitor_quality_score: float = 0.0
    top_competitor_review_score: float = 0.0
    top_competitor_brand_trust_score: float = 0.0
    top_competitor_selection_reason: str = ""
    recommended_products: list[RecommendedProduct] = field(default_factory=list)


@dataclass(slots=True)
class DecisionExplanation:
    previous_action: ActionType | None
    changed_mind: bool
    change_score: float
    reason_summary: str
    explanation_lines: list[str] = field(default_factory=list)
    market_price: float = 0.0
    discount: float = 0.0
    effective_price: float = 0.0
    affordability_ratio: float = 0.0
    reference_price: float = 0.0
    social_proof: float = 0.0
    scarcity_index: float = 0.0
    context_key: str = ""
    season_name: str = ""
    seasonal_multiplier: float = 1.0
    payday_effect: float = 0.0
    festival_effect: float = 0.0
    school_season_effect: float = 0.0
    weather_effect: float = 0.0
    buy_threshold: float = 0.0
    leave_threshold: float = 0.0
    noise: float = 0.0
    missed_hit_effect: float = 0.0
    population_effect: float = 0.0
    recent_experience_effect: float = 0.0
    satisfaction_effect: float = 0.0
    trend_effect: float = 0.0
    scarcity_effect: float = 0.0
    reference_effect: float = 0.0
    fit_bonus: float = 0.0
    price_penalty: float = 0.0
    cooldown_penalty: float = 0.0
    consideration_penalty: float = 0.0
    seasonality_effect: float = 0.0
    target_recommended: bool = False
    primary_channel: str = "organic"
    recommendation_rank: int | None = None
    recommendation_boost: float = 0.0
    competitor_pressure: float = 0.0
    category_affinity_effect: float = 0.0
    brand_loyalty_effect: float = 0.0
    channel_effect: float = 0.0
    trust_effect: float = 0.0
    review_effect: float = 0.0
    shipping_effect: float = 0.0
    organic_discovery_effect: float = 0.0
    switch_probability_hint: float = 0.0
    target_brand_name: str = ""
    target_shipping_days: float = 0.0
    target_shipping_cost: float = 0.0
    target_return_risk: float = 0.0
    target_cancellation_risk: float = 0.0
    target_score: float = 0.0
    target_quality_score: float = 0.0
    target_review_score: float = 0.0
    target_brand_trust_score: float = 0.0
    top_competitor_name: str = ""
    top_competitor_brand_name: str = ""
    top_competitor_shipping_days: float = 0.0
    top_competitor_shipping_cost: float = 0.0
    top_competitor_score: float = 0.0
    top_competitor_quality_score: float = 0.0
    top_competitor_review_score: float = 0.0
    top_competitor_brand_trust_score: float = 0.0
    selected_product_name: str = ""
    recommended_products: list[RecommendedProduct] = field(default_factory=list)


@dataclass(slots=True)
class AgentDecision:
    agent_id: str
    action: ActionType
    base_probability: float
    adjusted_probability: float
    memory_effect: float
    recommendation_boost: float = 0.0
    competitor_pressure: float = 0.0
    target_recommended: bool = False
    recommended_products: list[RecommendedProduct] = field(default_factory=list)
    selected_product_id: str | None = None
    selected_product_name: str | None = None
    selected_product_category: str | None = None
    selected_competitor: bool = False
    explanation: DecisionExplanation | None = None


@dataclass(slots=True)
class DailyMetrics:
    day: int
    buyers: int
    waiting: int
    leaving: int
    revenue: float
    gross_revenue: float
    refund_value: float
    conversion_rate: float
    active_conversion_rate: float
    average_satisfaction: float
    social_proof: float
    missed_hits: int
    active_agents: int = 0
    exposed_agents: int = 0
    returns: int = 0
    cancellations: int = 0
    dominant_channel: str = "organic"
    season_name: str = ""
    seasonal_multiplier: float = 1.0
    channel_mix: dict[str, float] = field(default_factory=dict)
    target_visibility_rate: float = 0.0
    average_recommendation_boost: float = 0.0
    competitor_purchases: int = 0
    recommendation_lift: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class AgentSnapshot:
    agent_id: str
    customer_type: CustomerType
    budget: float
    satisfaction: float
    patience: float
    risk_aversion: float
    deal_hunger: float
    reference_price: float
    active: bool
    owns_product: bool
    last_action: ActionType
    buy_probability: float
    memory_score: float
    missed_hit_count: int
    purchases: int
    target_recommended: bool = False
    recommendation_boost: float = 0.0
    selected_product_name: str | None = None
    recommended_products: list[RecommendedProduct] = field(default_factory=list)
    decision_explanation: DecisionExplanation | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class SimulationResult:
    run_id: str
    config: SimulationConfig
    total_buyers: int
    total_waiting: int
    total_leaving: int
    total_revenue: float
    conversion_rate: float
    daily_metrics: list[DailyMetrics] = field(default_factory=list)
    agent_snapshots: list[AgentSnapshot] = field(default_factory=list)
    model_metrics: dict[str, Any] = field(default_factory=dict)
    market_summary: dict[str, Any] = field(default_factory=dict)
    learning_summary: dict[str, Any] = field(default_factory=dict)
    mode_analysis: dict[str, Any] = field(default_factory=dict)
    competitor_analysis: dict[str, Any] = field(default_factory=dict)
    realism_validation: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "config": self.config.to_dict(),
            "summary": {
                "total_buyers": self.total_buyers,
                "total_waiting": self.total_waiting,
                "total_leaving": self.total_leaving,
                "total_revenue": round(self.total_revenue, 2),
                "conversion_rate": round(self.conversion_rate, 4),
            },
            "daily_metrics": [metric.to_dict() for metric in self.daily_metrics],
            "agent_snapshots": [snapshot.to_dict() for snapshot in self.agent_snapshots],
            "model_metrics": self.model_metrics,
            "market_summary": self.market_summary,
            "learning_summary": self.learning_summary,
            "mode_analysis": self.mode_analysis,
            "competitor_analysis": self.competitor_analysis,
            "realism_validation": self.realism_validation,
        }

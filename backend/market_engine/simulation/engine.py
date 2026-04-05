from __future__ import annotations

from dataclasses import replace
import uuid

import numpy as np
import pandas as pd

from app.core.config import get_settings
from market_engine.agents.agent import CustomerAgent
from market_engine.customer_types import ARCHETYPE_DISTRIBUTION, CUSTOMER_ARCHETYPES, normalize_customer_family
from market_engine.comparison.engine import ComparisonModeAnalyzer
from market_engine.competitor_intelligence.engine import CompetitorIntelligenceEngine
from market_engine.influencer.engine import InfluencerRecommendationEngine
from market_engine.learning.manager import AdaptiveLearningManager
from market_engine.models.base_features import FEATURE_COLUMNS, build_base_feature_row
from market_engine.models.base_features import normalize_product_category
from market_engine.models.model_store import get_model_metrics, load_model_bundle
from market_engine.recommendation.engine import TARGET_PRODUCT_ID, MarketRecommendationEngine
from market_engine.simulation.environment import MarketEnvironment
from market_engine.simulation.schemas import DailyMetrics, SimulationConfig, SimulationResult
from market_engine.validation.realism import RealismSanityTests, scenario_bounds_for


class AgenticMarketSimulationEngine:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.learning_manager = AdaptiveLearningManager()
        self.comparison_analyzer = ComparisonModeAnalyzer()
        self.competitor_intelligence = CompetitorIntelligenceEngine()
        self.realism_tests = RealismSanityTests()

    def _create_agents(self, agent_count: int, rng: np.random.Generator) -> list[CustomerAgent]:
        customer_types = rng.choice(
            CUSTOMER_ARCHETYPES,
            size=agent_count,
            p=[ARCHETYPE_DISTRIBUTION[customer_type] for customer_type in CUSTOMER_ARCHETYPES],
        )
        agents: list[CustomerAgent] = []
        for index, customer_type in enumerate(customer_types, start=1):
            agents.append(
                CustomerAgent.random(
                    agent_id=f"agent-{index:03d}",
                    customer_type=customer_type,  # type: ignore[arg-type]
                    rng=rng,
                    population_memory=self.learning_manager.get_population_memory(
                        normalize_customer_family(str(customer_type))
                    ),
                )
            )
        return agents

    def _build_feedback_row(
        self,
        *,
        config: SimulationConfig,
        market_hit: bool,
        market_state,
        agent: CustomerAgent,
        decision,
        recommendation_context,
        pre_satisfaction: float,
    ) -> dict[str, object]:
        effective_price = market_state.effective_price
        affordability_ratio = effective_price / max(agent.budget, 1.0)
        affordable = affordability_ratio <= 1.05

        if decision.action == "buy":
            target = 1
            reason = "observed_purchase"
            sample_weight = 1.45 if market_hit else 1.1
        elif market_hit and affordable:
            target = 1
            reason = "missed_hit_correction"
            sample_weight = 2.4
        elif decision.action == "leave" and affordable:
            target = 0
            reason = "affordable_rejection"
            sample_weight = 1.4
        else:
            target = 0
            reason = "observed_non_purchase"
            sample_weight = 1.0

        feature_row = build_base_feature_row(
            price=market_state.price,
            discount=market_state.discount,
            customer_type=agent.customer_type,
            budget=agent.budget,
            reference_price=agent.reference_price,
            product_name=f"{config.product_name} {config.project_description or ''}".strip(),
            product_category=str(recommendation_context.target_category) if recommendation_context else None,
            review_score=float(recommendation_context.target_review_score) if recommendation_context else None,
            brand_trust_score=float(recommendation_context.target_brand_trust_score) if recommendation_context else None,
            shipping_days=float(recommendation_context.target_shipping_days) if recommendation_context else None,
            shipping_cost=float(recommendation_context.target_shipping_cost) if recommendation_context else None,
            social_proof=market_state.social_proof,
            scarcity_index=market_state.scarcity_index,
            seasonal_multiplier=market_state.seasonal_multiplier,
            consideration_friction=market_state.consideration_friction,
            purchase_count=agent.purchase_count,
            satisfaction=pre_satisfaction,
            deal_hunger=agent.deal_hunger,
            price_sensitivity=agent.price_sensitivity,
            context_key=market_state.context_key,
        )

        return {
            **feature_row,
            "product_name": config.product_name,
            "day": market_state.day,
            "context_key": market_state.context_key,
            "budget": round(agent.budget, 2),
            "reference_price": round(agent.reference_price, 2),
            "buy": target,
            "sample_weight": round(sample_weight, 3),
            "action": decision.action,
            "market_hit": market_hit,
            "base_probability": decision.base_probability,
            "adjusted_probability": decision.adjusted_probability,
            "purchase_count": float(agent.purchase_count),
            "pre_satisfaction": round(pre_satisfaction, 4),
            "post_satisfaction": round(agent.satisfaction, 4),
            "learning_reason": reason,
        }

    def _select_daily_market_agents(
        self,
        *,
        active_agents: list[CustomerAgent],
        state,
        rng: np.random.Generator,
    ) -> list[CustomerAgent]:
        if not active_agents:
            return []
        exposure_target = int(
            round(
                len(active_agents)
                * state.discovery_intensity
                * (0.84 if state.traffic_type == "cold" else 0.92 if state.traffic_type == "warm" else 1.0)
            )
        )
        exposure_target = max(1, min(len(active_agents), exposure_target))
        weights = np.array([agent.exposure_weight(state) for agent in active_agents], dtype=float)
        weights += state.fresh_traffic_share * np.array(
            [1 + min(agent.days_since_last_exposure, 5) * 0.12 for agent in active_agents],
            dtype=float,
        )
        weights = np.clip(weights, 1e-6, None)
        probabilities = weights / weights.sum()
        selected_indices = np.sort(
            rng.choice(len(active_agents), size=exposure_target, replace=False, p=probabilities)
        )
        exposed_agents = [active_agents[int(index)] for index in selected_indices]
        for agent in exposed_agents:
            agent.register_exposure()
        return exposed_agents

    def _queue_post_purchase_event(
        self,
        *,
        config: SimulationConfig,
        day: int,
        state,
        agent: CustomerAgent,
        decision,
        recommendation_context,
        rng: np.random.Generator,
    ) -> dict[str, object] | None:
        if decision.action != "buy" or recommendation_context is None:
            return None

        amount = float(state.effective_price)
        shipping_days = max(1, int(round(float(recommendation_context.target_shipping_days) or 3)))
        shipping_cost = float(recommendation_context.target_shipping_cost or 0.0)
        cancel_probability = float(
            np.clip(
                0.01
                + float(recommendation_context.target_cancellation_risk) * 0.75
                + max(0.0, shipping_days - 3) * 0.01
                + max(0.0, (shipping_cost / max(amount, 1.0)) - 0.09) * 0.08
                - max(0.0, float(recommendation_context.brand_loyalty_effect)) * 0.25
                - max(0.0, float(recommendation_context.trust_effect)) * 0.2,
                0.0,
                0.12,
            )
        )
        if rng.random() < cancel_probability and day < config.days:
            return {
                "resolve_day": min(config.days, day + 1),
                "event_type": "cancellation",
                "amount": amount,
                "agent_id": agent.agent_id,
                "brand_name": str(recommendation_context.target_brand_name),
                "category": str(recommendation_context.target_category),
                "context_key": state.context_key,
                "product_durability": float(state.durability_score),
            }

        return_probability = float(
            np.clip(
                0.015
                + float(recommendation_context.target_return_risk) * 0.82
                + max(0.0, shipping_days - 4) * 0.012
                + max(0.0, (shipping_cost / max(amount, 1.0)) - 0.1) * 0.06
                - max(0.0, float(recommendation_context.review_effect)) * 0.25
                - max(0.0, float(recommendation_context.trust_effect)) * 0.25
                - max(0.0, float(recommendation_context.brand_loyalty_effect)) * 0.2,
                0.0,
                0.18,
            )
        )
        if rng.random() < return_probability and day < config.days:
            return {
                "resolve_day": min(config.days, day + min(shipping_days + 1, 4)),
                "event_type": "return",
                "amount": round(amount * 0.92, 2),
                "agent_id": agent.agent_id,
                "brand_name": str(recommendation_context.target_brand_name),
                "category": str(recommendation_context.target_category),
                "context_key": state.context_key,
                "product_durability": float(state.durability_score),
            }

        return None

    def _resolve_post_purchase_events(
        self,
        *,
        day: int,
        pending_orders: list[dict[str, object]],
        agents_by_id: dict[str, CustomerAgent],
    ) -> tuple[dict[str, float | int], list[dict[str, object]]]:
        resolved = {
            "refund_value": 0.0,
            "returns": 0,
            "cancellations": 0,
        }
        remaining: list[dict[str, object]] = []
        for order in pending_orders:
            resolve_day = int(order.get("resolve_day", 0))
            if resolve_day != day:
                remaining.append(order)
                continue
            event_type = str(order.get("event_type", "return"))
            amount = float(order.get("amount", 0.0))
            agent_id = str(order.get("agent_id", ""))
            agent = agents_by_id.get(agent_id)
            if event_type == "cancellation":
                resolved["cancellations"] = int(resolved["cancellations"]) + 1
            else:
                resolved["returns"] = int(resolved["returns"]) + 1
            resolved["refund_value"] = round(float(resolved["refund_value"]) + amount, 2)
            if agent:
                agent.apply_post_purchase_issue(
                    issue_type=event_type,
                    context_key=str(order.get("context_key", "")),
                    brand_name=str(order.get("brand_name", "")),
                    category=str(order.get("category", "")),
                    product_durability=float(order.get("product_durability", 0.5)),
                )
        return resolved, remaining

    def run_simulation(self, config: SimulationConfig) -> SimulationResult:
        model_bundle = load_model_bundle()
        model = model_bundle["model"]
        feature_columns = model_bundle.get("feature_columns", FEATURE_COLUMNS)
        behavior_layer = model_bundle.get("behavior_layer")
        recommendation_engine = MarketRecommendationEngine(
            model_bundle.get("recommendation_knowledge"),
            config,
            rng=np.random.default_rng(
                self.settings.simulation_random_seed
                + int(config.price * 17)
                + config.agent_count
                + (config.seed_offset * 9973)
            ),
        )
        influencer_engine = InfluencerRecommendationEngine()
        rng_seed = self.settings.simulation_random_seed + int(config.price * 10) + config.agent_count + (config.seed_offset * 7919)
        rng = np.random.default_rng(rng_seed)
        agents = self._create_agents(config.agent_count, rng)
        agents_by_id = {agent.agent_id: agent for agent in agents}
        recommendation_engine.prepare_agents(agents)
        environment = MarketEnvironment(config, rng)

        daily_metrics: list[DailyMetrics] = []
        feedback_rows: list[dict[str, object]] = []
        last_context_key = "price:b0|discount:b0|hype:b0"
        pending_orders: list[dict[str, object]] = []
        total_returns = 0
        total_cancellations = 0
        total_refunds = 0.0
        final_traffic_type = "cold"
        target_category_hint: str | None = None

        for day in range(1, config.days + 1):
            for agent in agents:
                agent.advance_day()

            previous_day = daily_metrics[-1] if daily_metrics else None
            state = environment.build_state(day, previous_day)
            inferred_category = normalize_product_category(
                product_name=f"{config.product_name} {config.project_description or ''}".strip(),
                raw_category=target_category_hint,
            )
            current_adoption = len([agent for agent in agents if agent.purchase_count > 0]) / max(config.agent_count, 1)
            _, adoption_target_upper, _ = scenario_bounds_for(
                inferred_category,
                state.traffic_type,
                state.effective_price,
            )
            state.adoption_rate = round(current_adoption, 4)
            state.adoption_target_upper = float(adoption_target_upper)
            last_context_key = state.context_key
            resolved_events, pending_orders = self._resolve_post_purchase_events(
                day=day,
                pending_orders=pending_orders,
                agents_by_id=agents_by_id,
            )
            day_refund_value = float(resolved_events["refund_value"])
            day_returns = int(resolved_events["returns"])
            day_cancellations = int(resolved_events["cancellations"])
            total_returns += day_returns
            total_cancellations += day_cancellations
            total_refunds = round(total_refunds + day_refund_value, 2)

            active_agents = [agent for agent in agents if agent.active]
            exposed_agents = self._select_daily_market_agents(active_agents=active_agents, state=state, rng=rng)
            if not active_agents:
                daily_metrics.append(
                    DailyMetrics(
                        day=day,
                        buyers=0,
                        waiting=0,
                        leaving=0,
                        revenue=round(-day_refund_value, 2),
                        gross_revenue=0.0,
                        refund_value=round(day_refund_value, 2),
                        conversion_rate=0.0,
                        active_conversion_rate=0.0,
                        average_satisfaction=round(float(np.mean([agent.satisfaction for agent in agents])), 4),
                        social_proof=round(state.social_proof, 4),
                        missed_hits=sum(agent.regret_count for agent in agents),
                        active_agents=0,
                        exposed_agents=0,
                        returns=day_returns,
                        cancellations=day_cancellations,
                        dominant_channel=max(state.channel_mix, key=state.channel_mix.get) if state.channel_mix else "organic",
                        season_name=state.season_name,
                        seasonal_multiplier=round(state.seasonal_multiplier, 4),
                        channel_mix=state.channel_mix,
                        target_visibility_rate=0.0,
                        average_recommendation_boost=0.0,
                        competitor_purchases=0,
                        recommendation_lift=0.0,
                    )
                )
                continue
            if not exposed_agents:
                daily_metrics.append(
                    DailyMetrics(
                        day=day,
                        buyers=0,
                        waiting=0,
                        leaving=0,
                        revenue=round(-day_refund_value, 2),
                        gross_revenue=0.0,
                        refund_value=round(day_refund_value, 2),
                        conversion_rate=0.0,
                        active_conversion_rate=0.0,
                        average_satisfaction=round(float(np.mean([agent.satisfaction for agent in agents])), 4),
                        social_proof=round(state.social_proof, 4),
                        missed_hits=sum(agent.regret_count for agent in agents),
                        active_agents=len(active_agents),
                        exposed_agents=0,
                        returns=day_returns,
                        cancellations=day_cancellations,
                        dominant_channel=max(state.channel_mix, key=state.channel_mix.get) if state.channel_mix else "organic",
                        season_name=state.season_name,
                        seasonal_multiplier=round(state.seasonal_multiplier, 4),
                        channel_mix=state.channel_mix,
                        target_visibility_rate=0.0,
                        average_recommendation_boost=0.0,
                        competitor_purchases=0,
                        recommendation_lift=0.0,
                    )
                )
                continue

            recommendation_batch = recommendation_engine.recommend(exposed_agents, state)
            agent_rows = pd.DataFrame([agent.decision_feature_row() for agent in exposed_agents])
            sample_context = next(iter(recommendation_batch.contexts.values()), None)
            if sample_context:
                target_category_hint = str(sample_context.target_category)
            final_traffic_type = state.traffic_type
            synthetic_features = pd.DataFrame(
                [
                    build_base_feature_row(
                        price=state.price,
                        discount=state.discount,
                        customer_type=agent.customer_type,
                        budget=agent.budget,
                        reference_price=agent.reference_price,
                        product_name=f"{config.product_name} {config.project_description or ''}".strip(),
                        product_category=str(recommendation_batch.contexts.get(agent.agent_id).target_category)
                        if recommendation_batch.contexts.get(agent.agent_id)
                        else None,
                        review_score=float(recommendation_batch.contexts.get(agent.agent_id).target_review_score)
                        if recommendation_batch.contexts.get(agent.agent_id)
                        else None,
                        brand_trust_score=float(recommendation_batch.contexts.get(agent.agent_id).target_brand_trust_score)
                        if recommendation_batch.contexts.get(agent.agent_id)
                        else None,
                        shipping_days=float(recommendation_batch.contexts.get(agent.agent_id).target_shipping_days)
                        if recommendation_batch.contexts.get(agent.agent_id)
                        else None,
                        shipping_cost=float(recommendation_batch.contexts.get(agent.agent_id).target_shipping_cost)
                        if recommendation_batch.contexts.get(agent.agent_id)
                        else None,
                        social_proof=state.social_proof,
                        scarcity_index=state.scarcity_index,
                        seasonal_multiplier=state.seasonal_multiplier,
                        consideration_friction=state.consideration_friction,
                        purchase_count=agent.purchase_count,
                        satisfaction=agent.satisfaction,
                        deal_hunger=agent.deal_hunger,
                        price_sensitivity=agent.price_sensitivity,
                        context_key=state.context_key,
                    )
                    for agent in exposed_agents
                ]
            )
            synthetic_probabilities = model.predict_proba(synthetic_features[feature_columns])[:, 1]

            product_context = {
                "price": state.price,
                "discount": state.discount,
                "effective_price": state.effective_price,
                "social_proof": state.social_proof,
                "scarcity_index": state.scarcity_index,
                "product_name": config.product_name,
                "project_description": config.project_description,
                "product_category": str(sample_context.target_category) if sample_context else None,
                "traffic_type": state.traffic_type,
            }
            if behavior_layer:
                behavior_signals = behavior_layer.batch_predict(agent_rows, product_context)
            else:
                behavior_signals = pd.DataFrame(
                    {
                        "inferred_segment": agent_rows["customer_type"].astype(str).map(normalize_customer_family),
                        "behavior_probability": synthetic_probabilities,
                        "price_sensitivity": agent_rows["price_sensitivity"].astype(float),
                        "calibration_adjustment": np.zeros(len(exposed_agents), dtype=float),
                    }
                )

            decisions = []
            for index, agent in enumerate(exposed_agents):
                signal = behavior_signals.iloc[index]
                decisions.append(
                    agent.decide_with_signals(
                        state,
                        rng,
                        synthetic_probability=float(synthetic_probabilities[index]),
                        behavior_probability=float(signal["behavior_probability"]),
                        behavior_sensitivity=float(signal["price_sensitivity"]),
                        inferred_segment=str(signal["inferred_segment"]),
                        calibration_adjustment=float(signal["calibration_adjustment"]),
                        recommendation_context=recommendation_batch.contexts.get(agent.agent_id),
                    )
                )
            buyers = sum(1 for decision in decisions if decision.action == "buy")
            waiting = sum(1 for decision in decisions if decision.action == "wait")
            leaving = sum(1 for decision in decisions if decision.action == "leave")
            gross_revenue = round(buyers * state.effective_price, 2)
            revenue = round(gross_revenue - day_refund_value, 2)
            conversion_rate = round(buyers / config.agent_count, 4)
            active_conversion_rate = round(buyers / max(len(exposed_agents), 1), 4)
            market_hit = bool(
                conversion_rate >= max(0.14, 0.05 + (state.social_proof * 0.14))
                or (
                    buyers >= max(4, int(len(exposed_agents) * 0.12))
                    and active_conversion_rate >= max(0.34, 0.2 + (state.social_proof * 0.18))
                )
            )
            recommendation_metrics = recommendation_engine.record_outcomes(exposed_agents, decisions, recommendation_batch)

            for agent, decision in zip(exposed_agents, decisions):
                pre_satisfaction = agent.satisfaction
                agent.apply_outcome(state, decision, market_hit)
                queued_event = self._queue_post_purchase_event(
                    config=config,
                    day=day,
                    state=state,
                    agent=agent,
                    decision=decision,
                    recommendation_context=recommendation_batch.contexts.get(agent.agent_id),
                    rng=rng,
                )
                if queued_event:
                    pending_orders.append(queued_event)
                feedback_rows.append(
                    self._build_feedback_row(
                        config=config,
                        market_hit=market_hit,
                        market_state=state,
                        agent=agent,
                        decision=decision,
                        recommendation_context=recommendation_batch.contexts.get(agent.agent_id),
                        pre_satisfaction=pre_satisfaction,
                    )
                )

            average_satisfaction = round(
                float(np.mean([agent.satisfaction for agent in agents])),
                4,
            )
            missed_hits = sum(agent.regret_count for agent in agents)
            daily_metrics.append(
                DailyMetrics(
                    day=day,
                    buyers=buyers,
                    waiting=waiting,
                    leaving=leaving,
                    revenue=revenue,
                    gross_revenue=gross_revenue,
                    refund_value=round(day_refund_value, 2),
                    conversion_rate=conversion_rate,
                    active_conversion_rate=active_conversion_rate,
                    average_satisfaction=average_satisfaction,
                    social_proof=round(state.social_proof, 4),
                    missed_hits=missed_hits,
                    active_agents=len(active_agents),
                    exposed_agents=len(exposed_agents),
                    returns=day_returns,
                    cancellations=day_cancellations,
                    dominant_channel=str(recommendation_metrics["dominant_channel"]),
                    season_name=state.season_name,
                    seasonal_multiplier=round(state.seasonal_multiplier, 4),
                    channel_mix=dict(state.channel_mix),
                    target_visibility_rate=float(recommendation_metrics["target_visibility_rate"]),
                    average_recommendation_boost=float(recommendation_metrics["average_recommendation_boost"]),
                    competitor_purchases=int(recommendation_metrics["competitor_purchases"]),
                    recommendation_lift=float(recommendation_metrics["recommendation_lift"]),
                )
            )

        unique_buyers = len([agent for agent in agents if agent.purchase_count > 0])
        total_revenue = round(sum(metric.revenue for metric in daily_metrics), 2)
        snapshots = sorted(
            (agent.snapshot(last_context_key) for agent in agents),
            key=lambda snapshot: (
                snapshot.purchases,
                snapshot.missed_hit_count,
                snapshot.buy_probability,
                snapshot.satisfaction,
            ),
            reverse=True,
        )[:18]
        model_metrics = model_bundle.get("metrics", {})

        market_summary = {
            "product_name": config.product_name,
            "unique_buyers": unique_buyers,
            "market_hit_days": sum(1 for metric in daily_metrics if metric.conversion_rate >= 0.18),
            "average_final_satisfaction": round(
                float(np.mean([agent.satisfaction for agent in agents])),
                4,
            ),
            "repeat_buyers": len([agent for agent in agents if agent.purchase_count > 1]),
            "gross_revenue": round(sum(metric.gross_revenue for metric in daily_metrics), 2),
            "refund_value": round(total_refunds, 2),
            "returns": total_returns,
            "cancellations": total_cancellations,
            "average_active_conversion_rate": round(
                float(np.mean([metric.active_conversion_rate for metric in daily_metrics])) if daily_metrics else 0.0,
                4,
            ),
            "average_daily_active_agents": round(
                float(np.mean([metric.active_agents for metric in daily_metrics])) if daily_metrics else 0.0,
                2,
            ),
            "average_daily_exposed_agents": round(
                float(np.mean([metric.exposed_agents for metric in daily_metrics])) if daily_metrics else 0.0,
                2,
            ),
            "average_discovery_intensity": round(
                float(np.mean([metric.exposed_agents / max(metric.active_agents, 1) for metric in daily_metrics if metric.active_agents])) if daily_metrics else 0.0,
                4,
            ),
            "product_durability": round(float(environment.product_profile["durability_score"]), 4),
            "dominant_season": max((metric.season_name for metric in daily_metrics), key=lambda season: sum(1 for metric in daily_metrics if metric.season_name == season), default="evergreen"),
            "seasonal_run_peak": round(max((metric.seasonal_multiplier for metric in daily_metrics), default=1.0), 4),
            "trained_on_rows": model_metrics.get("dataset_rows"),
        }
        if behavior_layer and getattr(behavior_layer, "enabled", False):
            market_summary["calibrated_demand_estimate"] = round(
                float(
                    behavior_layer.estimate_demand(
                        {
                            "price": config.price,
                            "discount": config.discount,
                            "effective_price": config.price * (1 - config.discount / 100),
                        }
                    )
                ),
                4,
            )
            market_summary["behavior_sources"] = behavior_layer.available_sources
        recommendation_summary = recommendation_engine.summary()
        market_summary.update(recommendation_summary)
        target_rows = recommendation_engine.product_pool.loc[
            recommendation_engine.product_pool["product_id"].astype(str) == TARGET_PRODUCT_ID
        ]
        target_product = (
            target_rows.iloc[0].to_dict()
            if not target_rows.empty
            else {
                "category": normalize_product_category(
                    product_name=f"{config.product_name} {config.project_description or ''}".strip(),
                    raw_category=config.project_description,
                ),
                "semantic_category": "general",
                "variant_tier": "core",
                "brand_name": config.product_name,
                "quality_score": 0.58,
            }
        )
        market_summary.update(
            influencer_engine.suggest(
                config=config,
                agents=agents,
                daily_metrics=daily_metrics,
                target_product=target_product,
                channel_performance=recommendation_summary.get("channel_performance"),
            )
        )
        if config.record_learning:
            learning_summary = self.learning_manager.assimilate_feedback(feedback_rows).to_dict()
            if learning_summary.get("retrained"):
                model_metrics = get_model_metrics()
                market_summary["trained_on_rows"] = model_metrics.get("dataset_rows")
        else:
            learning_summary = {
                "rows_processed": len(feedback_rows),
                "retrained": False,
                "skipped": True,
                "reason": "repeat_run_probe",
            }
        mode_analysis = self.comparison_analyzer.analyze(
            config=config,
            result_summary={
                "conversion_rate": round(unique_buyers / config.agent_count, 4),
                "total_buyers": sum(metric.buyers for metric in daily_metrics),
                "total_revenue": total_revenue,
            },
            market_summary=market_summary,
            target_product=target_product,
            product_pool=recommendation_engine.product_pool,
        )
        competitor_analysis = self.competitor_intelligence.analyze(
            config=config,
            result_summary={
                "conversion_rate": round(unique_buyers / config.agent_count, 4),
                "total_buyers": sum(metric.buyers for metric in daily_metrics),
                "total_revenue": total_revenue,
            },
            market_summary=market_summary,
            mode_analysis=mode_analysis,
            target_product=target_product,
            product_pool=recommendation_engine.product_pool,
            product_stats=recommendation_engine.product_stats.reset_index(names="product_id"),
        )
        competitor_market_share_denominator = max(
            sum(metric.buyers for metric in daily_metrics) + recommendation_summary.get("competitor_purchases", 0),
            1,
        )
        realism_inputs = {
            "overall_conversion_rate": unique_buyers / config.agent_count,
            "agent_count": config.agent_count,
            "premium_durable_conversion_10d": unique_buyers / config.agent_count
            if config.days <= 10 and environment.product_profile["durability_score"] >= 0.75 and config.price >= 200
            else 0.0,
            "main_catalog_market_share": round(
                sum(metric.buyers for metric in daily_metrics) / competitor_market_share_denominator,
                4,
            ),
            "product_name": config.product_name,
            "unique_buyers": int(unique_buyers),
            "category": normalize_product_category(
                product_name=f"{config.product_name} {config.project_description or ''}".strip(),
                raw_category=target_category_hint,
            ),
            "price": float(config.price),
            "effective_price": float(config.price * (1 - config.discount / 100)),
            "days": int(config.days),
            "traffic_type": final_traffic_type,
            "recommendation_lift": float(market_summary.get("recommendation_lift", 0.0)),
            "returns_plus_cancels_rate": round((total_returns + total_cancellations) / max(unique_buyers, 1), 4),
        }
        if config.repeat_run_count > 0 and config.record_learning:
            repeat_runs: list[dict[str, float]] = []
            for offset in range(1, config.repeat_run_count + 1):
                repeat_result = self.run_simulation(
                    replace(
                        config,
                        repeat_run_count=0,
                        seed_offset=config.seed_offset + offset,
                        record_learning=False,
                    )
                )
                repeat_runs.append(
                    {
                        "overall_conversion_rate": float(repeat_result.conversion_rate),
                        "returns_plus_cancels_rate": float(
                            (
                                repeat_result.market_summary.get("returns", 0)
                                + repeat_result.market_summary.get("cancellations", 0)
                            )
                            / max(repeat_result.market_summary.get("unique_buyers", 0), 1)
                        ),
                    }
                )
            realism_inputs["repeat_runs"] = repeat_runs
        realism_validation = self.realism_tests.run_all(realism_inputs)

        return SimulationResult(
            run_id=str(uuid.uuid4()),
            config=config,
            total_buyers=sum(metric.buyers for metric in daily_metrics),
            total_waiting=sum(metric.waiting for metric in daily_metrics),
            total_leaving=sum(metric.leaving for metric in daily_metrics),
            total_revenue=total_revenue,
            conversion_rate=round(unique_buyers / config.agent_count, 4),
            daily_metrics=daily_metrics,
            agent_snapshots=snapshots,
            model_metrics=model_metrics,
            market_summary=market_summary,
            learning_summary=learning_summary,
            mode_analysis=mode_analysis,
            competitor_analysis=competitor_analysis,
            realism_validation=realism_validation,
        )

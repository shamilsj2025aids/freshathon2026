from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from market_engine.competitor_intelligence.memory import load_memory_store, update_memory_store
from market_engine.recommendation.engine import TARGET_PRODUCT_ID
from market_engine.simulation.schemas import SimulationConfig


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except (TypeError, ValueError):
        return default


def _humanize_competition_level(level: str | None) -> str:
    normalized = str(level or "").strip().lower()
    if normalized in {"contained", "low"}:
        return "low"
    if normalized in {"moderate", "medium"}:
        return "medium"
    if normalized in {"high", "extreme"}:
        return "high"
    return "medium"


class CompetitorIntelligenceEngine:
    def analyze(
        self,
        *,
        config: SimulationConfig,
        result_summary: dict[str, Any],
        market_summary: dict[str, Any],
        mode_analysis: dict[str, Any] | None,
        target_product: dict[str, Any],
        product_pool: pd.DataFrame,
        product_stats: pd.DataFrame,
    ) -> dict[str, Any]:
        frame = self._build_market_frame(product_pool=product_pool, product_stats=product_stats)
        memory_store = load_memory_store()
        if frame.empty:
            return {
                "mode_used": "competitor_mistake_analysis",
                "identified_mistakes": [],
                "success_probability": {
                    "current": round(_clip(_safe_float((mode_analysis or {}).get("success_probability"), _safe_float(result_summary.get("conversion_rate"), 0.0)), 0.0, 0.99), 4),
                    "potential_after_fix": round(_clip(_safe_float((mode_analysis or {}).get("success_probability"), _safe_float(result_summary.get("conversion_rate"), 0.0)), 0.0, 0.99), 4),
                },
                "competition_level": _humanize_competition_level((mode_analysis or {}).get("competition_level")),
                "insights": {
                    "patterns": [],
                    "opportunities": [],
                    "warnings": ["insufficient data"],
                },
                "recommended_actions": ["insufficient data"],
                "confidence_score": 18,
            }

        success_probability_current = _clip(
            _safe_float(
                (mode_analysis or {}).get("success_probability"),
                _safe_float(result_summary.get("conversion_rate"), 0.0),
            ),
            0.0,
            0.99,
        )
        competition_level = _humanize_competition_level((mode_analysis or {}).get("competition_level"))
        demand_score = _clip(
            _safe_float(
                market_summary.get("calibrated_demand_estimate"),
                _safe_float(
                    market_summary.get("average_active_conversion_rate"),
                    _safe_float(result_summary.get("conversion_rate"), 0.0),
                ),
            ),
            0.0,
            0.99,
        )

        ranking_frame = frame.sort_values(
            ["purchases", "recommendations", "quality_score", "organic_discovery_score"],
            ascending=False,
        ).reset_index(drop=True)
        ranking_frame["ranking_position"] = ranking_frame.index + 1
        target_rows = ranking_frame.loc[ranking_frame["product_id"].astype(str) == TARGET_PRODUCT_ID]
        ranking_position = int(target_rows.iloc[0]["ranking_position"]) if not target_rows.empty else int(ranking_frame.shape[0] + 1)
        target_row = frame.loc[frame["product_id"].astype(str) == TARGET_PRODUCT_ID]
        target = target_row.iloc[0].to_dict() if not target_row.empty else {}
        competitor_rows = ranking_frame.loc[ranking_frame["product_id"].astype(str) != TARGET_PRODUCT_ID].copy()

        dominant_segment = str((mode_analysis or {}).get("target_segment") or self._dominant_segment(target_product))
        failure_logs = self._build_failure_logs(frame=competitor_rows)

        candidates = [
            self._detect_pricing_mistake(
                competitors=competitor_rows,
                target=target,
                success_probability_current=success_probability_current,
                competition_level=competition_level,
            ),
            self._detect_positioning_mistake(
                competitors=competitor_rows,
                target=target,
                demand_score=demand_score,
            ),
            self._detect_audience_mismatch(
                competitors=competitor_rows,
                dominant_segment=dominant_segment,
                ranking_position=ranking_position,
            ),
            self._detect_low_engagement_pattern(
                competitors=competitor_rows,
                target=target,
            ),
        ]
        identified = [candidate for candidate in candidates if candidate]
        identified.sort(
            key=lambda item: (
                float(item.get("success_probability_delta", 0.0)),
                float(item.get("severity_score", 0.0)),
            ),
            reverse=True,
        )
        identified = identified[:3]
        memory_store_after = update_memory_store(identified) if identified else memory_store

        success_lift = sum(float(item.get("success_probability_delta", 0.0)) for item in identified)
        potential_after_fix = _clip(success_probability_current + (success_lift * 0.82), success_probability_current, 0.99)

        repeated_patterns = [
            details
            for details in memory_store_after.get("patterns", {}).values()
            if _safe_int(details.get("count"), 0) >= 2
        ]
        repeated_patterns.sort(key=lambda item: _safe_int(item.get("count"), 0), reverse=True)

        identified_mistakes = [
            {
                "mistake": item["mistake"],
                "evidence": item["evidence"],
                "impact": {
                    "success_probability_delta": round(float(item["success_probability_delta"]), 4),
                    "competition_effect": item["competition_effect"],
                    "ranking_effect": item["ranking_effect"],
                },
            }
            for item in identified
        ]

        patterns = []
        if repeated_patterns:
            patterns.append(
                f"Repeated competitor failure pattern: {repeated_patterns[0].get('mistake')} has appeared {repeated_patterns[0].get('count')} times in prior analyses."
            )
        if failure_logs["low_performance_cases"]:
            patterns.append(
                f"{len(failure_logs['low_performance_cases'])} competitor listings showed strong exposure but weak conversion, which points to repeatable market-side execution mistakes."
            )
        if not patterns:
            patterns.append("Competitor mistakes are visible in the current run, but repeat-history is still shallow.")

        opportunities = [str(item["opportunity"]) for item in identified[:2]]
        if not opportunities:
            opportunities.append("insufficient data")

        warnings = []
        if competition_level == "high":
            warnings.append("Competition is already high, so obvious gaps may close quickly if rivals correct their listings.")
        if ranking_position > 3:
            warnings.append(
                f"The user listing is currently outside the top 3 at rank {ranking_position}, so exploiting competitor mistakes still requires stronger execution."
            )
        if failure_logs["rejected_listings"] == "insufficient data":
            warnings.append("Rejected listing history is unavailable, so targeting and moderation-related mistakes may be undercounted.")
        if not warnings:
            warnings.append("No immediate market-wide warning is dominating the current run.")

        recommended_actions = []
        for item in identified:
            action = str(item.get("recommended_action") or "").strip()
            if action and action not in recommended_actions:
                recommended_actions.append(action)
        if not recommended_actions:
            recommended_actions.append("insufficient data")

        confidence_score = int(
            round(
                _clip(
                    34
                    + min(competitor_rows.shape[0], 6) * 6
                    + (12 if bool(identified) else 0)
                    + (10 if repeated_patterns else 0)
                    + (10 if failure_logs["drop_offs"] else 0)
                    + (8 if bool(mode_analysis) else 0),
                    0,
                    100,
                )
            )
        )

        return {
            "mode_used": "competitor_mistake_analysis",
            "identified_mistakes": identified_mistakes,
            "success_probability": {
                "current": round(success_probability_current, 4),
                "potential_after_fix": round(potential_after_fix, 4),
            },
            "competition_level": competition_level,
            "insights": {
                "patterns": patterns,
                "opportunities": opportunities,
                "warnings": warnings,
            },
            "recommended_actions": recommended_actions,
            "confidence_score": confidence_score,
        }

    def _build_market_frame(self, *, product_pool: pd.DataFrame, product_stats: pd.DataFrame) -> pd.DataFrame:
        if product_pool.empty:
            return pd.DataFrame()

        stats = product_stats.copy() if not product_stats.empty else pd.DataFrame(columns=["product_id"])
        needed_stat_columns = ["product_id", "recommendations", "impressions", "purchases"]
        for column in needed_stat_columns:
            if column not in stats.columns:
                stats[column] = 0

        frame = product_pool.copy().merge(
            stats[needed_stat_columns],
            on="product_id",
            how="left",
        )
        frame["recommendations"] = frame["recommendations"].fillna(0).astype(int)
        frame["impressions"] = frame["impressions"].fillna(frame["recommendations"]).astype(int)
        frame["purchases"] = frame["purchases"].fillna(0).astype(int)
        if "effective_price" not in frame.columns:
            frame["effective_price"] = (
                frame["base_price"].astype(float)
                * (1 - frame.get("base_discount", pd.Series(0.0, index=frame.index)).astype(float) / 100)
            ).clip(lower=1.0)
        total_impressions = max(int(frame["impressions"].sum()), 1)
        frame["engagement"] = frame["impressions"].astype(float) / total_impressions
        frame["conversion_rate"] = np.where(
            frame["impressions"].astype(float) > 0,
            frame["purchases"].astype(float) / frame["impressions"].astype(float),
            0.0,
        )
        return frame

    def _build_failure_logs(self, *, frame: pd.DataFrame) -> dict[str, Any]:
        if frame.empty:
            return {
                "low_performance_cases": [],
                "rejected_listings": "insufficient data",
                "drop_offs": [],
            }

        high_exposure = frame["impressions"].astype(float) >= max(float(frame["impressions"].median()), 1.0)
        low_performance = frame.loc[
            high_exposure & (frame["conversion_rate"].astype(float) <= 0.06),
            ["product_name", "impressions", "purchases", "conversion_rate"],
        ]
        drop_offs = frame.loc[
            (frame["recommendations"].astype(float) > 0)
            & (frame["purchases"].astype(float) == 0),
            ["product_name", "recommendations", "purchases", "conversion_rate"],
        ]
        return {
            "low_performance_cases": low_performance.to_dict(orient="records"),
            "rejected_listings": "insufficient data",
            "drop_offs": drop_offs.to_dict(orient="records"),
        }

    def _dominant_segment(self, target_product: dict[str, Any]) -> str:
        affinities = {
            "budget": _safe_float(target_product.get("budget_affinity"), 0.33),
            "premium": _safe_float(target_product.get("premium_affinity"), 0.33),
            "impulsive": _safe_float(target_product.get("impulsive_affinity"), 0.33),
        }
        return max(affinities, key=affinities.get)

    def _detect_pricing_mistake(
        self,
        *,
        competitors: pd.DataFrame,
        target: dict[str, Any],
        success_probability_current: float,
        competition_level: str,
    ) -> dict[str, Any] | None:
        if competitors.empty:
            return None

        target_price = _safe_float(target.get("effective_price"), 0.0)
        target_quality = _safe_float(target.get("quality_score"), 0.56)
        candidate_frame = competitors.loc[
            (competitors["effective_price"].astype(float) >= max(target_price * 1.08, target_price + 6))
            & (competitors["conversion_rate"].astype(float) <= 0.08)
            & (competitors["quality_score"].astype(float) <= target_quality + 0.05)
        ].copy()
        if candidate_frame.empty:
            return None

        candidate_frame["severity"] = (
            (candidate_frame["effective_price"].astype(float) - max(target_price, 1.0)) / max(target_price, 1.0) * 0.5
            + candidate_frame["engagement"].astype(float) * 0.25
            + (0.12 - candidate_frame["conversion_rate"].astype(float)).clip(lower=0.0) * 2.2
        )
        candidate = candidate_frame.sort_values("severity", ascending=False).iloc[0]
        rank = _safe_int(candidate.get("ranking_position"), 99)
        delta = _clip(
            0.025
            + max(_safe_float(candidate.get("effective_price")) - target_price, 0.0) / max(target_price * 8.0, 1.0)
            + max(_safe_float(candidate.get("engagement")) - 0.06, 0.0) * 0.14,
            0.02,
            0.08,
        )
        return {
            "pattern_key": "pricing_misalignment",
            "mistake": f"{candidate['product_name']} is overpriced relative to its realized demand.",
            "evidence": [
                f"Competitor price is {_safe_float(candidate.get('effective_price')):.2f} versus the user's {_safe_float(target_price):.2f}.",
                f"It still only converts at {_safe_float(candidate.get('conversion_rate')):.1%} despite taking {_safe_float(candidate.get('engagement')):.1%} of observed exposure.",
                f"Its quality score is {_safe_float(candidate.get('quality_score')):.1%}, which is not high enough to justify the premium.",
            ],
            "impact": f"This pricing mistake likely suppresses competitor conversion by about {delta:.1%}.",
            "success_probability_delta": delta,
            "severity_score": _safe_float(candidate.get("severity")),
            "competition_effect": (
                f"It softens direct pricing pressure in a currently {competition_level} competition market because the listing is charging ahead of trust and demand."
            ),
            "ranking_effect": (
                f"The listing is stuck around rank {rank} instead of pushing into the leading positions."
            ),
            "recommended_action": (
                f"Anchor your offer around {_safe_float(target_price):.0f}-{_safe_float(target_price * 1.05):.0f} effective price and explicitly message why the value is stronger."
            ),
            "opportunity": "Capture value-conscious demand with a cleaner value-for-money story before competitors correct their pricing.",
        }

    def _detect_positioning_mistake(
        self,
        *,
        competitors: pd.DataFrame,
        target: dict[str, Any],
        demand_score: float,
    ) -> dict[str, Any] | None:
        if competitors.empty:
            return None

        candidate_frame = competitors.loc[
            (competitors["impressions"].astype(float) >= max(float(competitors["impressions"].median()), 1.0))
            & (
                (competitors["brand_trust_score"].astype(float) <= 0.6)
                | (competitors["review_score"].astype(float) <= 0.58)
                | (competitors["organic_discovery_score"].astype(float) <= 0.55)
            )
            & (competitors["conversion_rate"].astype(float) <= 0.09)
        ].copy()
        if candidate_frame.empty:
            return None

        target_brand_trust = _safe_float(target.get("brand_trust_score"), 0.56)
        candidate_frame["severity"] = (
            (target_brand_trust - candidate_frame["brand_trust_score"].astype(float)).clip(lower=0.0) * 0.5
            + (0.62 - candidate_frame["review_score"].astype(float)).clip(lower=0.0) * 0.25
            + (0.62 - candidate_frame["organic_discovery_score"].astype(float)).clip(lower=0.0) * 0.25
        )
        candidate = candidate_frame.sort_values("severity", ascending=False).iloc[0]
        rank = _safe_int(candidate.get("ranking_position"), 99)
        delta = _clip(
            0.02 + _safe_float(candidate.get("severity")) * 0.11 + max(demand_score - 0.4, 0.0) * 0.03,
            0.02,
            0.07,
        )
        return {
            "pattern_key": "weak_positioning",
            "mistake": f"{candidate['product_name']} is visible, but its positioning is too weak to convert confidence into sales.",
            "evidence": [
                f"Brand trust is {_safe_float(candidate.get('brand_trust_score')):.1%}, review score is {_safe_float(candidate.get('review_score')):.1%}, and organic discovery score is {_safe_float(candidate.get('organic_discovery_score')):.1%}.",
                f"That listing still receives {int(candidate.get('impressions', 0))} impressions but converts only {_safe_float(candidate.get('conversion_rate')):.1%}.",
                f"The current ML demand signal is {demand_score:.1%}, so weak positioning is the bottleneck rather than lack of market interest.",
            ],
            "impact": f"This weak positioning likely costs about {delta:.1%} in success probability and keeps buyers unconvinced after discovery.",
            "success_probability_delta": delta,
            "severity_score": _safe_float(candidate.get("severity")),
            "competition_effect": "It lowers effective competitor pressure because visibility is being wasted on a listing that does not earn enough trust.",
            "ranking_effect": f"The listing underperforms relative to its exposure and stays around rank {rank}.",
            "recommended_action": "Lead with stronger trust proof, sharper promise framing, and more explicit outcome-oriented listing copy.",
            "opportunity": "A clearer trust-and-proof story can outperform noisy competitors that are getting seen but not believed.",
        }

    def _detect_audience_mismatch(
        self,
        *,
        competitors: pd.DataFrame,
        dominant_segment: str,
        ranking_position: int,
    ) -> dict[str, Any] | None:
        affinity_column = f"{dominant_segment}_affinity"
        if competitors.empty or affinity_column not in competitors.columns:
            return None

        candidate_frame = competitors.loc[
            (competitors[affinity_column].astype(float) <= 0.24)
            & (competitors["impressions"].astype(float) >= max(float(competitors["impressions"].quantile(0.6)), 1.0))
        ].copy()
        if candidate_frame.empty:
            return None

        candidate_frame["severity"] = (
            (0.28 - candidate_frame[affinity_column].astype(float)).clip(lower=0.0) * 0.9
            + candidate_frame["engagement"].astype(float) * 0.2
            + (0.1 - candidate_frame["conversion_rate"].astype(float)).clip(lower=0.0) * 1.6
        )
        candidate = candidate_frame.sort_values("severity", ascending=False).iloc[0]
        rank = _safe_int(candidate.get("ranking_position"), 99)
        delta = _clip(0.02 + _safe_float(candidate.get("severity")) * 0.1, 0.02, 0.06)
        return {
            "pattern_key": "audience_mismatch",
            "mistake": f"{candidate['product_name']} is chasing the wrong audience for the current market pocket.",
            "evidence": [
                f"Dominant demand in this run is tilted toward {dominant_segment} buyers, but this listing only has {_safe_float(candidate.get(affinity_column)):.1%} affinity with that segment.",
                f"It keeps showing up with {int(candidate.get('impressions', 0))} impressions while conversion stays at {_safe_float(candidate.get('conversion_rate')):.1%}.",
                f"The user's current rank is {ranking_position}, so better audience-fit messaging can still move the board materially.",
            ],
            "impact": f"This mismatch likely strips about {delta:.1%} from competitor success because visibility is landing in front of the wrong buyers.",
            "success_probability_delta": delta,
            "severity_score": _safe_float(candidate.get("severity")),
            "competition_effect": "It prevents the competitor from turning exposure into real segment pressure.",
            "ranking_effect": f"The competitor struggles to climb beyond rank {rank} because its fit with active buyers is weak.",
            "recommended_action": f"Bias your copy, creative, and channels toward {dominant_segment} intent instead of speaking to the whole market.",
            "opportunity": f"You can own the {dominant_segment} segment more decisively while competitors stay too broad.",
        }

    def _detect_low_engagement_pattern(
        self,
        *,
        competitors: pd.DataFrame,
        target: dict[str, Any],
    ) -> dict[str, Any] | None:
        if competitors.empty:
            return None

        target_quality = _safe_float(target.get("quality_score"), 0.56)
        candidate_frame = competitors.loc[
            (competitors["quality_score"].astype(float) >= target_quality - 0.03)
            & (competitors["impressions"].astype(float) <= max(float(competitors["impressions"].quantile(0.35)), 1.0))
            & (competitors["organic_discovery_score"].astype(float) <= 0.54)
        ].copy()
        if candidate_frame.empty:
            return None

        candidate_frame["severity"] = (
            (target_quality - candidate_frame["organic_discovery_score"].astype(float)).abs() * 0.35
            + (0.08 - candidate_frame["engagement"].astype(float)).clip(lower=0.0) * 1.8
        )
        candidate = candidate_frame.sort_values("severity", ascending=False).iloc[0]
        rank = _safe_int(candidate.get("ranking_position"), 99)
        delta = _clip(0.015 + _safe_float(candidate.get("severity")) * 0.08, 0.015, 0.05)
        return {
            "pattern_key": "low_engagement_pattern",
            "mistake": f"{candidate['product_name']} has a discovery problem: its listing quality is acceptable, but engagement is too weak.",
            "evidence": [
                f"The listing quality score is {_safe_float(candidate.get('quality_score')):.1%}, but it only earns {int(candidate.get('impressions', 0))} impressions.",
                f"Organic discovery score is {_safe_float(candidate.get('organic_discovery_score')):.1%}, which points to weak listing details rather than a broken offer.",
                f"Low engagement keeps recommendation pressure off the board even before the conversion stage begins.",
            ],
            "impact": f"This weak engagement likely suppresses about {delta:.1%} of success probability by starving the competitor of qualified traffic.",
            "success_probability_delta": delta,
            "severity_score": _safe_float(candidate.get("severity")),
            "competition_effect": "It keeps competition softer because a potentially viable competitor is hidden too far down the discovery stack.",
            "ranking_effect": f"The listing remains buried around rank {rank} because discovery never compounds.",
            "recommended_action": "Invest in stronger thumbnail-copy pairing, cleaner keywords, and discovery-first listing structure.",
            "opportunity": "You can widen the gap further with sharper discovery assets before hidden competitors improve their engagement layer.",
        }

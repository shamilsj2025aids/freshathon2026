from __future__ import annotations

import math

import numpy as np

from market_engine.data.category_priors import CategoryPriorRegistry
from market_engine.simulation.schemas import DailyMetrics, MarketState, SimulationConfig

MONTH_BASELINE = {
    1: 0.01,
    2: -0.02,
    3: 0.0,
    4: 0.01,
    5: 0.03,
    6: 0.05,
    7: 0.07,
    8: 0.04,
    9: 0.01,
    10: 0.04,
    11: 0.11,
    12: 0.16,
}


class MarketEnvironment:
    def __init__(self, config: SimulationConfig, rng: np.random.Generator) -> None:
        self.config = config
        self.rng = rng
        self.base_appeal = float(np.clip(config.market_temperature, 0.05, 1.0))
        self.category_registry = CategoryPriorRegistry()
        self.product_profile = self._infer_product_profile(config.product_name)

    def build_state(self, day: int, previous_day: DailyMetrics | None) -> MarketState:
        month, day_of_month = self._calendar_position(day)
        season_name = self._season_name(month)
        seasonality = self._seasonality_components(month, day_of_month)
        seasonal_multiplier = float(
            np.clip(
                1
                + seasonality["month_effect"]
                + seasonality["payday_effect"]
                + seasonality["festival_effect"]
                + seasonality["school_season_effect"]
                + seasonality["weather_effect"]
                + self.rng.normal(0, 0.01),
                0.84,
                1.28,
            )
        )
        seasonal_wave = (math.sin(day / 2.15) + 1) / 2
        demand_signal = previous_day.conversion_rate if previous_day else 0.08
        social_proof = float(
            np.clip(
                0.25 * self.base_appeal
                + 0.34 * demand_signal
                + 0.16 * seasonal_wave
                + max(0.0, seasonal_multiplier - 1.0) * 0.38
                + max(0.0, seasonality["festival_effect"]) * 0.55
                + self.rng.normal(0, 0.03),
                0.02,
                0.98,
            )
        )
        scarcity_index = float(
            np.clip(
                0.2
                + 0.42 * self.base_appeal
                + 0.16 * (day / max(self.config.days, 1))
                + max(0.0, seasonal_multiplier - 1.0) * 0.22
                + self.rng.normal(0, 0.035),
                0.03,
                0.99,
            )
        )
        momentum = float(np.clip((social_proof * 0.62) + (scarcity_index * 0.38), 0.0, 1.0))

        price_shift = (
            1
            + self.rng.normal(0, self.config.volatility / 3)
            - (social_proof * 0.02)
            - max(0.0, seasonal_multiplier - 1.0) * 0.03
            + max(0.0, 1.0 - seasonal_multiplier) * 0.015
        )
        price = round(max(5.0, self.config.price * price_shift), 2)

        discount = float(
            np.clip(
                self.config.discount
                + (seasonal_wave * 4.4)
                + (seasonality["festival_effect"] * 26)
                + (seasonality["payday_effect"] * 18)
                + max(0.0, 1.0 - seasonal_multiplier) * 8
                + self.rng.normal(0, 2.2),
                0,
                70,
            )
        )
        discount = round(discount, 2)

        channel_mix = self._channel_mix(
            social_proof=social_proof,
            momentum=momentum,
            discount=discount,
            seasonal_multiplier=seasonal_multiplier,
            festival_effect=seasonality["festival_effect"],
            payday_effect=seasonality["payday_effect"],
        )
        traffic_type = self._traffic_type(channel_mix)
        price_elasticity_multiplier = {
            "low": 0.84,
            "calibrated": 1.0,
            "high": 1.16,
        }.get(str(self.config.price_elasticity_preset), 1.0)
        competition_drag = 1 - (float(self.config.competition_intensity) * 0.12)
        budget_drag = 0.86 if self.config.budget_constraint_enabled else 1.0
        traffic_drag = {"cold": 0.9, "warm": 1.0, "retargeted": 1.08}.get(traffic_type, 0.92)
        launch_decay = math.exp(
            -((day - 1) / max(1.2, 1.8 + (self.product_profile["launch_weight"] * 2.4)))
        )
        discovery_intensity = float(
            np.clip(
                0.18
                + (self.product_profile["launch_weight"] * 0.18 * launch_decay)
                + (self.product_profile["fresh_traffic_weight"] * 0.22)
                + max(channel_mix.get("ads", 0.0), channel_mix.get("recommendation", 0.0)) * 0.12
                + social_proof * 0.08
                + max(0.0, seasonal_multiplier - 1.0) * 0.06
                - self.product_profile["durability_score"] * 0.03
                - max(0.0, price_elasticity_multiplier - 1.0) * self.product_profile["durability_score"] * 0.05
                + self.rng.normal(0, 0.015),
                0.16,
                0.72,
            )
        )
        discovery_intensity = float(np.clip(discovery_intensity * competition_drag * budget_drag * traffic_drag, 0.12, 0.62))
        fresh_traffic_share = float(
            np.clip(
                0.12
                + self.product_profile["fresh_traffic_weight"] * 0.24
                + channel_mix.get("social", 0.0) * 0.08
                + max(0.0, self.config.traffic_channel_mix - 0.5) * 0.08
                + max(0.0, seasonality["festival_effect"]) * 0.08
                + self.rng.normal(0, 0.01),
                0.08,
                0.5,
            )
        )
        if traffic_type == "retargeted":
            fresh_traffic_share = float(np.clip(fresh_traffic_share - 0.08, 0.05, 0.32))
        consideration_friction = float(
            np.clip(
                self.product_profile["durability_score"]
                * (
                    0.08
                    + (1 - social_proof) * 0.06
                    + launch_decay * 0.05
                    + max(0.0, 0.9 - seasonal_multiplier) * 0.03
                ),
                0.0,
                0.2,
            )
        )

        context_key = (
            f"price:{self._band(price, [49, 99, 149, 249])}|"
            f"discount:{self._band(discount, [5, 15, 25, 40])}|"
            f"hype:{self._band(social_proof * 100, [20, 40, 65, 80])}|"
            f"season:{self._band((seasonal_multiplier - 1) * 100, [-8, -2, 4, 10])}"
        )

        return MarketState(
            day=day,
            price=price,
            discount=discount,
            social_proof=social_proof,
            scarcity_index=scarcity_index,
            momentum=momentum,
            context_key=context_key,
            season_name=season_name,
            seasonal_multiplier=round(seasonal_multiplier, 4),
            payday_effect=round(seasonality["payday_effect"], 4),
            festival_effect=round(seasonality["festival_effect"], 4),
            school_season_effect=round(seasonality["school_season_effect"], 4),
            weather_effect=round(seasonality["weather_effect"], 4),
            channel_mix={channel: round(weight, 4) for channel, weight in channel_mix.items()},
            discovery_intensity=round(discovery_intensity, 4),
            fresh_traffic_share=round(fresh_traffic_share, 4),
            durability_score=round(self.product_profile["durability_score"], 4),
            consideration_friction=round(consideration_friction, 4),
            repurchase_class=str(self.product_profile["repurchase_class"]),
            traffic_type=traffic_type,
            price_elasticity_multiplier=round(price_elasticity_multiplier, 4),
        )

    def _calendar_position(self, day: int) -> tuple[int, int]:
        start_month = int(np.clip(self.config.start_month, 1, 12))
        month = ((start_month - 1) + ((day - 1) // 30)) % 12 + 1
        day_of_month = ((day - 1) % 30) + 1
        return month, day_of_month

    def _seasonality_components(self, month: int, day_of_month: int) -> dict[str, float]:
        monthly_curve = self.product_profile["monthly_seasonality"]
        month_effect = float(monthly_curve[month - 1]) - 1.0
        payday_raw = 0.0
        if day_of_month <= 5:
            payday_raw = 0.07
        elif day_of_month >= 25:
            payday_raw = 0.09
        elif day_of_month <= 9:
            payday_raw = 0.035
        elif 13 <= day_of_month <= 21:
            payday_raw = -0.015

        festival_raw = {
            10: 0.03,
            11: 0.08,
            12: 0.11,
            1: 0.03,
            5: 0.02,
        }.get(month, 0.0)
        school_raw = {
            1: 0.05,
            6: 0.03,
            7: 0.04,
            8: 0.06,
            9: 0.02,
        }.get(month, 0.0)

        weather_month_weight = {
            12: 0.06,
            1: 0.05,
            2: 0.03,
            5: 0.02,
            6: 0.04,
            7: 0.06,
            8: 0.04,
        }.get(month, 0.0)

        return {
            "month_effect": month_effect,
            "payday_effect": payday_raw * self.product_profile["payday_weight"],
            "festival_effect": festival_raw * self.product_profile["festival_weight"],
            "school_season_effect": school_raw * self.product_profile["school_weight"],
            "weather_effect": weather_month_weight * self.product_profile["weather_weight"],
        }

    def _channel_mix(
        self,
        *,
        social_proof: float,
        momentum: float,
        discount: float,
        seasonal_multiplier: float,
        festival_effect: float,
        payday_effect: float,
    ) -> dict[str, float]:
        raw = {
            "search": 0.24 + max(0.0, 1.01 - seasonal_multiplier) * 0.08 + self.product_profile["search_weight"] * 0.04,
            "ads": 0.15 + (discount / 100) * 0.22 + max(0.0, festival_effect) * 0.4,
            "recommendation": 0.22 + momentum * 0.16 + social_proof * 0.08,
            "direct": 0.13 + self.base_appeal * 0.06 + self.product_profile["direct_weight"] * 0.04,
            "social": 0.16 + social_proof * 0.2 + max(0.0, festival_effect) * 0.18 + max(0.0, payday_effect) * 0.08,
        }
        total = sum(raw.values())
        if total <= 0:
            return {key: 0.2 for key in raw}
        return {key: float(value / total) for key, value in raw.items()}

    @staticmethod
    def _season_name(month: int) -> str:
        if month in {11, 12}:
            return "holiday_peak"
        if month in {6, 7, 8}:
            return "summer_push"
        if month in {1, 2}:
            return "winter_reset"
        if month in {3, 4, 5}:
            return "spring_build"
        return "autumn_trade"

    def _traffic_type(self, channel_mix: dict[str, float]) -> str:
        if self.config.mode == "brutal":
            return "cold"
        if float(self.config.traffic_channel_mix) <= 0.28 and channel_mix.get("search", 0.0) + channel_mix.get("direct", 0.0) >= 0.46:
            return "warm"
        if float(self.config.traffic_channel_mix) >= 0.68 and not self.config.budget_constraint_enabled:
            return "retargeted"
        return "warm"

    def _infer_product_profile(self, product_name: str) -> dict[str, float]:
        priors = self.category_registry.get(product_name)
        elasticity = str(priors.get("price_elasticity_class", "medium"))
        return {
            "monthly_seasonality": list(priors.get("monthly_seasonality", [1.0] * 12)),
            "festival_weight": 1.0 if elasticity == "high" else 0.84,
            "school_weight": 0.92 if str(priors.get("label")) == "Electronics" else 0.46,
            "weather_weight": 0.7 if str(priors.get("label")) == "Home" else 0.4,
            "payday_weight": float(priors.get("payday_sensitivity", 0.5)),
            "search_weight": float(priors.get("search_weight", 0.58)),
            "direct_weight": float(priors.get("direct_weight", 0.38)),
            "durability_score": float(priors.get("durability_score", 0.54)),
            "launch_weight": float(priors.get("launch_weight", 0.52)),
            "fresh_traffic_weight": float(priors.get("fresh_traffic_weight", 0.46)),
            "price_elasticity_class": elasticity,
            "repurchase_class": str(priors.get("repurchase_class", "durable")),
        }

    @staticmethod
    def _band(value: float, breakpoints: list[float]) -> str:
        for index, breakpoint in enumerate(breakpoints):
            if value < breakpoint:
                return f"b{index}"
        return f"b{len(breakpoints)}"

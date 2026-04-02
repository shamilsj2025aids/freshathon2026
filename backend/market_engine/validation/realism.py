from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pandas as pd


def _price_band(effective_price: float) -> str:
    if effective_price >= 600:
        return "premium"
    if effective_price >= 140:
        return "mid"
    return "budget"


def scenario_bounds_for(category: str, traffic_type: str, effective_price: float) -> tuple[float, float, str]:
    price_band = _price_band(effective_price)

    if category == "electronics" and price_band == "premium":
        if traffic_type == "retargeted":
            return 0.12, 0.2, "12% - 20% for retargeted premium electronics"
        if traffic_type == "warm":
            return 0.08, 0.15, "8% - 15% for warm premium electronics"
        return 0.03, 0.08, "3% - 8% for cold premium electronics"
    if category == "electronics":
        if traffic_type == "retargeted":
            return 0.12, 0.24, "12% - 24% for retargeted mid-budget electronics"
        if traffic_type == "warm":
            return 0.08, 0.18, "8% - 18% for warm mid-budget electronics"
        return 0.015, 0.12, "1.5% - 12% for cold mid-budget electronics"
    if category == "beauty_personal_care":
        if traffic_type == "retargeted":
            return 0.12, 0.26, "12% - 26% for retargeted beauty"
        if traffic_type == "warm":
            return 0.08, 0.2, "8% - 20% for warm beauty"
        return 0.04, 0.14, "4% - 14% for cold beauty"
    if category == "essentials":
        if traffic_type == "retargeted":
            return 0.14, 0.28, "14% - 28% for retargeted essentials"
        if traffic_type == "warm":
            return 0.08, 0.2, "8% - 20% for warm essentials"
        return 0.04, 0.14, "4% - 14% for cold essentials"
    if traffic_type == "retargeted":
        return 0.1, 0.22, "10% - 22% for retargeted general products"
    if traffic_type == "warm":
        return 0.06, 0.18, "6% - 18% for warm general products"
    return 0.03, 0.12, "3% - 12% for cold general products"


def _scenario_bounds(results: dict[str, Any]) -> tuple[float, float, str]:
    category = str(results.get("category") or "general")
    traffic_type = str(results.get("traffic_type") or "cold")
    effective_price = float(results.get("effective_price") or results.get("price") or 0.0)
    return scenario_bounds_for(category, traffic_type, effective_price)


@dataclass(slots=True)
class RealismSanityTests:
    def summarize_repeat_runs(self, run_summaries: list[dict[str, Any]]) -> dict[str, Any]:
        if not run_summaries:
            return {"status": "SKIP", "runs": 0, "mean_conversion": None, "stdev_conversion": None}
        conversions = [float(run.get("overall_conversion_rate", 0.0)) for run in run_summaries]
        mean_conversion = sum(conversions) / len(conversions)
        variance = sum((value - mean_conversion) ** 2 for value in conversions) / max(len(conversions), 1)
        stdev = variance ** 0.5
        return {
            "status": "PASS" if stdev <= max(0.03, mean_conversion * 0.45) else "FAIL",
            "runs": len(conversions),
            "mean_conversion": round(mean_conversion, 4),
            "stdev_conversion": round(stdev, 4),
        }

    def test_cold_traffic_conversion_range(self, results: dict[str, Any]) -> dict[str, Any]:
        traffic_type = str(results.get("traffic_type") or "cold")
        if traffic_type != "cold":
            return {"test": "cold_traffic_conversion", "value": None, "status": "SKIP", "expected": "only applies to cold traffic"}
        rate = float(results.get("overall_conversion_rate", 0.0))
        category = str(results.get("category") or "general")
        effective_price = float(results.get("effective_price") or results.get("price") or 0.0)
        _, scenario_upper, label = scenario_bounds_for(category, traffic_type, effective_price)
        upper = min(max(scenario_upper, 0.08), 0.14)
        return {
            "test": "cold_traffic_conversion",
            "value": round(rate, 4),
            "status": "PASS" if 0.01 <= rate <= upper else "FAIL",
            "expected": f"1% - {round(upper * 100)}% based on {label}",
        }

    def test_scenario_target_range(self, results: dict[str, Any]) -> dict[str, Any]:
        rate = float(results.get("overall_conversion_rate", 0.0))
        lower, upper, label = _scenario_bounds(results)
        return {
            "test": "scenario_target_range",
            "value": round(rate, 4),
            "status": "PASS" if lower <= rate <= upper else "FAIL",
            "expected": label,
        }

    def test_premium_durable_ceiling(self, results: dict[str, Any]) -> dict[str, Any]:
        rate = float(results.get("premium_durable_conversion_10d", 0.0))
        return {
            "test": "premium_durable_ceiling",
            "value": round(rate, 4),
            "status": "PASS" if rate <= 0.15 else "FAIL",
            "expected": "< 15%",
        }

    def test_competitor_market_share(self, results: dict[str, Any]) -> dict[str, Any]:
        share = float(results.get("main_catalog_market_share", 1.0))
        category = str(results.get("category") or "general")
        effective_price = float(results.get("effective_price") or results.get("price") or 0.0)
        upper = 0.9 if category == "electronics" and _price_band(effective_price) == "premium" else 0.75 if category == "electronics" else 0.7
        return {
            "test": "competitor_market_share",
            "value": round(share, 4),
            "status": "PASS" if share <= upper else "FAIL",
            "expected": f"< {round(upper * 100)}%",
        }

    def test_recommendation_lift_range(self, results: dict[str, Any]) -> dict[str, Any]:
        lift = float(results.get("recommendation_lift", 0.0))
        category = str(results.get("category") or "general")
        upper = 0.15 if category == "electronics" else 0.22
        return {
            "test": "recommendation_lift_range",
            "value": round(lift, 4),
            "status": "PASS" if 0.0 <= lift <= upper else "FAIL",
            "expected": f"0% - {round(upper * 100, 1)}%",
        }

    def test_returns_cancel_rate(self, results: dict[str, Any]) -> dict[str, Any]:
        rate = float(results.get("returns_plus_cancels_rate", 0.0))
        category = str(results.get("category") or "general")
        upper = 0.18 if category == "electronics" else 0.3
        lower = 0.0
        return {
            "test": "returns_cancel_rate",
            "value": round(rate, 4),
            "status": "PASS" if lower <= rate <= upper else "FAIL",
            "expected": f"0% - {round(upper * 100, 1)}%",
        }

    def test_discount_lift(self, test_df: pd.DataFrame) -> dict[str, Any]:
        if test_df.empty or "predicted_prob" not in test_df.columns:
            return {"test": "discount_lift", "value": None, "status": "SKIP", "expected": ">= 20% relative lift"}
        base = float(test_df.loc[test_df["discount_pct"] == 0, "predicted_prob"].mean() or 0.0)
        lifted = float(test_df.loc[test_df["discount_pct"] >= 20, "predicted_prob"].mean() or 0.0)
        lift = (lifted - base) / max(base, 0.001)
        return {
            "test": "discount_lift",
            "value": round(lift, 3),
            "status": "PASS" if lift >= 0.2 else "FAIL",
            "expected": ">= 20% relative lift",
        }

    def test_price_elasticity(self, test_df: pd.DataFrame) -> dict[str, Any]:
        if (
            test_df.empty
            or "predicted_prob" not in test_df.columns
            or "price_band" not in test_df.columns
            or "price_elasticity_class" not in test_df.columns
        ):
            return {"test": "price_elasticity", "value": None, "status": "SKIP", "expected": "premium must underperform mid by >= 30% in high-elasticity categories"}
        high_elasticity = test_df[test_df["price_elasticity_class"] == "high"]
        if high_elasticity.empty:
            return {"test": "price_elasticity", "value": None, "status": "SKIP", "expected": "requires high-elasticity rows"}
        base = float(high_elasticity.loc[high_elasticity["price_band"] == "mid", "predicted_prob"].mean() or 0.0)
        raised = float(high_elasticity.loc[high_elasticity["price_band"] == "premium", "predicted_prob"].mean() or 0.0)
        reduction = (base - raised) / max(base, 0.001)
        return {
            "test": "price_elasticity",
            "value": round(reduction, 3),
            "status": "PASS" if reduction >= 0.3 else "FAIL",
            "expected": ">= 30% reduction",
        }

    def run_all(self, results: dict[str, Any], test_df: pd.DataFrame | None = None) -> dict[str, Any]:
        tests = [
            self.test_cold_traffic_conversion_range(results),
            self.test_scenario_target_range(results),
            self.test_premium_durable_ceiling(results),
            self.test_competitor_market_share(results),
            self.test_recommendation_lift_range(results),
            self.test_returns_cancel_rate(results),
        ]
        repeat_summary = self.summarize_repeat_runs(list(results.get("repeat_runs") or []))
        if repeat_summary["status"] != "SKIP":
            lower, upper, label = _scenario_bounds(results)
            tests.append(
                {
                    "test": "repeatability",
                    "value": repeat_summary["stdev_conversion"],
                    "status": repeat_summary["status"],
                    "expected": "std dev should stay within 3pp or 45% of the mean",
                }
            )
            tests.append(
                {
                    "test": "repeat_mean_range",
                    "value": repeat_summary["mean_conversion"],
                    "status": "PASS"
                    if repeat_summary["mean_conversion"] is not None and lower <= repeat_summary["mean_conversion"] <= upper
                    else "FAIL",
                    "expected": label,
                }
            )
        if test_df is not None:
            tests.extend([self.test_discount_lift(test_df), self.test_price_elasticity(test_df)])
        all_pass = all(test["status"] in {"PASS", "SKIP"} for test in tests)
        return {
            "overall": "PASS" if all_pass else "FAIL",
            "tests": tests,
            "scenario_bounds": _scenario_bounds(results)[2],
            "repeatability": repeat_summary,
        }

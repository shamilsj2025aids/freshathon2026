from __future__ import annotations

import argparse

from market_engine.simulation.engine import AgenticMarketSimulationEngine
from market_engine.simulation.schemas import SimulationConfig


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the agentic market simulation locally.")
    parser.add_argument("--price", type=float, default=129.0)
    parser.add_argument("--discount", type=float, default=12.0)
    parser.add_argument("--days", type=int, default=10)
    parser.add_argument("--agents", type=int, default=160)
    parser.add_argument("--product", type=str, default="Nebula Core")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    engine = AgenticMarketSimulationEngine()
    result = engine.run_simulation(
        SimulationConfig(
            price=args.price,
            discount=args.discount,
            days=args.days,
            agent_count=args.agents,
            product_name=args.product,
        )
    )

    for day in result.daily_metrics:
        print(f"Day {day.day} -> buyers: {day.buyers}, revenue: {day.revenue:.2f}")

    print(f"Total revenue -> {result.total_revenue:.2f}")
    print(f"Unique buyers -> {result.market_summary['unique_buyers']}")
    print(f"Conversion rate -> {result.conversion_rate:.3f}")
    print(
        "Learning -> "
        f"feedback rows: {result.learning_summary.get('appended_feedback_rows', 0)}, "
        f"total feedback: {result.learning_summary.get('total_feedback_rows', 0)}, "
        f"retrained: {result.learning_summary.get('retrained', False)}"
    )
    if result.model_metrics.get("behavior_model_enabled"):
        print(
            "Real behavior layer -> "
            f"sources: {', '.join(result.model_metrics.get('real_data_sources', []))}, "
            f"rows: {result.model_metrics.get('real_dataset_rows', 0)}"
        )
    else:
        print("Real behavior layer -> no raw real-world datasets detected yet; synthetic engine remains active.")
    if result.market_summary.get("recommendation_engine_enabled"):
        print(
            "Recommendation layer -> "
            f"lift: {result.market_summary.get('recommendation_lift', 0):.3f}, "
            f"target visibility: {result.market_summary.get('target_visibility_rate', 0):.3f}, "
            f"competitor purchases: {result.market_summary.get('competitor_purchases', 0)}"
        )


if __name__ == "__main__":
    main()

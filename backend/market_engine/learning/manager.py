from __future__ import annotations

from collections import defaultdict
from typing import Any

from market_engine.customer_types import normalize_customer_family
from market_engine.learning.feedback import (
    LearningSummary,
    append_feedback_rows,
    load_feedback_rows,
    load_learning_state,
    load_memory_bank,
    load_supervised_rows,
    save_learning_state,
    save_memory_bank,
)
from market_engine.models.model_store import maybe_retrain_from_feedback


class AdaptiveLearningManager:
    def __init__(self) -> None:
        self.memory_bank = load_memory_bank()
        self.learning_state = load_learning_state()

    def get_population_memory(self, customer_type: str) -> dict[str, float]:
        return dict(self.memory_bank.get(normalize_customer_family(customer_type), {}))

    def assimilate_feedback(self, feedback_rows: list[dict[str, Any]]) -> LearningSummary:
        pseudo_rows = [row for row in feedback_rows if str(row.get("learning_reason", "")) == "missed_hit_correction"]
        observed_rows = [row for row in feedback_rows if str(row.get("learning_reason", "")) != "missed_hit_correction"]
        appended = 0
        if observed_rows:
            appended += append_feedback_rows(observed_rows, origin="simulator_feedback")
        if pseudo_rows:
            appended += append_feedback_rows(pseudo_rows, origin="pseudo_label")
        memory_updates = self._update_memory_bank(feedback_rows)
        save_memory_bank(self.memory_bank)

        total_feedback_rows = int(load_feedback_rows().shape[0])
        total_supervised_rows = int(load_supervised_rows().shape[0])
        self.learning_state["total_feedback_rows"] = total_feedback_rows
        self.learning_state["total_supervised_rows"] = total_supervised_rows

        retrained = maybe_retrain_from_feedback(self.learning_state)
        if retrained:
            self.learning_state["retrain_count"] = int(self.learning_state.get("retrain_count", 0)) + 1
            self.learning_state["last_retrained_feedback_rows"] = total_feedback_rows
            self.learning_state["last_retrained_supervised_rows"] = total_supervised_rows

        save_learning_state(self.learning_state)

        return LearningSummary(
            appended_feedback_rows=appended,
            total_feedback_rows=total_feedback_rows,
            retrained=retrained,
            retrain_count=int(self.learning_state.get("retrain_count", 0)),
            memory_updates=memory_updates,
        )

    def _update_memory_bank(self, feedback_rows: list[dict[str, Any]]) -> int:
        updates = 0
        bank_changes: dict[tuple[str, str], float] = defaultdict(float)

        for row in feedback_rows:
            customer_type = normalize_customer_family(row["customer_type"])
            context_key = str(row["context_key"])
            learning_target = int(row["buy"])
            market_hit = bool(row.get("market_hit", False))
            reason = str(row.get("learning_reason", ""))
            delta = 0.0

            if learning_target == 1 and market_hit:
                delta += 0.38
            elif learning_target == 1:
                delta += 0.18
            else:
                delta -= 0.12

            if reason == "missed_hit_correction":
                delta += 0.42
            elif reason == "affordable_rejection":
                delta -= 0.08

            bank_changes[(customer_type, context_key)] += delta

        for (customer_type, context_key), delta in bank_changes.items():
            current = float(self.memory_bank.setdefault(customer_type, {}).get(context_key, 0.0))
            next_value = round(max(min(current + delta, 8.0), -6.0), 4)
            self.memory_bank[customer_type][context_key] = next_value
            updates += 1

        return updates

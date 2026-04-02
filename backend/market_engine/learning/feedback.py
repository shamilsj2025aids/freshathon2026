from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import pandas as pd

from app.core.config import get_settings
from market_engine.customer_types import ALL_KNOWN_CUSTOMER_TYPES, CUSTOMER_FAMILIES

SIMULATOR_FEEDBACK_FILENAME = "agent_feedback.csv"
SUPERVISED_FEEDBACK_FILENAME = "supervised_feedback.csv"
MEMORY_BANK_FILENAME = "population_memory.json"
LEARNING_STATE_FILENAME = "learning_state.json"
VALID_LABEL_TYPES = {"real", "real_augmented", "simulator_feedback", "pseudo_label"}
SUPERVISED_LABEL_TYPES = {"real", "real_augmented"}
FeedbackOrigin = Literal["real", "real_augmented", "simulator_feedback", "pseudo_label"]


def get_experience_dir() -> Path:
    settings = get_settings()
    path = settings.data_dir / "experience"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_feedback_path() -> Path:
    return get_experience_dir() / SIMULATOR_FEEDBACK_FILENAME


def get_supervised_feedback_path() -> Path:
    return get_experience_dir() / SUPERVISED_FEEDBACK_FILENAME


def get_memory_bank_path() -> Path:
    return get_experience_dir() / MEMORY_BANK_FILENAME


def get_learning_state_path() -> Path:
    return get_experience_dir() / LEARNING_STATE_FILENAME


def _append_rows(path: Path, rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0

    frame = pd.DataFrame(rows)
    if path.exists():
        frame.to_csv(path, mode="a", index=False, header=False)
    else:
        frame.to_csv(path, index=False)
    return int(frame.shape[0])


def _load_rows(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    frame = pd.read_csv(path, on_bad_lines="skip")
    if "customer_type" in frame.columns:
        frame = frame.loc[frame["customer_type"].isin(ALL_KNOWN_CUSTOMER_TYPES)].copy()
    return frame


def write_to_supervised_db(row: dict[str, Any]) -> int:
    return _append_rows(get_supervised_feedback_path(), [row])


def write_to_simulator_memory_db(row: dict[str, Any]) -> int:
    return _append_rows(get_feedback_path(), [row])


def save_feedback_row(row: dict[str, Any], origin: FeedbackOrigin) -> int:
    if origin not in VALID_LABEL_TYPES:
        raise AssertionError(
            f"Unknown origin: {origin}. You must explicitly classify every feedback row."
        )

    payload = dict(row)
    payload["label_type"] = origin
    if origin in SUPERVISED_LABEL_TYPES:
        return write_to_supervised_db(payload)
    return write_to_simulator_memory_db(payload)


def append_feedback_rows(
    rows: list[dict[str, Any]],
    *,
    origin: FeedbackOrigin = "simulator_feedback",
) -> int:
    if origin not in VALID_LABEL_TYPES:
        raise AssertionError(
            f"Unknown origin: {origin}. You must explicitly classify every feedback row."
        )
    if not rows:
        return 0
    normalized_rows = [{**dict(row), "label_type": origin} for row in rows]
    path = get_supervised_feedback_path() if origin in SUPERVISED_LABEL_TYPES else get_feedback_path()
    return _append_rows(path, normalized_rows)


def load_feedback_rows() -> pd.DataFrame:
    return _load_rows(get_feedback_path())


def load_supervised_rows() -> pd.DataFrame:
    frame = _load_rows(get_supervised_feedback_path())
    if frame.empty:
        return frame
    if "label_type" not in frame.columns:
        frame["label_type"] = "real_augmented"
    return frame


def load_memory_bank() -> dict[str, dict[str, float]]:
    memory_path = get_memory_bank_path()
    if not memory_path.exists():
        return {customer_family: {} for customer_family in CUSTOMER_FAMILIES}
    payload = json.loads(memory_path.read_text(encoding="utf-8"))
    return {
        customer_family: {
            str(key): float(value) for key, value in payload.get(customer_family, {}).items()
        }
        for customer_family in CUSTOMER_FAMILIES
    }


def save_memory_bank(memory_bank: dict[str, dict[str, float]]) -> None:
    get_memory_bank_path().write_text(json.dumps(memory_bank, indent=2), encoding="utf-8")


def load_learning_state() -> dict[str, Any]:
    state_path = get_learning_state_path()
    if not state_path.exists():
        return {
            "retrain_count": 0,
            "last_retrained_feedback_rows": 0,
            "total_feedback_rows": 0,
            "last_retrained_supervised_rows": 0,
            "total_supervised_rows": 0,
        }
    return json.loads(state_path.read_text(encoding="utf-8"))


def save_learning_state(state: dict[str, Any]) -> None:
    get_learning_state_path().write_text(json.dumps(state, indent=2), encoding="utf-8")


@dataclass(slots=True)
class LearningSummary:
    appended_feedback_rows: int
    total_feedback_rows: int
    retrained: bool
    retrain_count: int
    memory_updates: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "appended_feedback_rows": self.appended_feedback_rows,
            "total_feedback_rows": self.total_feedback_rows,
            "retrained": self.retrained,
            "retrain_count": self.retrain_count,
            "memory_updates": self.memory_updates,
        }

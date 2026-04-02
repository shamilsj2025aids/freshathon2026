from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import joblib
import pandas as pd

from app.core.config import get_settings
from market_engine.learning.feedback import load_learning_state, load_supervised_rows
from market_engine.models.base_features import FEATURE_COLUMNS, FEATURE_VERSION
from market_engine.models.train_model import METRICS_FILENAME, MODEL_FILENAME, train_model

MIN_FEEDBACK_ROWS_FOR_RETRAIN = 120


def _load_and_validate_training_data() -> pd.DataFrame:
    df = load_supervised_rows()
    if df.empty:
        return df

    invalid = df[~df["label_type"].isin(["real", "real_augmented"])]
    if not invalid.empty:
        raise ValueError(
            f"Training set contains {len(invalid)} rows with invalid label_type. "
            "Simulator feedback or pseudo labels have leaked into the training DB. "
            "Check feedback.py routing logic."
        )
    return df


def ensure_model_artifacts() -> None:
    _load_and_validate_training_data()
    settings = get_settings()
    model_path = settings.model_dir / MODEL_FILENAME
    cached_artifact: dict[str, Any] | None = None
    if model_path.exists():
        try:
            cached_artifact = joblib.load(model_path)
            feature_columns = cached_artifact.get("feature_columns") or []
            metrics = cached_artifact.get("metrics") or {}
            if (
                feature_columns == FEATURE_COLUMNS
                and int(metrics.get("base_model_feature_version", 0)) == FEATURE_VERSION
            ):
                return
        except Exception:
            cached_artifact = None

    if cached_artifact:
        train_model(
            settings.data_dir / "generated",
            settings.model_dir,
            seed=settings.model_random_seed,
            cached_behavior_layer=cached_artifact.get("behavior_layer"),
            cached_recommendation_knowledge=cached_artifact.get("recommendation_knowledge"),
            reuse_cached_behavior_layer=True,
        )
        return

    train_model(settings.data_dir / "generated", settings.model_dir, seed=settings.model_random_seed)


@lru_cache(maxsize=1)
def load_model_bundle() -> dict[str, Any]:
    ensure_model_artifacts()
    settings = get_settings()
    return joblib.load(settings.model_dir / MODEL_FILENAME)


def reset_model_cache() -> None:
    load_model_bundle.cache_clear()


def get_model_metrics() -> dict[str, Any]:
    ensure_model_artifacts()
    settings = get_settings()
    metrics_path = settings.model_dir / METRICS_FILENAME
    metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else load_model_bundle().get("metrics", {})
    learning_state = load_learning_state()
    metrics["learning_state"] = learning_state
    return metrics


def retrain_model() -> dict[str, Any]:
    _load_and_validate_training_data()
    settings = get_settings()
    artifact = train_model(settings.data_dir / "generated", settings.model_dir, seed=settings.model_random_seed)
    reset_model_cache()
    return artifact


def maybe_retrain_from_feedback(learning_state: dict[str, Any]) -> bool:
    _load_and_validate_training_data()
    total_supervised_rows = int(learning_state.get("total_supervised_rows", 0))
    previous_supervised_rows = int(learning_state.get("last_retrained_supervised_rows", 0))
    if total_supervised_rows - previous_supervised_rows < MIN_FEEDBACK_ROWS_FOR_RETRAIN:
        return False

    settings = get_settings()
    current_bundle = load_model_bundle()
    train_model(
        settings.data_dir / "generated",
        settings.model_dir,
        seed=settings.model_random_seed,
        cached_behavior_layer=current_bundle.get("behavior_layer"),
        cached_recommendation_knowledge=current_bundle.get("recommendation_knowledge"),
        reuse_cached_behavior_layer=True,
    )
    reset_model_cache()
    return True

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from market_engine.data.generate_data import generate_all_datasets
from market_engine.data.real_datasets import load_real_behavior_payload
from market_engine.learning.feedback import (
    get_feedback_path,
    get_supervised_feedback_path,
    load_feedback_rows,
    load_supervised_rows,
)
from market_engine.models.base_features import (
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    FEATURE_VERSION,
    NUMERIC_FEATURES,
    build_base_feature_row,
    enrich_feedback_frame,
)
from market_engine.models.behavior_layer import BehaviorIntelligenceLayer, train_behavior_intelligence_layer
from market_engine.recommendation.category_expansion import load_category_expansion_catalog
from market_engine.recommendation.knowledge import RecommendationKnowledge, build_recommendation_knowledge

TARGET_COLUMN = "buy"
MODEL_FILENAME = "model.pkl"
METRICS_FILENAME = "metrics.json"
SYNTHETIC_BASE_SAMPLE_WEIGHT = 0.85
REAL_BASE_SAMPLE_WEIGHT = 1.2
SUPERVISED_REAL_SAMPLE_WEIGHT = 1.35
CATEGORY_EXPANSION_SAMPLE_WEIGHT = 0.92
MAX_REAL_BASE_ROWS = 42000
TARGET_REAL_BASE_BUY_RATE = 0.34
MIN_HOLDOUT_TRAIN_ROWS = 4000
MIN_HOLDOUT_TEST_ROWS = 800


class ProbabilityCalibratedModel:
    def __init__(
        self,
        base_model: Pipeline,
        *,
        method: str = "identity",
        isotonic: IsotonicRegression | None = None,
        logistic: LogisticRegression | None = None,
        threshold: float = 0.5,
    ) -> None:
        self.base_model = base_model
        self.method = method
        self.isotonic = isotonic
        self.logistic = logistic
        self.threshold = float(threshold)

    @staticmethod
    def _logit(probs: np.ndarray) -> np.ndarray:
        clipped = np.clip(np.asarray(probs, dtype=float), 1e-5, 1 - 1e-5)
        return np.log(clipped / (1 - clipped)).reshape(-1, 1)

    def _calibrate(self, probs: np.ndarray) -> np.ndarray:
        raw = np.asarray(probs, dtype=float)
        if self.method == "isotonic" and self.isotonic is not None:
            calibrated = self.isotonic.predict(raw)
        elif self.method == "sigmoid" and self.logistic is not None:
            calibrated = self.logistic.predict_proba(self._logit(raw))[:, 1]
        else:
            calibrated = raw
        return np.clip(calibrated, 0.001, 0.999)

    def predict_proba(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        raw = self.base_model.predict_proba(X)[:, 1]
        calibrated = self._calibrate(raw)
        return np.column_stack([1 - calibrated, calibrated])

    def predict(self, X: pd.DataFrame | np.ndarray) -> np.ndarray:
        return (self.predict_proba(X)[:, 1] >= self.threshold).astype(int)


def _sample_grouped_rows(
    frame: pd.DataFrame,
    *,
    target_rows: int,
    seed: int,
    group_columns: list[str],
) -> pd.DataFrame:
    if frame.empty or frame.shape[0] <= target_rows:
        return frame.copy()

    sample_ratio = min(1.0, target_rows / max(float(frame.shape[0]), 1.0))
    sampled_parts: list[pd.DataFrame] = []
    for index, (_, group) in enumerate(frame.groupby(group_columns, dropna=False)):
        sample_size = max(1, int(round(group.shape[0] * sample_ratio)))
        sample_size = min(sample_size, group.shape[0])
        if sample_size >= group.shape[0]:
            sampled_parts.append(group)
        else:
            sampled_parts.append(group.sample(n=sample_size, random_state=seed + index))
    sampled = pd.concat(sampled_parts, ignore_index=True)
    if sampled.shape[0] > target_rows:
        sampled = sampled.sample(n=target_rows, random_state=seed).reset_index(drop=True)
    return sampled


def _rebalance_buy_rate(
    frame: pd.DataFrame,
    *,
    target_buy_rate: float,
    seed: int,
) -> pd.DataFrame:
    if frame.empty or frame[TARGET_COLUMN].nunique() < 2:
        return frame.copy()

    positives = frame[frame[TARGET_COLUMN] == 1].copy()
    negatives = frame[frame[TARGET_COLUMN] == 0].copy()
    if positives.empty or negatives.empty:
        return frame.copy()

    max_positive_rows = int((negatives.shape[0] * target_buy_rate) / max(1.0 - target_buy_rate, 1e-6))
    if positives.shape[0] <= max_positive_rows:
        return frame.copy()

    sampled_positives = _sample_grouped_rows(
        positives,
        target_rows=max_positive_rows,
        seed=seed,
        group_columns=["source_dataset", "customer_type"],
    )
    return (
        pd.concat([sampled_positives, negatives], ignore_index=True, sort=False)
        .sample(frac=1.0, random_state=seed)
        .reset_index(drop=True)
    )


def _select_calibration_method(calibration_df: pd.DataFrame) -> str:
    if calibration_df.empty or calibration_df[TARGET_COLUMN].nunique() < 2:
        return "identity"
    class_counts = calibration_df[TARGET_COLUMN].value_counts()
    min_class = int(class_counts.min()) if not class_counts.empty else 0
    if calibration_df.shape[0] >= 2500 and min_class >= 180:
        return "isotonic"
    return "sigmoid"


def _build_calibrated_model(
    base_model: Pipeline,
    calibration_df: pd.DataFrame,
) -> tuple[ProbabilityCalibratedModel, dict[str, Any]]:
    if calibration_df.empty or calibration_df[TARGET_COLUMN].nunique() < 2:
        model = ProbabilityCalibratedModel(base_model, method="identity")
        return model, {"method": "identity", "rows": int(calibration_df.shape[0])}

    X_calibration = calibration_df[FEATURE_COLUMNS]
    y_calibration = calibration_df[TARGET_COLUMN].astype(int).to_numpy()
    weights = calibration_df["sample_weight"].astype(float).to_numpy()
    raw_probs = np.clip(base_model.predict_proba(X_calibration)[:, 1], 1e-5, 1 - 1e-5)
    method = _select_calibration_method(calibration_df)
    metrics: dict[str, Any] = {"method": method, "rows": int(calibration_df.shape[0])}

    if method == "isotonic":
        isotonic = IsotonicRegression(out_of_bounds="clip")
        isotonic.fit(raw_probs, y_calibration, sample_weight=weights)
        calibrated = ProbabilityCalibratedModel(base_model, method=method, isotonic=isotonic)
    elif method == "sigmoid":
        logistic = LogisticRegression(max_iter=1000, solver="lbfgs")
        logistic.fit(ProbabilityCalibratedModel._logit(raw_probs), y_calibration, sample_weight=weights)
        calibrated = ProbabilityCalibratedModel(base_model, method=method, logistic=logistic)
    else:
        calibrated = ProbabilityCalibratedModel(base_model, method="identity")

    calibrated_probs = calibrated.predict_proba(X_calibration)[:, 1]
    metrics["calibration_brier"] = round(float(brier_score_loss(y_calibration, calibrated_probs, sample_weight=weights)), 4)
    metrics["raw_brier"] = round(float(brier_score_loss(y_calibration, raw_probs, sample_weight=weights)), 4)
    return calibrated, metrics


def _split_for_calibration(train_df: pd.DataFrame, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    if train_df.shape[0] < 1000 or train_df[TARGET_COLUMN].nunique() < 2:
        return train_df.copy(), pd.DataFrame(columns=train_df.columns)

    working = train_df.copy()
    working["event_date"] = pd.to_datetime(working["event_date"], errors="coerce")
    working = working.sort_values("event_date").reset_index(drop=True)
    split_index = max(1, int(len(working) * 0.82))
    split_index = min(split_index, len(working) - 1)
    core_df = working.iloc[:split_index].copy()
    calibration_df = working.iloc[split_index:].copy()
    if core_df[TARGET_COLUMN].nunique() > 1 and calibration_df[TARGET_COLUMN].nunique() > 1:
        return core_df, calibration_df

    core_df, calibration_df = train_test_split(
        train_df,
        test_size=0.18,
        random_state=seed,
        stratify=train_df[TARGET_COLUMN],
    )
    return core_df.copy(), calibration_df.copy()


def monotonicity_audit(model: ProbabilityCalibratedModel, X_sample: pd.DataFrame, *, price_col: str = "price") -> dict[str, Any]:
    if X_sample.empty or price_col not in X_sample.columns:
        return {"status": "SKIP", "samples": 0, "violations": 0, "monotonicity_compliance": None}

    sample_size = min(120, X_sample.shape[0])
    sampled = X_sample.sample(n=sample_size, random_state=42).reset_index(drop=True)
    violations = 0
    for _, row in sampled.iterrows():
        price_range = np.linspace(float(row[price_col]) * 0.6, float(row[price_col]) * 1.9, 9)
        scenario_rows = pd.DataFrame([row.to_dict() for _ in range(len(price_range))])
        scenario_rows[price_col] = price_range
        probs = model.predict_proba(scenario_rows[FEATURE_COLUMNS])[:, 1]
        if not all(probs[index] >= probs[index + 1] - 1e-6 for index in range(len(probs) - 1)):
            violations += 1
    compliance = 1.0 - (violations / max(sample_size, 1))
    return {
        "status": "PASS" if compliance >= 0.95 else "FAIL",
        "samples": sample_size,
        "violations": violations,
        "monotonicity_compliance": round(float(compliance), 4),
    }


def _prepare_real_base_rows(real_behavior_frame: pd.DataFrame, seed: int) -> pd.DataFrame:
    if real_behavior_frame.empty:
        return pd.DataFrame(
            columns=[
                *FEATURE_COLUMNS,
                TARGET_COLUMN,
                "sample_weight",
                "source",
                "source_dataset",
                "data_source",
                "event_date",
                "negative_source",
            ]
        )

    working = real_behavior_frame.copy()
    working = working.loc[working[TARGET_COLUMN].isin([0, 1])].copy()
    if working.empty:
        return pd.DataFrame()

    sample_ratio = min(1.0, MAX_REAL_BASE_ROWS / max(float(working.shape[0]), 1.0))
    if sample_ratio < 1.0:
        sampled_parts: list[pd.DataFrame] = []
        group_columns = ["source_dataset", "customer_type", TARGET_COLUMN]
        for index, (_, group) in enumerate(working.groupby(group_columns, dropna=False)):
            sample_size = max(1, int(round(group.shape[0] * sample_ratio)))
            sample_size = min(sample_size, group.shape[0])
            if sample_size >= group.shape[0]:
                sampled_parts.append(group)
            else:
                sampled_parts.append(group.sample(n=sample_size, random_state=seed + index))
        working = pd.concat(sampled_parts, ignore_index=True)
        if working.shape[0] > MAX_REAL_BASE_ROWS:
            working = working.sample(n=MAX_REAL_BASE_ROWS, random_state=seed).reset_index(drop=True)

    group_counts = working["product_group"].fillna("general").astype(str).value_counts()
    popularity_lookup = {}
    if not group_counts.empty:
        min_count = float(group_counts.min())
        max_count = float(group_counts.max())
        span = max(max_count - min_count, 1.0)
        popularity_lookup = {
            product_group: (float(count) - min_count) / span
            for product_group, count in group_counts.items()
        }

    def _real_purchase_count(row: pd.Series) -> float:
        frequency = float(row.get("customer_frequency", 0.0) or 0.0)
        quantity = float(row.get("quantity", 1.0) or 1.0)
        recency_days = float(row.get("recency_days", 30.0) or 30.0)
        estimate = (frequency * 34.0) + max(0.0, quantity - 1.0) * 0.16 + max(0.0, 35.0 - recency_days) * 0.02
        return float(np.clip(estimate, 0.0, 8.0))

    feature_rows: list[dict[str, Any]] = []
    for row in working.to_dict(orient="records"):
        product_group = str(row.get("product_group") or "general")
        source_dataset = str(row.get("source_dataset") or row.get("dataset_source") or "unknown")
        normalized_category = str(row.get("category_l1") or row.get("category_l2") or product_group)
        popularity = float(popularity_lookup.get(product_group, 0.28))
        negative_source = str(row.get("negative_source") or "")
        social_proof = 0.12 + (popularity * 0.38)
        scarcity_index = 0.08 + (popularity * 0.22)
        if negative_source == "abandoned_cart":
            social_proof *= 0.7
        elif negative_source == "session_exposure":
            social_proof *= 0.82
        consideration_friction = 0.07
        normalized_category_text = normalized_category.lower()
        if any(token in normalized_category_text for token in ("electronic", "laptop", "phone", "informatica")):
            consideration_friction = 0.09
        elif any(token in normalized_category_text for token in ("beauty", "care", "food", "essential")):
            consideration_friction = 0.03
        frequency = float(row.get("customer_frequency", 0.0) or 0.0)
        recency_days = float(row.get("recency_days", 30.0) or 30.0)
        deal_hunger = float(np.clip((float(row.get("discount", 0.0) or 0.0) / 30.0) * 0.45 + float(row.get("price_sensitivity_score", 0.55) or 0.55) * 0.55, 0.12, 0.88))
        satisfaction = float(np.clip(0.46 + min(frequency, 4.0) * 0.035 - min(recency_days, 90.0) * 0.0012, 0.34, 0.72))

        feature_row = build_base_feature_row(
            price=row.get("price"),
            discount=row.get("discount"),
            customer_type=row.get("customer_type"),
            budget=row.get("budget"),
            reference_price=row.get("price_anchor"),
            product_name=product_group,
            product_category=row.get("category_l2") or product_group,
            social_proof=social_proof,
            scarcity_index=scarcity_index,
            seasonal_multiplier=1.0,
            consideration_friction=consideration_friction,
            purchase_count=_real_purchase_count(pd.Series(row)),
            satisfaction=satisfaction,
            deal_hunger=deal_hunger,
            price_sensitivity=row.get("price_sensitivity_score"),
        )
        label = int(row.get(TARGET_COLUMN, 0))
        sample_weight = REAL_BASE_SAMPLE_WEIGHT
        if label == 1:
            if source_dataset in {"olist", "online_retail"}:
                sample_weight *= 0.72
            elif source_dataset in {"retailrocket", "yoochoose"}:
                sample_weight *= 0.88
            else:
                sample_weight *= 0.82
        else:
            sample_weight *= 1.18
            if negative_source == "abandoned_cart":
                sample_weight *= 1.38
            elif negative_source in {"session_exposure", "clicked_not_bought"}:
                sample_weight *= 1.24
        if str(row.get("data_source") or row.get("dataset_source") or "") == "category_expansion":
            sample_weight *= 0.42 if label == 1 else 0.58
        feature_rows.append(
            {
                **feature_row,
                TARGET_COLUMN: label,
                "sample_weight": round(float(sample_weight), 4),
                "source": "real",
                "source_dataset": source_dataset,
                "data_source": str(row.get("data_source") or row.get("dataset_source") or "unknown"),
                "event_date": row.get("event_date"),
                "negative_source": negative_source or None,
            }
        )

    real_rows = pd.DataFrame(feature_rows)
    real_rows = _rebalance_buy_rate(real_rows, target_buy_rate=TARGET_REAL_BASE_BUY_RATE, seed=seed)
    return real_rows


def _augment_behavior_with_category_expansion(
    behavior_frame: pd.DataFrame,
    category_expansion_catalog: pd.DataFrame,
    *,
    seed: int,
) -> tuple[pd.DataFrame, int]:
    if category_expansion_catalog.empty:
        return behavior_frame, 0

    rng = np.random.default_rng(seed)
    working = category_expansion_catalog.copy()
    working = working.loc[
        working["semantic_category"].astype(str).isin(["sports_outdoor", "office_school", "baby_kids"])
    ].copy()
    if working.empty:
        return behavior_frame, 0

    base_date = pd.Timestamp("2024-06-01")
    customer_type_pools = {
        "sports_outdoor": ("deal_hunter", "trend_chaser", "aspirational_buyer", "careful_planner"),
        "office_school": ("careful_planner", "essentials_guardian", "deal_hunter", "aspirational_buyer"),
        "baby_kids": ("careful_planner", "brand_loyalist", "essentials_guardian", "quality_seeker"),
    }
    category_l1_map = {
        "sports_outdoor": "sports",
        "office_school": "office",
        "baby_kids": "baby",
    }

    rows: list[dict[str, Any]] = []
    picked = (
        working.sort_values(
            ["organic_discovery_score", "quality_score", "popularity_score"],
            ascending=False,
        )
        .groupby("semantic_category", as_index=False, group_keys=False)
        .head(20)
        .reset_index(drop=True)
    )

    for index, row in picked.iterrows():
        semantic_category = str(row.get("semantic_category") or "general")
        customer_types = customer_type_pools.get(
            semantic_category,
            ("careful_planner", "deal_hunter", "trend_chaser", "quality_seeker"),
        )
        base_price = float(row.get("base_price") or row.get("price_anchor") or 25.0)
        base_discount = float(row.get("base_discount") or 0.0)
        price_anchor = float(row.get("price_anchor") or base_price)
        popularity = float(row.get("popularity_score") or 0.5)
        quality = float(row.get("quality_score") or 0.6)
        review_score = float(row.get("review_score") or 0.6)
        trust_score = float(row.get("brand_trust_score") or 0.6)
        product_name = str(row.get("product_name") or row.get("product_group") or semantic_category)
        raw_category = str(row.get("category") or row.get("category_label") or semantic_category)

        templates = [
            {
                "customer_type": customer_types[0],
                "buy": 1,
                "budget_multiplier": 1.72,
                "discount_bonus": 4.0,
                "frequency": 0.18,
                "recency_days": 11.0,
                "negative_source": None,
            },
            {
                "customer_type": customer_types[1],
                "buy": 0,
                "budget_multiplier": 1.08,
                "discount_bonus": 0.0,
                "frequency": 0.1,
                "recency_days": 19.0,
                "negative_source": "clicked_not_bought",
            },
            {
                "customer_type": customer_types[2],
                "buy": 0,
                "budget_multiplier": 0.84,
                "discount_bonus": 0.0,
                "frequency": 0.08,
                "recency_days": 26.0,
                "negative_source": "session_exposure",
            },
            {
                "customer_type": customer_types[3],
                "buy": 0,
                "budget_multiplier": 0.96,
                "discount_bonus": 0.0,
                "frequency": 0.09,
                "recency_days": 21.0,
                "negative_source": "abandoned_cart",
            },
        ]

        for template_index, template in enumerate(templates):
            quantity = 1.0
            budget = max(18.0, base_price * float(template["budget_multiplier"]) + rng.normal(0.0, base_price * 0.08))
            discount = float(np.clip(base_discount + float(template["discount_bonus"]) + rng.normal(0.0, 1.6), 0.0, 20.0))
            effective_price = base_price * (1 - discount / 100)
            price_gap = (effective_price - price_anchor) / max(price_anchor, 1.0)
            price_sensitivity = float(
                np.clip(
                    0.34
                    + max(0.0, 0.7 - trust_score) * 0.16
                    + max(0.0, 0.68 - review_score) * 0.1
                    + (0.18 if semantic_category == "office_school" else 0.12 if semantic_category == "sports_outdoor" else 0.08),
                    0.18,
                    0.92,
                )
            )
            rows.append(
                {
                    "customer_key": f"cx-{semantic_category}-{index}-{template_index}",
                    "price": round(base_price, 2),
                    "discount": round(discount, 2),
                    "customer_type": str(template["customer_type"]),
                    "budget": round(float(budget), 2),
                    "buy": int(template["buy"]),
                    "source_dataset": str(row.get("source_dataset") or "category_expansion"),
                    "dataset_source": "category_expansion",
                    "product_group": product_name,
                    "category_l1": category_l1_map.get(semantic_category, semantic_category),
                    "category_l2": semantic_category,
                    "customer_frequency": float(template["frequency"]),
                    "avg_order_value": round(float(effective_price * quantity), 2),
                    "recency_days": float(template["recency_days"]),
                    "price_gap": round(float(price_gap), 4),
                    "quantity": quantity,
                    "price_anchor": round(price_anchor, 2),
                    "price_sensitivity_score": round(price_sensitivity, 4),
                    "event_date": base_date + pd.Timedelta(days=index + template_index),
                    "negative_source": template["negative_source"],
                    "data_source": "category_expansion",
                    "raw_category": raw_category,
                    "review_score": review_score,
                    "brand_trust_score": trust_score,
                    "quality_score": quality,
                    "popularity_score": popularity,
                }
            )

    if not rows:
        return behavior_frame, 0

    augmented = pd.concat([behavior_frame.copy(), pd.DataFrame(rows)], ignore_index=True, sort=False)
    return augmented, len(rows)


def _prepare_supervised_rows(supervised_rows: pd.DataFrame) -> pd.DataFrame:
    if supervised_rows.empty:
        return pd.DataFrame(
            columns=[
                *FEATURE_COLUMNS,
                TARGET_COLUMN,
                "sample_weight",
                "source",
                "source_dataset",
                "data_source",
                "event_date",
                "negative_source",
            ]
        )

    working = supervised_rows.copy()
    if not set(FEATURE_COLUMNS).issubset(working.columns):
        working = enrich_feedback_frame(working)

    working["sample_weight"] = working.get("sample_weight", SUPERVISED_REAL_SAMPLE_WEIGHT)
    working["source"] = "supervised"
    working["source_dataset"] = working.get("source_dataset", "supervised")
    working["data_source"] = working.get("data_source", working.get("label_type", "real_augmented"))
    if "event_date" not in working.columns:
        working["event_date"] = pd.Timestamp(datetime.now(timezone.utc).date())
    working["negative_source"] = working.get("negative_source", None)
    required_columns = [
        *FEATURE_COLUMNS,
        TARGET_COLUMN,
        "sample_weight",
        "source",
        "source_dataset",
        "data_source",
        "event_date",
        "negative_source",
    ]
    return working[required_columns].copy()


def _prepare_training_frame(
    data_dir: Path,
    seed: int,
    real_behavior_frame: pd.DataFrame,
    *,
    allow_synthetic: bool,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    dataset_payload = generate_all_datasets(data_dir, base_seed=seed)
    frames: list[pd.DataFrame] = []

    real_base_rows = _prepare_real_base_rows(real_behavior_frame, seed)
    if not real_base_rows.empty:
        frames.append(real_base_rows)

    supervised_rows = _prepare_supervised_rows(load_supervised_rows())
    if not supervised_rows.empty:
        frames.append(supervised_rows)

    if allow_synthetic:
        synthetic_rows = pd.read_csv(dataset_payload["master_path"])
        synthetic_rows["sample_weight"] = SYNTHETIC_BASE_SAMPLE_WEIGHT
        synthetic_rows["source"] = "synthetic"
        synthetic_rows["source_dataset"] = "synthetic"
        synthetic_rows["data_source"] = synthetic_rows.get("data_source", "synthetic")
        synthetic_rows["event_date"] = pd.Timestamp("2024-01-01")
        synthetic_rows["negative_source"] = None
        frames.append(
            synthetic_rows[
                [
                    *FEATURE_COLUMNS,
                    TARGET_COLUMN,
                    "sample_weight",
                    "source",
                    "source_dataset",
                    "data_source",
                    "event_date",
                    "negative_source",
                ]
            ].copy()
        )

    if not frames:
        return pd.DataFrame(), dataset_payload

    dataset = pd.concat(frames, ignore_index=True, sort=False)
    dataset["event_date"] = pd.to_datetime(dataset["event_date"], errors="coerce")
    return dataset, dataset_payload


def load_training_data(
    data_dir: Path,
    seed: int,
    real_behavior_frame: pd.DataFrame,
    *,
    allow_synthetic: bool = False,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    dataset, dataset_payload = _prepare_training_frame(
        data_dir,
        seed,
        real_behavior_frame,
        allow_synthetic=allow_synthetic,
    )
    if allow_synthetic:
        return dataset, dataset_payload

    real_df = dataset[dataset["data_source"].astype(str) != "synthetic"].copy()
    if len(real_df) < 500:
        raise ValueError(
            f"Only {len(real_df)} real rows found. Cannot train the final model without at least 500 real rows. "
            "Use allow_synthetic=True only for pretraining. Add more real data or check your data pipeline."
        )
    return real_df, dataset_payload


def time_based_split(df: pd.DataFrame, cutoff_date: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    working = df.copy()
    working["event_date"] = pd.to_datetime(working["event_date"], errors="coerce")
    cutoff = pd.to_datetime(cutoff_date)
    train = working[working["event_date"] < cutoff].copy()
    test = working[working["event_date"] >= cutoff].copy()
    return train, test


def run_scenario_sanity_tests(model: Pipeline) -> dict[str, Any]:
    base = build_base_feature_row(
        price=139,
        discount=0,
        customer_type="careful_planner",
        budget=420,
        reference_price=160,
        product_name="Everyday Headphones",
        product_category="electronics",
        social_proof=0.18,
        scarcity_index=0.12,
        seasonal_multiplier=1.0,
        consideration_friction=0.08,
        purchase_count=0,
        satisfaction=0.52,
        deal_hunger=0.44,
        price_sensitivity=0.66,
    )
    discount_case = dict(base)
    discount_case["discount"] = 20
    discount_case["price"] = 139
    premium_case = dict(base)
    premium_case["price"] = 349

    base_prob = float(model.predict_proba(pd.DataFrame([base])[FEATURE_COLUMNS])[0][1])
    discount_prob = float(model.predict_proba(pd.DataFrame([discount_case])[FEATURE_COLUMNS])[0][1])
    premium_prob = float(model.predict_proba(pd.DataFrame([premium_case])[FEATURE_COLUMNS])[0][1])

    return {
        "discount_lift": round(discount_prob - base_prob, 4),
        "price_drop": round(base_prob - premium_prob, 4),
        "passes_discount_direction": bool(discount_prob >= base_prob),
        "passes_price_direction": bool(premium_prob <= base_prob),
    }


def evaluate_realism(model: ProbabilityCalibratedModel, X_test: pd.DataFrame, y_test: pd.Series) -> dict[str, Any]:
    probs = model.predict_proba(X_test)[:, 1]
    brier = brier_score_loss(y_test, probs)
    fraction_pos, mean_pred = calibration_curve(y_test, probs, n_bins=10)
    sanity = run_scenario_sanity_tests(model)
    monotonicity = monotonicity_audit(model, X_test)
    return {
        "brier_score": round(float(brier), 4),
        "calibration": {
            "fraction_positive": fraction_pos.tolist(),
            "mean_predicted": mean_pred.tolist(),
        },
        "sanity_tests": sanity,
        "monotonicity_audit": monotonicity,
    }


def _time_split_with_fallback(dataset: pd.DataFrame, seed: int) -> tuple[pd.DataFrame, pd.DataFrame, str, str]:
    original = dataset.copy().reset_index(drop=True)
    working = dataset.copy()
    working["event_date"] = pd.to_datetime(working["event_date"], errors="coerce")
    working = working.dropna(subset=["event_date"]).sort_values("event_date").reset_index(drop=True)
    if working.empty:
        fallback_source = original.copy()
        train_df, test_df = train_test_split(
            fallback_source,
            test_size=0.2,
            random_state=seed,
            stratify=fallback_source[TARGET_COLUMN],
        )
        return (
            train_df.copy(),
            test_df.copy(),
            "undated",
            "stratified_full_dataset_fallback",
        )

    unique_dates = working["event_date"].dt.normalize().sort_values().unique()
    if len(unique_dates) >= 3:
        start_index = max(1, int(len(unique_dates) * 0.65))
        end_index = max(start_index + 1, min(len(unique_dates) - 1, int(len(unique_dates) * 0.9)))
        for cutoff_index in range(start_index, end_index + 1):
            cutoff_date = pd.Timestamp(unique_dates[cutoff_index])
            train_df, test_df = time_based_split(working, cutoff_date.isoformat())
            if (
                not train_df.empty
                and not test_df.empty
                and train_df[TARGET_COLUMN].nunique() > 1
                and test_df[TARGET_COLUMN].nunique() > 1
                and train_df.shape[0] >= MIN_HOLDOUT_TRAIN_ROWS
                and test_df.shape[0] >= MIN_HOLDOUT_TEST_ROWS
            ):
                return train_df, test_df, cutoff_date.date().isoformat(), "time_based_real_holdout"

    split_index = max(1, int(len(working) * 0.8))
    split_index = min(split_index, len(working) - 1)
    train_df = working.iloc[:split_index].copy()
    test_df = working.iloc[split_index:].copy()
    if (
        train_df[TARGET_COLUMN].nunique() > 1
        and test_df[TARGET_COLUMN].nunique() > 1
        and train_df.shape[0] >= MIN_HOLDOUT_TRAIN_ROWS
        and test_df.shape[0] >= MIN_HOLDOUT_TEST_ROWS
    ):
        return train_df, test_df, pd.to_datetime(test_df["event_date"].min()).date().isoformat(), "time_based_order_fallback"

    fallback_source = working if working.shape[0] >= (MIN_HOLDOUT_TRAIN_ROWS + MIN_HOLDOUT_TEST_ROWS) else original
    train_df, test_df = train_test_split(
        fallback_source,
        test_size=0.2,
        random_state=seed,
        stratify=fallback_source[TARGET_COLUMN],
    )
    return (
        train_df.copy(),
        test_df.copy(),
        (
            pd.to_datetime(test_df["event_date"], errors="coerce").dropna().min().date().isoformat()
            if "event_date" in test_df.columns and pd.to_datetime(test_df["event_date"], errors="coerce").notna().any()
            else "undated"
        ),
        "stratified_fallback_after_time_split_failure",
    )


def train_model(
    data_dir: Path,
    model_dir: Path,
    seed: int = 42,
    cached_behavior_layer: BehaviorIntelligenceLayer | None = None,
    cached_recommendation_knowledge: RecommendationKnowledge | None = None,
    reuse_cached_behavior_layer: bool = False,
    allow_synthetic: bool = False,
) -> dict[str, Any]:
    real_data_root = data_dir.parent if data_dir.name == "generated" else data_dir
    real_behavior_payload = load_real_behavior_payload(real_data_root)
    category_expansion_catalog = load_category_expansion_catalog(real_data_root)
    augmented_behavior_frame, category_expansion_training_rows = _augment_behavior_with_category_expansion(
        real_behavior_payload.behavior_frame,
        category_expansion_catalog,
        seed=seed,
    )
    dataset, dataset_payload = load_training_data(
        data_dir,
        seed,
        augmented_behavior_frame,
        allow_synthetic=allow_synthetic,
    )

    if reuse_cached_behavior_layer and cached_behavior_layer and cached_behavior_layer.enabled:
        behavior_layer = cached_behavior_layer
        if cached_recommendation_knowledge and cached_recommendation_knowledge.enabled:
            recommendation_knowledge = cached_recommendation_knowledge
        else:
            recommendation_knowledge = build_recommendation_knowledge(
                augmented_behavior_frame,
                esci_examples=real_behavior_payload.get_auxiliary_frame("amazon_esci_examples"),
                esci_products=real_behavior_payload.get_auxiliary_frame("amazon_esci_products"),
                esci_sources=real_behavior_payload.get_auxiliary_frame("amazon_esci_sources"),
                amazon_m2_stats=real_behavior_payload.get_auxiliary_frame("amazon_m2_stats"),
                amazon_m2_products=real_behavior_payload.get_auxiliary_frame("amazon_m2_products"),
                coveo_search=real_behavior_payload.get_auxiliary_frame("coveo_search"),
                coveo_sku_content=real_behavior_payload.get_auxiliary_frame("coveo_sku_content"),
                category_expansion_catalog=category_expansion_catalog,
            )
    else:
        behavior_layer = train_behavior_intelligence_layer(
            augmented_behavior_frame,
            real_behavior_payload.customer_profiles,
            seed=seed,
        )
        recommendation_knowledge = build_recommendation_knowledge(
            augmented_behavior_frame,
            esci_examples=real_behavior_payload.get_auxiliary_frame("amazon_esci_examples"),
            esci_products=real_behavior_payload.get_auxiliary_frame("amazon_esci_products"),
            esci_sources=real_behavior_payload.get_auxiliary_frame("amazon_esci_sources"),
            amazon_m2_stats=real_behavior_payload.get_auxiliary_frame("amazon_m2_stats"),
            amazon_m2_products=real_behavior_payload.get_auxiliary_frame("amazon_m2_products"),
            coveo_search=real_behavior_payload.get_auxiliary_frame("coveo_search"),
            coveo_sku_content=real_behavior_payload.get_auxiliary_frame("coveo_sku_content"),
            category_expansion_catalog=category_expansion_catalog,
        )

    real_data_sources = real_behavior_payload.available_sources
    real_dataset_rows = int(real_behavior_payload.behavior_frame.shape[0])
    real_customer_profiles = int(real_behavior_payload.customer_profiles.shape[0])
    real_data_metrics = real_behavior_payload.source_metrics

    train_df, test_df, holdout_cutoff, holdout_strategy = _time_split_with_fallback(dataset, seed)
    x_test = test_df[FEATURE_COLUMNS]
    y_test = test_df[TARGET_COLUMN].astype(int)
    sample_weight_test = test_df["sample_weight"].astype(float)
    train_core_df, calibration_df = _split_for_calibration(train_df, seed)
    x_train = train_core_df[FEATURE_COLUMNS]
    y_train = train_core_df[TARGET_COLUMN].astype(int)
    sample_weight_train = train_core_df["sample_weight"].astype(float)

    base_pipeline = Pipeline(
        steps=[
            (
                "preprocess",
                ColumnTransformer(
                    transformers=[
                        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
                        ("numeric", "passthrough", NUMERIC_FEATURES),
                    ]
                ),
            ),
            (
                "model",
                RandomForestClassifier(
                    n_estimators=460,
                    max_depth=14,
                    min_samples_split=8,
                    min_samples_leaf=4,
                    class_weight="balanced_subsample",
                    random_state=seed,
                    n_jobs=1,
                ),
            ),
        ]
    )
    base_pipeline.fit(x_train, y_train, model__sample_weight=sample_weight_train)
    model, calibration_metrics = _build_calibrated_model(base_pipeline, calibration_df)

    probabilities = model.predict_proba(x_test)[:, 1]
    raw_probabilities = base_pipeline.predict_proba(x_test)[:, 1]
    predictions = (probabilities >= 0.5).astype(int)
    source_counts = dataset["source"].astype(str).value_counts()
    training_source_counts = dataset["data_source"].astype(str).value_counts()
    simulator_feedback_rows = int(load_feedback_rows().shape[0])
    supervised_feedback_rows = int(load_supervised_rows().shape[0])
    synthetic_rows = int((dataset["data_source"] == "synthetic").sum())
    real_base_rows = int((dataset["source"] == "real").sum())
    supervised_rows = int((dataset["source"] == "supervised").sum())
    realism = evaluate_realism(model, x_test, y_test)

    metrics = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_rows": int(dataset.shape[0]),
        "train_rows": int(x_train.shape[0]),
        "calibration_rows": int(calibration_df.shape[0]),
        "test_rows": int(x_test.shape[0]),
        "holdout_strategy": holdout_strategy,
        "holdout_cutoff_date": holdout_cutoff,
        "scenario_count": int(dataset["scenario"].dropna().nunique()) if "scenario" in dataset.columns else 0,
        "buy_rate": round(float(dataset[TARGET_COLUMN].mean()), 4),
        "accuracy": round(float(accuracy_score(y_test, predictions, sample_weight=sample_weight_test)), 4),
        "precision": round(float(precision_score(y_test, predictions, sample_weight=sample_weight_test, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, predictions, sample_weight=sample_weight_test, zero_division=0)), 4),
        "f1": round(float(f1_score(y_test, predictions, sample_weight=sample_weight_test, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, probabilities, sample_weight=sample_weight_test)), 4),
        "raw_roc_auc": round(float(roc_auc_score(y_test, raw_probabilities, sample_weight=sample_weight_test)), 4),
        "brier_score": realism["brier_score"],
        "calibration": realism["calibration"],
        "calibration_method": calibration_metrics.get("method", "identity"),
        "calibration_metrics": calibration_metrics,
        "sanity_tests": realism["sanity_tests"],
        "monotonicity_audit": realism["monotonicity_audit"],
        "feedback_rows": simulator_feedback_rows,
        "supervised_feedback_rows": supervised_feedback_rows,
        "synthetic_rows": synthetic_rows,
        "real_base_rows": real_base_rows,
        "supervised_rows": supervised_rows,
        "base_model_hybrid_training": bool(synthetic_rows > 0),
        "base_model_source_counts": {source: int(count) for source, count in source_counts.items()},
        "training_data_sources": {source: int(count) for source, count in training_source_counts.items()},
        "base_model_source_weights": {
            "synthetic": SYNTHETIC_BASE_SAMPLE_WEIGHT,
            "real": REAL_BASE_SAMPLE_WEIGHT,
            "supervised": SUPERVISED_REAL_SAMPLE_WEIGHT,
        },
        "feedback_path": str(get_feedback_path()),
        "supervised_feedback_path": str(get_supervised_feedback_path()),
        "base_model_feature_version": FEATURE_VERSION,
        "base_model_features": FEATURE_COLUMNS,
        "real_dataset_rows": real_dataset_rows,
        "real_customer_profiles": real_customer_profiles,
        "category_expansion_training_rows": int(category_expansion_training_rows),
        "real_data_sources": real_data_sources,
        "real_data_metrics": real_data_metrics,
        **behavior_layer.metrics(),
        **recommendation_knowledge.metrics(),
    }

    artifact = {
        "model": model,
        "base_model": base_pipeline,
        "behavior_layer": behavior_layer,
        "recommendation_knowledge": recommendation_knowledge,
        "metrics": metrics,
        "feature_columns": FEATURE_COLUMNS,
        "dataset_catalog": dataset_payload["catalog"],
    }
    model_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(artifact, model_dir / MODEL_FILENAME)
    (model_dir / METRICS_FILENAME).write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return artifact


def pretrain_base_model(
    data_dir: Path,
    model_dir: Path,
    seed: int = 42,
) -> dict[str, Any]:
    return train_model(
        data_dir=data_dir,
        model_dir=model_dir,
        seed=seed,
        allow_synthetic=True,
    )

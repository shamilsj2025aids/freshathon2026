from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from market_engine.customer_types import normalize_customer_family
from market_engine.models.base_features import normalize_product_category

PURCHASE_FEATURES = [
    "price",
    "discount",
    "budget",
    "customer_type",
    "customer_frequency",
    "avg_order_value",
    "recency_days",
    "price_gap",
    "quantity",
    "price_anchor",
    "source_dataset",
]

SENSITIVITY_FEATURES = [
    "budget",
    "customer_type",
    "customer_frequency",
    "avg_order_value",
    "recency_days",
    "price_gap",
    "discount",
    "price_anchor",
]

SEGMENT_FEATURES = [
    "avg_order_value",
    "avg_price",
    "customer_frequency",
    "discount_affinity",
    "recency_days",
    "price_sensitivity_score",
    "quantity_mean",
]

MAX_BEHAVIOR_TRAIN_ROWS = 220000
MAX_PROFILE_TRAIN_ROWS = 140000


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _safe_quantile(series: pd.Series, quantile: float, default: float) -> float:
    if series.empty:
        return default
    return float(series.quantile(quantile))


def _sample_frame(frame: pd.DataFrame, *, max_rows: int, group_columns: list[str], seed: int) -> pd.DataFrame:
    if frame.empty or frame.shape[0] <= max_rows:
        return frame.copy()

    sample_ratio = min(1.0, max_rows / max(float(frame.shape[0]), 1.0))
    sampled_parts: list[pd.DataFrame] = []
    for index, (_, group) in enumerate(frame.groupby(group_columns, dropna=False)):
        sample_size = max(1, int(round(group.shape[0] * sample_ratio)))
        sample_size = min(sample_size, group.shape[0])
        if sample_size >= group.shape[0]:
            sampled_parts.append(group)
        else:
            sampled_parts.append(group.sample(n=sample_size, random_state=seed + index))

    sampled = pd.concat(sampled_parts, ignore_index=True)
    if sampled.shape[0] > max_rows:
        sampled = sampled.sample(n=max_rows, random_state=seed).reset_index(drop=True)
    return sampled


CONVERSION_CEILINGS = {
    ("electronics", "premium"): 0.028,
    ("electronics", "mid"): 0.055,
    ("electronics", "budget"): 0.09,
    ("fashion_accessories", "premium"): 0.04,
    ("fashion_accessories", "mid"): 0.075,
    ("fashion_accessories", "budget"): 0.12,
    ("home_living", "premium"): 0.035,
    ("home_living", "mid"): 0.07,
    ("home_living", "budget"): 0.095,
    ("essentials", "any"): 0.1,
    ("beauty_personal_care", "any"): 0.09,
    ("sports_outdoor", "premium"): 0.04,
    ("sports_outdoor", "mid"): 0.075,
    ("sports_outdoor", "budget"): 0.115,
    ("office_school", "premium"): 0.048,
    ("office_school", "mid"): 0.088,
    ("office_school", "budget"): 0.13,
    ("baby_kids", "premium"): 0.045,
    ("baby_kids", "mid"): 0.078,
    ("baby_kids", "budget"): 0.1,
    ("default", "default"): 0.06,
}

TRAFFIC_TYPE_MULTIPLIERS = {
    "cold": 1.0,
    "warm": 1.2,
    "retargeted": 1.5,
}

PREMIUM_PRODUCT_ANCHORS = {
    "macbook": 1299.0,
    "iphone": 999.0,
    "ipad": 699.0,
    "samsung galaxy": 899.0,
    "galaxy book": 1099.0,
    "thinkpad": 1199.0,
    "xps": 1299.0,
    "surface laptop": 1199.0,
    "sony wh": 349.0,
    "dyson": 499.0,
}

RECOGNIZED_BRAND_TOKENS = {
    "apple",
    "samsung",
    "sony",
    "lenovo",
    "dell",
    "hp",
    "acer",
    "asus",
    "xiaomi",
    "oneplus",
    "google",
    "belkin",
    "anker",
    "logitech",
    "dyson",
    "msi",
    "bose",
}


def _price_band(effective_price: float) -> str:
    if effective_price >= 240:
        return "premium"
    if effective_price >= 90:
        return "mid"
    return "budget"


def _normalize_traffic_type(value: Any) -> str:
    normalized = str(value or "cold").strip().lower()
    if normalized in {"warm", "retargeted"}:
        return normalized
    return "cold"


def _premium_anchor_for_product(product_name: str) -> float | None:
    lowered = str(product_name or "").lower()
    for token, anchor in PREMIUM_PRODUCT_ANCHORS.items():
        if token in lowered:
            return float(anchor)
    return None


def has_recognized_brand(value: str) -> bool:
    lowered = str(value or "").lower()
    return any(token in lowered for token in RECOGNIZED_BRAND_TOKENS)


def apply_conversion_ceiling(raw_prob: float, category_l1: str, price_band: str) -> float:
    ceiling = CONVERSION_CEILINGS.get(
        (category_l1, price_band),
        CONVERSION_CEILINGS.get((category_l1, "any"), CONVERSION_CEILINGS[("default", "default")]),
    )
    return float(min(raw_prob, ceiling))


def compute_contextual_cap(
    *,
    category: str,
    price_band: str,
    traffic_type: str,
    category_baseline: float | None = None,
    trust_score: float = 0.0,
    review_score: float = 0.0,
    recognized_brand: bool = False,
) -> float:
    base_ceiling = CONVERSION_CEILINGS.get(
        (category, price_band),
        CONVERSION_CEILINGS.get((category, "any"), CONVERSION_CEILINGS[("default", "default")]),
    )
    traffic_multiplier = TRAFFIC_TYPE_MULTIPLIERS.get(
        _normalize_traffic_type(traffic_type),
        TRAFFIC_TYPE_MULTIPLIERS["cold"],
    )
    empirical_cap = max(
        base_ceiling * 0.9,
        min(0.2, float(category_baseline or base_ceiling) * 1.15),
    )
    signal_bonus = 0.0
    if category == "electronics":
        signal_bonus += max(0.0, trust_score - 0.62) * 0.06
        signal_bonus += max(0.0, review_score - 0.6) * 0.05
        if recognized_brand and price_band == "premium":
            signal_bonus += 0.015
        elif recognized_brand:
            signal_bonus += 0.01
    elif category in {"beauty_personal_care", "essentials"}:
        signal_bonus += max(0.0, review_score - 0.68) * 0.03
    elif category == "sports_outdoor":
        signal_bonus += max(0.0, review_score - 0.58) * 0.04
        signal_bonus += max(0.0, trust_score - 0.56) * 0.03
        if recognized_brand:
            signal_bonus += 0.008
    elif category == "office_school":
        signal_bonus += max(0.0, review_score - 0.6) * 0.035
        signal_bonus += max(0.0, trust_score - 0.58) * 0.03
    elif category == "baby_kids":
        signal_bonus += max(0.0, review_score - 0.62) * 0.045
        signal_bonus += max(0.0, trust_score - 0.62) * 0.045
        if recognized_brand:
            signal_bonus += 0.01
    cap = min(base_ceiling * traffic_multiplier + signal_bonus, empirical_cap + signal_bonus)
    return _clip(cap, 0.01, 0.24)


def apply_discount_effect(
    base_prob: float,
    discount_pct: float,
    category: str,
    curves: dict[str, dict[str, float]],
) -> float:
    curve = curves.get(category, {})
    coef = float(curve.get("discount_coef", 0.6))
    discount_effect = coef * np.log1p(max(discount_pct, 0.0))
    return float(np.clip(base_prob * (1 + discount_effect / 100), 0.0, 1.0))


@dataclass(slots=True)
class BehaviorCalibrationLayer:
    baseline_buy_rate_by_type: dict[str, float] = field(default_factory=dict)
    price_anchor_by_type: dict[str, float] = field(default_factory=dict)
    price_elasticity_by_type: dict[str, float] = field(default_factory=dict)
    purchase_frequency_by_type: dict[str, float] = field(default_factory=dict)
    discount_uplift_by_type: dict[str, float] = field(default_factory=dict)
    discount_curves_by_category: dict[str, dict[str, float]] = field(default_factory=dict)
    category_price_baseline: dict[str, float] = field(default_factory=dict)
    category_price_anchor: dict[str, float] = field(default_factory=dict)
    traffic_type_multipliers: dict[str, float] = field(default_factory=lambda: dict(TRAFFIC_TYPE_MULTIPLIERS))
    global_buy_rate: float = 0.0

    def calibration_adjustment(
        self,
        customer_type: str,
        *,
        effective_price: float,
        discount: float,
        behavior_probability: float,
        price_sensitivity: float,
    ) -> float:
        customer_type = normalize_customer_family(customer_type)
        baseline = self.baseline_buy_rate_by_type.get(customer_type, self.global_buy_rate or 0.5)
        anchor = self.price_anchor_by_type.get(customer_type, max(effective_price, 1.0))
        elasticity = self.price_elasticity_by_type.get(customer_type, 0.45)
        discount_uplift = self.discount_uplift_by_type.get(customer_type, 0.16)

        price_gap = (effective_price - anchor) / max(anchor, 1.0)
        expected_rate = baseline - (price_gap * elasticity) + ((discount / 100) * discount_uplift)
        adjustment = (expected_rate - behavior_probability) * (0.18 + (price_sensitivity * 0.22))
        return _clip(adjustment, -0.12, 0.12)

    def estimate_demand(
        self,
        *,
        effective_price: float,
        discount: float,
        customer_mix: dict[str, float] | None = None,
    ) -> float:
        mix = customer_mix or {"budget": 0.4, "premium": 0.23, "impulsive": 0.37}
        demand = 0.0
        for raw_customer_type, weight in mix.items():
            customer_type = normalize_customer_family(raw_customer_type)
            baseline = self.baseline_buy_rate_by_type.get(customer_type, self.global_buy_rate or 0.5)
            anchor = self.price_anchor_by_type.get(customer_type, max(effective_price, 1.0))
            elasticity = self.price_elasticity_by_type.get(customer_type, 0.45)
            discount_uplift = self.discount_uplift_by_type.get(customer_type, 0.16)
            price_gap = (effective_price - anchor) / max(anchor, 1.0)
            segment_rate = baseline - (price_gap * elasticity) + ((discount / 100) * discount_uplift)
            demand += _clip(segment_rate, 0.02, 0.98) * weight
        return _clip(demand, 0.02, 0.98)

    def contextual_probability_cap(
        self,
        *,
        raw_probability: float,
        category: str,
        price_band: str,
        traffic_type: str,
    ) -> float:
        baseline_key = f"{category}|{price_band}"
        category_baseline = self.category_price_baseline.get(
            baseline_key,
            self.category_price_baseline.get(f"{category}|any", self.global_buy_rate or 0.05),
        )
        cap = compute_contextual_cap(
            category=category,
            price_band=price_band,
            traffic_type=traffic_type,
            category_baseline=category_baseline,
        )
        return _clip(min(raw_probability, cap), 0.01, 0.3)

    def suspicious_price_penalty(
        self,
        *,
        product_name: str,
        category: str,
        effective_price: float,
    ) -> float:
        premium_anchor = _premium_anchor_for_product(product_name)
        if premium_anchor is None:
            premium_anchor = self.category_price_anchor.get(category)
        if premium_anchor is None or premium_anchor <= 0:
            return 0.0
        if category != "electronics" and premium_anchor < 250:
            return 0.0
        price_ratio = effective_price / premium_anchor
        if price_ratio >= 0.78:
            return 0.0
        return _clip((0.78 - price_ratio) * 0.42, 0.0, 0.22)


@dataclass(slots=True)
class BehaviorIntelligenceLayer:
    enabled: bool
    purchase_model: Pipeline | None = None
    price_sensitivity_model: Pipeline | None = None
    segment_model: Pipeline | None = None
    segment_mapping: dict[int, str] = field(default_factory=dict)
    calibration: BehaviorCalibrationLayer = field(default_factory=BehaviorCalibrationLayer)
    real_dataset_rows: int = 0
    real_customer_profiles: int = 0
    behavior_training_rows: int = 0
    profile_training_rows: int = 0
    available_sources: list[str] = field(default_factory=list)
    segment_insights: dict[str, dict[str, float]] = field(default_factory=dict)
    synthetic_engine_weight: float = 0.58
    real_behavior_weight: float = 0.42

    def batch_predict(self, agent_rows: pd.DataFrame, product: dict[str, Any]) -> pd.DataFrame:
        if agent_rows.empty:
            return pd.DataFrame(
                columns=[
                    "inferred_segment",
                    "behavior_probability",
                    "price_sensitivity",
                    "calibration_adjustment",
                ]
            )

        if not self.enabled or not self.purchase_model:
            default_segments = agent_rows["customer_type"].astype(str).map(normalize_customer_family)
            default_sensitivity = agent_rows["price_sensitivity"].astype(float).clip(0.05, 0.95)
            return pd.DataFrame(
                {
                    "inferred_segment": default_segments,
                    "behavior_probability": np.full(agent_rows.shape[0], 0.5),
                    "price_sensitivity": default_sensitivity,
                    "calibration_adjustment": np.zeros(agent_rows.shape[0]),
                },
                index=agent_rows.index,
            )

        profile_frame = self._build_agent_profile_frame(agent_rows, product)
        if self.segment_model:
            cluster_ids = self.segment_model.predict(profile_frame[SEGMENT_FEATURES])
            inferred_segment = pd.Series(cluster_ids, index=agent_rows.index).map(self.segment_mapping).fillna(
                agent_rows["customer_type"].astype(str).map(normalize_customer_family)
            )
        else:
            inferred_segment = agent_rows["customer_type"].astype(str).map(normalize_customer_family)

        purchase_features = self._build_purchase_feature_frame(agent_rows, product, inferred_segment)
        if self.price_sensitivity_model:
            price_sensitivity = pd.Series(
                self.price_sensitivity_model.predict(purchase_features[SENSITIVITY_FEATURES]),
                index=agent_rows.index,
            ).clip(0.05, 0.95)
        else:
            price_sensitivity = agent_rows["price_sensitivity"].astype(float).clip(0.05, 0.95)

        behavior_probability = pd.Series(
            self.purchase_model.predict_proba(purchase_features[PURCHASE_FEATURES])[:, 1],
            index=agent_rows.index,
        ).clip(0.01, 0.99)

        effective_price = float(product["effective_price"])
        product_category = normalize_product_category(
            product_name=str(product.get("product_name") or ""),
            raw_category=str(product.get("product_category") or ""),
        )
        traffic_type = _normalize_traffic_type(product.get("traffic_type"))
        price_band = _price_band(effective_price)
        recognized_brand = has_recognized_brand(str(product.get("product_name") or ""))
        durable_high_ticket = product_category == "electronics" and effective_price >= 320
        baseline = inferred_segment.map(self.calibration.baseline_buy_rate_by_type).fillna(
            self.calibration.global_buy_rate or 0.5
        )
        anchor = inferred_segment.map(self.calibration.price_anchor_by_type).fillna(max(effective_price, 1.0))
        elasticity = inferred_segment.map(self.calibration.price_elasticity_by_type).fillna(0.45)
        discount_uplift = inferred_segment.map(self.calibration.discount_uplift_by_type).fillna(0.16)
        if durable_high_ticket:
            anchor = anchor * 1.45
            elasticity = elasticity * 0.72
            discount_uplift = discount_uplift + 0.04
        price_gap = (effective_price - anchor) / anchor.replace(0, np.nan)
        price_gap = price_gap.fillna(0.0)
        expected_rate = baseline - (price_gap * elasticity) + ((float(product["discount"]) / 100) * discount_uplift)
        discount_curves = getattr(self.calibration, "discount_curves_by_category", {})
        behavior_probability = behavior_probability.map(
            lambda value: apply_discount_effect(
                value,
                float(product.get("discount", 0.0)),
                product_category,
                discount_curves,
            )
        )
        behavior_probability = behavior_probability.map(
            lambda value: self.calibration.contextual_probability_cap(
                raw_probability=value,
                category=product_category,
                price_band=price_band,
                traffic_type=traffic_type,
            )
        )
        cap_value = compute_contextual_cap(
            category=product_category,
            price_band=price_band,
            traffic_type=traffic_type,
            category_baseline=self.calibration.category_price_baseline.get(
                f"{product_category}|{price_band}",
                self.calibration.category_price_baseline.get(f"{product_category}|any", self.calibration.global_buy_rate or 0.05),
            ),
            recognized_brand=recognized_brand,
        )
        suspicious_penalty = self.calibration.suspicious_price_penalty(
            product_name=str(product.get("product_name") or ""),
            category=product_category,
            effective_price=effective_price,
        )
        if suspicious_penalty > 0:
            behavior_probability = behavior_probability * (1 - suspicious_penalty)
        calibration_target = np.minimum(
            np.maximum(expected_rate, behavior_probability),
            cap_value * (1.02 if traffic_type == "cold" else 1.08),
        )
        positive_cap = 0.02 if traffic_type == "cold" else 0.035 if traffic_type == "warm" else 0.05
        calibration_adjustment = (
            (calibration_target - behavior_probability) * (0.08 + (price_sensitivity * 0.12))
        ).clip(-0.08 if durable_high_ticket else -0.1, positive_cap)
        if suspicious_penalty > 0:
            calibration_adjustment = (calibration_adjustment - suspicious_penalty * 0.6).clip(-0.18, 0.08)

        return pd.DataFrame(
            {
                "inferred_segment": inferred_segment.astype(str),
                "behavior_probability": behavior_probability.astype(float),
                "price_sensitivity": price_sensitivity.astype(float),
                "calibration_adjustment": calibration_adjustment.astype(float),
            },
            index=agent_rows.index,
        )

    def infer_customer_segment(self, agent: Any, product: dict[str, Any] | None = None) -> str:
        if not self.enabled or not self.segment_model:
            return normalize_customer_family(getattr(agent, "customer_type", "budget"))

        product = product or {}
        effective_price = float(product.get("effective_price") or product.get("price") or getattr(agent, "reference_price", 100.0))
        anchor = self.calibration.price_anchor_by_type.get(
            normalize_customer_family(getattr(agent, "customer_type", "budget")),
            effective_price,
        )
        frame = pd.DataFrame(
            [
                {
                    "avg_order_value": max(effective_price * 1.25, min(float(getattr(agent, "budget", effective_price * 2.0)) * 0.72, effective_price * 2.2)),
                    "avg_price": effective_price,
                    "customer_frequency": min(float(getattr(agent, "purchase_count", 0)) + 0.35, 12.0),
                    "discount_affinity": _clip(float(getattr(agent, "deal_hunger", 0.5)), 0.0, 1.0),
                    "recency_days": max(1.0, 10.0 + (1 - float(getattr(agent, "satisfaction", 0.5))) * 18.0),
                    "price_sensitivity_score": _clip(float(getattr(agent, "price_sensitivity", 0.5)), 0.05, 0.95),
                    "quantity_mean": 1.0,
                }
            ]
        )
        cluster_id = int(self.segment_model.predict(frame)[0])
        return self.segment_mapping.get(cluster_id, normalize_customer_family(getattr(agent, "customer_type", "budget")))

    def predict_price_sensitivity(self, agent: Any, product: dict[str, Any]) -> float:
        if not self.enabled or not self.price_sensitivity_model:
            return _clip(float(getattr(agent, "price_sensitivity", 0.5)), 0.05, 0.95)

        customer_type = self.infer_customer_segment(agent, product)
        purchase_features = self._build_purchase_features(agent, product, customer_type)
        score = float(self.price_sensitivity_model.predict(purchase_features[SENSITIVITY_FEATURES])[0])
        return _clip(score, 0.05, 0.95)

    def predict_buy_probability(self, agent: Any, product: dict[str, Any]) -> float:
        if not self.enabled or not self.purchase_model:
            return 0.5

        customer_type = self.infer_customer_segment(agent, product)
        purchase_features = self._build_purchase_features(agent, product, customer_type)
        probability = float(self.purchase_model.predict_proba(purchase_features[PURCHASE_FEATURES])[0][1])
        product_category = normalize_product_category(
            product_name=str(product.get("product_name") or ""),
            raw_category=str(product.get("product_category") or ""),
        )
        traffic_type = _normalize_traffic_type(product.get("traffic_type"))
        discount_curves = getattr(self.calibration, "discount_curves_by_category", {})
        probability = apply_discount_effect(
            probability,
            float(product.get("discount", 0.0)),
            product_category,
            discount_curves,
        )
        probability = self.calibration.contextual_probability_cap(
            raw_probability=probability,
            category=product_category,
            price_band=_price_band(float(product["effective_price"])),
            traffic_type=traffic_type,
        )
        suspicious_penalty = self.calibration.suspicious_price_penalty(
            product_name=str(product.get("product_name") or ""),
            category=product_category,
            effective_price=float(product["effective_price"]),
        )
        probability *= 1 - suspicious_penalty
        return _clip(probability, 0.01, 0.99)

    def calibration_adjustment(self, agent: Any, product: dict[str, Any], behavior_probability: float) -> float:
        customer_type = self.infer_customer_segment(agent, product)
        price_sensitivity = self.predict_price_sensitivity(agent, product)
        raw_adjustment = self.calibration.calibration_adjustment(
            customer_type,
            effective_price=float(product["effective_price"]),
            discount=float(product["discount"]),
            behavior_probability=behavior_probability,
            price_sensitivity=price_sensitivity,
        )
        category = normalize_product_category(
            product_name=str(product.get("product_name") or ""),
            raw_category=str(product.get("product_category") or ""),
        )
        traffic_type = _normalize_traffic_type(product.get("traffic_type"))
        positive_cap = 0.02 if traffic_type == "cold" else 0.035 if traffic_type == "warm" else 0.05
        price_band = _price_band(float(product["effective_price"]))
        cap_value = compute_contextual_cap(
            category=category,
            price_band=price_band,
            traffic_type=traffic_type,
            category_baseline=self.calibration.category_price_baseline.get(
                f"{category}|{price_band}",
                self.calibration.category_price_baseline.get(f"{category}|any", self.calibration.global_buy_rate or 0.05),
            ),
            recognized_brand=has_recognized_brand(str(product.get("product_name") or "")),
        )
        if behavior_probability >= cap_value:
            return float(np.clip(raw_adjustment, -0.08, positive_cap * 0.4))
        return float(np.clip(raw_adjustment, -0.08, positive_cap))

    def estimate_demand(self, product: dict[str, Any], price: float | None = None) -> float:
        effective_price = float(price if price is not None else product.get("effective_price", product.get("price", 100.0)))
        category = normalize_product_category(
            product_name=str(product.get("product_name") or ""),
            raw_category=str(product.get("product_category") or ""),
        )
        traffic_type = _normalize_traffic_type(product.get("traffic_type"))
        discount_curves = getattr(self.calibration, "discount_curves_by_category", {})
        demand = self.calibration.estimate_demand(
            effective_price=effective_price,
            discount=float(product.get("discount", 0.0)),
        )
        demand = apply_discount_effect(
            demand,
            float(product.get("discount", 0.0)),
            category,
            discount_curves,
        )
        demand = self.calibration.contextual_probability_cap(
            raw_probability=demand,
            category=category,
            price_band=_price_band(effective_price),
            traffic_type=traffic_type,
        )
        suspicious_penalty = self.calibration.suspicious_price_penalty(
            product_name=str(product.get("product_name") or ""),
            category=category,
            effective_price=effective_price,
        )
        return _clip(demand * (1 - suspicious_penalty), 0.01, 0.99)

    def metrics(self) -> dict[str, Any]:
        return {
            "behavior_model_enabled": self.enabled,
            "real_dataset_rows": self.real_dataset_rows,
            "real_customer_profiles": self.real_customer_profiles,
            "behavior_training_rows": self.behavior_training_rows,
            "profile_training_rows": self.profile_training_rows,
            "behavior_sources": self.available_sources,
            "segment_insights": self.segment_insights,
            "synthetic_engine_weight": self.synthetic_engine_weight,
            "real_behavior_weight": self.real_behavior_weight,
            "baseline_buy_rate": round(self.calibration.global_buy_rate, 4),
        }

    def _build_agent_profile_frame(self, agent_rows: pd.DataFrame, product: dict[str, Any]) -> pd.DataFrame:
        effective_price = float(product.get("effective_price", product.get("price", 100.0)))
        return pd.DataFrame(
            {
                "avg_order_value": np.maximum(
                    effective_price * 1.25,
                    np.minimum(agent_rows["budget"].astype(float) * 0.72, effective_price * 2.2),
                ),
                "avg_price": np.full(agent_rows.shape[0], effective_price),
                "customer_frequency": np.minimum(agent_rows["purchase_count"].astype(float) + 0.35, 12.0),
                "discount_affinity": agent_rows["deal_hunger"].astype(float).clip(0.0, 1.0),
                "recency_days": np.maximum(1.0, 10.0 + (1 - agent_rows["satisfaction"].astype(float)) * 18.0),
                "price_sensitivity_score": agent_rows["price_sensitivity"].astype(float).clip(0.05, 0.95),
                "quantity_mean": np.full(agent_rows.shape[0], 1.0),
            },
            index=agent_rows.index,
        )

    def _build_purchase_feature_frame(
        self,
        agent_rows: pd.DataFrame,
        product: dict[str, Any],
        inferred_segment: pd.Series,
    ) -> pd.DataFrame:
        effective_price = float(product["effective_price"])
        anchors = inferred_segment.map(self.calibration.price_anchor_by_type).fillna(max(effective_price, 1.0))
        purchase_frequency = inferred_segment.map(self.calibration.purchase_frequency_by_type).fillna(0.35)
        avg_order_value = np.maximum(
            anchors.astype(float) * 1.18,
            np.minimum(agent_rows["budget"].astype(float) * 0.78, anchors.astype(float) * 2.4),
        )
        recency_days = np.maximum(
            1.0,
            12.0
            + (1 - agent_rows["satisfaction"].astype(float)) * 22.0
            + agent_rows["purchase_cooldown"].astype(float) * 8.0,
        )
        price_gap = (effective_price - anchors.astype(float)) / anchors.astype(float).replace(0, np.nan)
        price_gap = price_gap.fillna(0.0)
        return pd.DataFrame(
            {
                "price": np.full(agent_rows.shape[0], effective_price),
                "discount": np.full(agent_rows.shape[0], float(product.get("discount", 0.0))),
                "budget": agent_rows["budget"].astype(float),
                "customer_type": inferred_segment.astype(str),
                "customer_frequency": np.minimum(agent_rows["purchase_count"].astype(float) + purchase_frequency.astype(float), 12.0),
                "avg_order_value": avg_order_value.astype(float),
                "recency_days": recency_days.astype(float),
                "price_gap": price_gap.astype(float),
                "quantity": np.full(agent_rows.shape[0], 1.0),
                "price_anchor": anchors.astype(float),
                "source_dataset": np.full(agent_rows.shape[0], "simulation"),
            },
            index=agent_rows.index,
        )

    def _build_purchase_features(self, agent: Any, product: dict[str, Any], customer_type: str) -> pd.DataFrame:
        effective_price = float(product["effective_price"])
        anchor = self.calibration.price_anchor_by_type.get(customer_type, max(effective_price, 1.0))
        purchase_frequency = self.calibration.purchase_frequency_by_type.get(customer_type, 0.35)
        avg_order_value = max(anchor * 1.18, min(float(getattr(agent, "budget", anchor * 2.0)) * 0.78, anchor * 2.4))
        recency_days = max(1.0, 12.0 + (1 - float(getattr(agent, "satisfaction", 0.5))) * 22.0 + float(getattr(agent, "purchase_cooldown", 0)) * 8.0)
        price_gap = (effective_price - anchor) / max(anchor, 1.0)
        return pd.DataFrame(
            [
                {
                    "price": effective_price,
                    "discount": float(product.get("discount", 0.0)),
                    "budget": float(getattr(agent, "budget", avg_order_value * 1.4)),
                    "customer_type": customer_type,
                    "customer_frequency": min(float(getattr(agent, "purchase_count", 0)) + purchase_frequency, 12.0),
                    "avg_order_value": avg_order_value,
                    "recency_days": recency_days,
                    "price_gap": price_gap,
                    "quantity": 1.0,
                    "price_anchor": anchor,
                    "source_dataset": "simulation",
                }
            ]
        )


def _train_segment_model(customer_profiles: pd.DataFrame, seed: int) -> tuple[Pipeline | None, dict[int, str], dict[str, dict[str, float]]]:
    if customer_profiles.empty or customer_profiles.shape[0] < 8:
        return None, {}, {}

    profile_frame = customer_profiles[SEGMENT_FEATURES].copy().fillna(0.0)
    n_clusters = 3 if customer_profiles.shape[0] >= 18 else min(3, customer_profiles.shape[0])
    if n_clusters < 2:
        return None, {}, {}

    segment_model = Pipeline(
        steps=[
            ("scale", StandardScaler()),
            ("cluster", KMeans(n_clusters=n_clusters, n_init=20, random_state=seed)),
        ]
    )
    cluster_labels = segment_model.fit_predict(profile_frame)
    profile_with_cluster = customer_profiles.copy()
    profile_with_cluster["cluster_id"] = cluster_labels

    cluster_summary = (
        profile_with_cluster.groupby("cluster_id", as_index=False)
        .agg(
            avg_order_value=("avg_order_value", "mean"),
            customer_frequency=("customer_frequency", "mean"),
            discount_affinity=("discount_affinity", "mean"),
            price_sensitivity_score=("price_sensitivity_score", "mean"),
        )
        .sort_values("avg_order_value")
        .reset_index(drop=True)
    )

    mapping: dict[int, str] = {}
    if cluster_summary.shape[0] == 2:
        mapping[int(cluster_summary.iloc[0]["cluster_id"])] = "budget"
        mapping[int(cluster_summary.iloc[1]["cluster_id"])] = "premium"
    else:
        mapping[int(cluster_summary.iloc[0]["cluster_id"])] = "budget"
        mapping[int(cluster_summary.iloc[-1]["cluster_id"])] = "premium"
        remaining = [
            int(cluster_id)
            for cluster_id in cluster_summary["cluster_id"].tolist()
            if int(cluster_id) not in mapping
        ]
        for cluster_id in remaining:
            mapping[int(cluster_id)] = "impulsive"

    insights: dict[str, dict[str, float]] = {}
    for cluster_id, segment_name in mapping.items():
        segment_rows = profile_with_cluster.loc[profile_with_cluster["cluster_id"] == cluster_id]
        insights[segment_name] = {
            "avg_order_value": round(float(segment_rows["avg_order_value"].mean()), 2),
            "customer_frequency": round(float(segment_rows["customer_frequency"].mean()), 4),
            "price_sensitivity_score": round(float(segment_rows["price_sensitivity_score"].mean()), 4),
        }

    return segment_model, mapping, insights


def _build_calibration_layer(behavior_frame: pd.DataFrame) -> BehaviorCalibrationLayer:
    if behavior_frame.empty:
        return BehaviorCalibrationLayer()

    grouped = behavior_frame.groupby("customer_type", as_index=False).agg(
        baseline_buy_rate=("buy", "mean"),
        price_anchor=("price_anchor", "median"),
        discount_uplift=("discount", lambda values: float(np.clip(values, 0, None).mean() / 100)),
        purchase_frequency=("customer_frequency", "mean"),
        price_sensitivity_score=("price_sensitivity_score", "mean"),
    )
    elasticity: dict[str, float] = {}
    for customer_type, rows in behavior_frame.groupby("customer_type"):
        price_gap = rows["price_gap"].astype(float)
        buy = rows["buy"].astype(float)
        if price_gap.nunique() >= 2:
            slope = np.polyfit(price_gap, buy, 1)[0]
            elasticity[str(customer_type)] = round(float(np.clip(-slope, 0.08, 1.05)), 4)
        else:
            elasticity[str(customer_type)] = 0.45

    category_curves: dict[str, dict[str, float]] = {}
    category_frame = behavior_frame.copy()
    category_frame["effective_price"] = (
        category_frame["price"].astype(float) * (1 - category_frame["discount"].astype(float) / 100)
    ).clip(lower=0.5)
    category_frame["normalized_category"] = category_frame["product_group"].astype(str).map(
        lambda value: normalize_product_category(raw_category=value)
    )
    category_frame["price_band"] = category_frame["effective_price"].map(_price_band)
    for category, rows in category_frame.groupby("normalized_category"):
        if len(rows) < 50 or rows["buy"].nunique() < 2:
            continue
        X = rows[["discount", "price"]].fillna(0.0).to_numpy()
        y = rows["buy"].astype(int).to_numpy()
        try:
            lr = LogisticRegression(class_weight="balanced", max_iter=500)
            lr.fit(X, y)
            category_curves[str(category)] = {
                "discount_coef": float(lr.coef_[0][0]),
                "price_coef": float(lr.coef_[0][1]),
            }
        except Exception:
            continue

    category_price_baseline: dict[str, float] = {}
    for (category, price_band), rows in category_frame.groupby(["normalized_category", "price_band"]):
        ceiling = apply_conversion_ceiling(1.0, str(category), str(price_band))
        buy_rate = float(rows["buy"].mean())
        category_price_baseline[f"{category}|{price_band}"] = round(
            float(np.clip(min(buy_rate, ceiling * 0.88), 0.01, 0.24)),
            4,
        )

    category_price_anchor = {
        str(category): round(float(rows["effective_price"].median()), 2)
        for category, rows in category_frame.groupby("normalized_category")
        if not rows.empty
    }

    return BehaviorCalibrationLayer(
        baseline_buy_rate_by_type={
            str(row["customer_type"]): round(float(row["baseline_buy_rate"]), 4)
            for _, row in grouped.iterrows()
        },
        price_anchor_by_type={
            str(row["customer_type"]): round(float(row["price_anchor"]), 2)
            for _, row in grouped.iterrows()
        },
        price_elasticity_by_type=elasticity,
        purchase_frequency_by_type={
            str(row["customer_type"]): round(float(row["purchase_frequency"]), 4)
            for _, row in grouped.iterrows()
        },
        discount_uplift_by_type={
            str(row["customer_type"]): round(float(row["discount_uplift"]), 4)
            for _, row in grouped.iterrows()
        },
        discount_curves_by_category=category_curves,
        category_price_baseline=category_price_baseline,
        category_price_anchor=category_price_anchor,
        traffic_type_multipliers=dict(TRAFFIC_TYPE_MULTIPLIERS),
        global_buy_rate=round(float(np.clip(behavior_frame["buy"].mean(), 0.03, 0.16)), 4),
    )


def train_behavior_intelligence_layer(
    behavior_frame: pd.DataFrame,
    customer_profiles: pd.DataFrame,
    seed: int = 42,
) -> BehaviorIntelligenceLayer:
    if behavior_frame.empty or customer_profiles.empty:
        return BehaviorIntelligenceLayer(enabled=False)

    raw_behavior_rows = int(behavior_frame.shape[0])
    raw_profile_rows = int(customer_profiles.shape[0])
    sampled_profiles = _sample_frame(
        customer_profiles,
        max_rows=MAX_PROFILE_TRAIN_ROWS,
        group_columns=["customer_type"],
        seed=seed,
    )
    sampled_behavior = _sample_frame(
        behavior_frame,
        max_rows=MAX_BEHAVIOR_TRAIN_ROWS,
        group_columns=["source_dataset", "buy"],
        seed=seed,
    )

    segment_model, segment_mapping, segment_insights = _train_segment_model(sampled_profiles, seed)
    enriched_behavior = sampled_behavior.copy()

    if segment_model:
        cluster_ids = segment_model.predict(sampled_profiles[SEGMENT_FEATURES].fillna(0.0))
        profile_segments = sampled_profiles[["customer_key"]].copy()
        profile_segments["cluster_id"] = cluster_ids
        profile_segments["customer_type"] = profile_segments["cluster_id"].map(segment_mapping).fillna("budget")
        enriched_behavior = enriched_behavior.merge(profile_segments[["customer_key", "customer_type"]], on="customer_key", how="left", suffixes=("", "_cluster"))
        enriched_behavior["customer_type"] = enriched_behavior["customer_type_cluster"].fillna(enriched_behavior["customer_type"]).astype(str)
        enriched_behavior = enriched_behavior.drop(columns=["customer_type_cluster"])

    purchase_model = Pipeline(
        steps=[
            (
                "preprocess",
                ColumnTransformer(
                    transformers=[
                        ("categorical", OneHotEncoder(handle_unknown="ignore"), ["customer_type", "source_dataset"]),
                        (
                            "numeric",
                            "passthrough",
                            [
                                "price",
                                "discount",
                                "budget",
                                "customer_frequency",
                                "avg_order_value",
                                "recency_days",
                                "price_gap",
                                "quantity",
                                "price_anchor",
                            ],
                        ),
                    ]
                ),
            ),
            (
                "model",
                RandomForestClassifier(
                    n_estimators=360,
                    max_depth=12,
                    min_samples_split=10,
                    min_samples_leaf=5,
                    class_weight="balanced_subsample",
                    random_state=seed,
                    n_jobs=1,
                ),
            ),
        ]
    )
    behavior_sample_weight = np.where(enriched_behavior["buy"].astype(int) == 1, 0.82, 1.12).astype(float)
    if "negative_source" in enriched_behavior.columns:
        negative_source = enriched_behavior["negative_source"].fillna("").astype(str)
        behavior_sample_weight += np.where(negative_source == "abandoned_cart", 0.3, 0.0)
        behavior_sample_weight += np.where(negative_source.isin(["session_exposure", "clicked_not_bought"]), 0.16, 0.0)
    purchase_model.fit(
        enriched_behavior[PURCHASE_FEATURES].fillna(0.0),
        enriched_behavior["buy"],
        model__sample_weight=behavior_sample_weight,
    )

    sensitivity_model = Pipeline(
        steps=[
            (
                "preprocess",
                ColumnTransformer(
                    transformers=[
                        ("categorical", OneHotEncoder(handle_unknown="ignore"), ["customer_type"]),
                        (
                            "numeric",
                            "passthrough",
                            [
                                "budget",
                                "customer_frequency",
                                "avg_order_value",
                                "recency_days",
                                "price_gap",
                                "discount",
                                "price_anchor",
                            ],
                        ),
                    ]
                ),
            ),
            (
                "model",
                RandomForestRegressor(
                    n_estimators=280,
                    max_depth=10,
                    min_samples_split=10,
                    min_samples_leaf=4,
                    random_state=seed,
                    n_jobs=1,
                ),
            ),
        ]
    )
    sensitivity_model.fit(
        enriched_behavior[SENSITIVITY_FEATURES].fillna(0.0),
        enriched_behavior["price_sensitivity_score"].fillna(enriched_behavior["price_sensitivity_score"].median()),
    )

    calibration = _build_calibration_layer(enriched_behavior)
    return BehaviorIntelligenceLayer(
        enabled=True,
        purchase_model=purchase_model,
        price_sensitivity_model=sensitivity_model,
        segment_model=segment_model,
        segment_mapping=segment_mapping,
        calibration=calibration,
        real_dataset_rows=raw_behavior_rows,
        real_customer_profiles=raw_profile_rows,
        behavior_training_rows=int(enriched_behavior.shape[0]),
        profile_training_rows=int(sampled_profiles.shape[0]),
        available_sources=sorted(enriched_behavior["source_dataset"].astype(str).unique().tolist()),
        segment_insights=segment_insights,
    )

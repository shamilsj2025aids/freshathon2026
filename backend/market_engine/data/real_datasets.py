from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any

import numpy as np
import pandas as pd
from sklearn.preprocessing import QuantileTransformer

from market_engine.models.base_features import normalize_product_category

REAL_BEHAVIOR_COLUMNS = [
    "customer_key",
    "price",
    "discount",
    "customer_type",
    "budget",
    "buy",
    "source_dataset",
    "dataset_source",
    "product_group",
    "category_l1",
    "category_l2",
    "customer_frequency",
    "avg_order_value",
    "recency_days",
    "price_gap",
    "quantity",
    "price_anchor",
    "price_sensitivity_score",
    "event_date",
    "negative_source",
]


@dataclass(slots=True)
class RealBehaviorPayload:
    behavior_frame: pd.DataFrame
    customer_profiles: pd.DataFrame
    source_metrics: dict[str, dict[str, Any]]
    auxiliary_frames: dict[str, pd.DataFrame] = field(default_factory=dict)

    @property
    def available_sources(self) -> list[str]:
        return [name for name, metric in self.source_metrics.items() if metric.get("raw_rows", 0)]

    def get_auxiliary_frame(self, key: str) -> pd.DataFrame:
        return self.auxiliary_frames.get(key, pd.DataFrame())


def _resolve_existing_file(base_dir: Path, candidates: list[str]) -> Path | None:
    for candidate in candidates:
        path = base_dir / candidate
        if path.exists():
            return path
    return None


def _read_table(path: Path, **kwargs: Any) -> pd.DataFrame:
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path, **kwargs)
    return pd.read_csv(path, **kwargs)


def _read_parquet(path: Path, **kwargs: Any) -> pd.DataFrame:
    return pd.read_parquet(path, **kwargs)


def _extract_array_tokens(value: Any) -> list[str]:
    if value is None:
        return []
    return re.findall(r"[A-Za-z0-9._:-]+", str(value))


def _safe_mode(values: pd.Series, default: str) -> str:
    non_null = values.dropna().astype(str)
    if non_null.empty:
        return default
    mode = non_null.mode()
    if mode.empty:
        return default
    return str(mode.iloc[0])


def _clip_series(values: pd.Series, lower: float, upper: float) -> pd.Series:
    return values.astype(float).clip(lower=lower, upper=upper)


def _assign_customer_types(profiles: pd.DataFrame) -> pd.Series:
    if profiles.empty:
        return pd.Series(dtype="object")

    spend_q = profiles["avg_order_value"].quantile([0.35, 0.72]).to_list()
    freq_q = profiles["customer_frequency"].quantile([0.55, 0.78]).to_list()
    if len(spend_q) < 2 or len(freq_q) < 2:
        return pd.Series(["budget"] * profiles.shape[0], index=profiles.index)

    spend_mid, spend_high = spend_q
    freq_mid, freq_high = freq_q

    customer_types = np.where(
        (profiles["avg_order_value"] >= spend_high)
        | (profiles["avg_price"] >= profiles["avg_price"].quantile(0.78)),
        "premium",
        np.where(
            (profiles["customer_frequency"] >= freq_high)
            | (
                (profiles["discount_affinity"] >= profiles["discount_affinity"].quantile(0.65))
                & (profiles["avg_order_value"] >= spend_mid)
            ),
            "impulsive",
            "budget",
        ),
    )
    customer_types = np.where(
        (profiles["customer_frequency"] >= freq_mid)
        & (profiles["avg_order_value"] >= spend_mid)
        & (customer_types == "budget"),
        "impulsive",
        customer_types,
    )
    return pd.Series(customer_types, index=profiles.index)


def _build_customer_profiles(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return pd.DataFrame()

    max_event_time = pd.to_datetime(frame["event_time"]).max()
    grouped = (
        frame.groupby("customer_key", as_index=False)
        .agg(
            event_count=("event_id", "count"),
            order_count=("order_key", "nunique"),
            avg_price=("price", "mean"),
            median_price=("price", "median"),
            avg_order_value=("observed_order_value", "mean"),
            total_spend=("observed_order_value", "sum"),
            quantity_mean=("quantity", "mean"),
            discount_affinity=("discount", lambda values: float(np.clip(values, 0, None).mean() / 100)),
            avg_price_anchor=("price_anchor", "mean"),
            last_event=("event_time", "max"),
            dominant_country=("country", lambda values: _safe_mode(values, "unknown")),
        )
    )

    grouped["last_event"] = pd.to_datetime(grouped["last_event"])
    grouped["recency_days"] = (max_event_time - grouped["last_event"]).dt.days.clip(lower=1).astype(float)
    grouped["customer_frequency"] = grouped["event_count"] / grouped["recency_days"].clip(lower=1.0)
    grouped["budget"] = (
        grouped["avg_order_value"] * 1.45
        + grouped["median_price"] * 0.95
        + grouped["quantity_mean"] * 4.5
    ).clip(lower=25.0)

    price_anchor_gap = (
        (grouped["avg_price_anchor"] - grouped["avg_price"])
        / grouped["avg_price_anchor"].replace(0, np.nan)
    ).fillna(0.0)
    order_value_scale = (
        grouped["avg_order_value"] / max(float(grouped["avg_order_value"].quantile(0.9)), 1.0)
    ).clip(0.0, 1.0)
    frequency_scale = (
        grouped["customer_frequency"] / max(float(grouped["customer_frequency"].quantile(0.85)), 1.0)
    ).clip(0.0, 1.0)
    grouped["price_sensitivity_score"] = (
        0.45 * grouped["discount_affinity"].clip(0.0, 1.0)
        + 0.3 * price_anchor_gap.clip(0.0, 1.0)
        + 0.15 * (1 - order_value_scale)
        + 0.1 * frequency_scale
    ).clip(0.05, 0.95)
    grouped["customer_type"] = _assign_customer_types(grouped)
    return grouped


def normalize_by_source(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "dataset_source" not in df.columns:
        return df

    result_frames: list[pd.DataFrame] = []
    for _, group in df.groupby("dataset_source", dropna=False):
        group = group.copy()
        price_cols = [column for column in ["price", "order_value", "observed_order_value"] if column in group.columns]
        valid_cols = [
            column
            for column in price_cols
            if group[column].notna().sum() >= 5 and float(group[column].nunique()) > 1.0
        ]
        if valid_cols:
            qt = QuantileTransformer(output_distribution="normal", random_state=42)
            transformed = qt.fit_transform(group[valid_cols].fillna(group[valid_cols].median()))
            for index, column in enumerate(valid_cols):
                normalized_name = "order_value_norm" if column == "observed_order_value" else f"{column}_norm"
                group[normalized_name] = transformed[:, index]
        result_frames.append(group)
    return pd.concat(result_frames, ignore_index=True)


def _normalize_category_labels(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty:
        return frame
    frame = frame.copy()
    if "category_l1" not in frame.columns:
        frame["category_l1"] = ""
    if "category_l2" not in frame.columns:
        frame["category_l2"] = ""
    frame["category_l1"] = frame["category_l1"].fillna("").astype(str)
    frame["category_l2"] = frame["category_l2"].fillna("").astype(str)
    frame["product_group"] = frame["product_group"].fillna("general").astype(str)
    frame["product_group"] = np.where(
        frame["product_group"].eq("general") & frame["category_l2"].ne(""),
        frame["category_l2"],
        frame["product_group"],
    )
    return frame


def _category_price_anchors(reference_frame: pd.DataFrame) -> dict[str, float]:
    if reference_frame.empty:
        return {}

    working = reference_frame.copy()
    working["normalized_category"] = working["product_group"].astype(str).map(
        lambda value: normalize_product_category(raw_category=value)
    )
    anchors = (
        working.groupby("normalized_category")["price"]
        .median()
        .clip(lower=1.0, upper=5000.0)
        .to_dict()
    )
    anchors["general"] = float(working["price"].median()) if not working.empty else 120.0
    return {str(key): float(value) for key, value in anchors.items()}


def _finalize_behavior_frame(positive_frame: pd.DataFrame, source_name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if positive_frame.empty:
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame()

    profiles = _build_customer_profiles(positive_frame)
    enriched = positive_frame.merge(
        profiles[
            [
                "customer_key",
                "budget",
                "customer_type",
                "customer_frequency",
                "avg_order_value",
                "recency_days",
                "price_sensitivity_score",
            ]
        ],
        on="customer_key",
        how="left",
    )
    enriched["source_dataset"] = source_name
    enriched["dataset_source"] = source_name
    enriched["buy"] = 1
    enriched["event_date"] = pd.to_datetime(enriched["event_time"]).dt.normalize()
    enriched["negative_source"] = None
    enriched["price_gap"] = (
        (enriched["price"] - enriched["price_anchor"]) / enriched["price_anchor"].replace(0, np.nan)
    ).fillna(0.0)
    enriched = _normalize_category_labels(enriched)

    enriched["customer_type"] = enriched["customer_type"].fillna("budget").astype(str)
    enriched["budget"] = _clip_series(enriched["budget"].fillna(enriched["price"] * 1.9), 25.0, 4000.0)
    enriched["price"] = _clip_series(enriched["price"], 0.5, 5000.0)
    enriched["discount"] = _clip_series(enriched["discount"], 0.0, 65.0)
    enriched["customer_frequency"] = enriched["customer_frequency"].fillna(0.15).astype(float)
    enriched["avg_order_value"] = _clip_series(
        enriched["avg_order_value"].fillna(enriched["price"]),
        1.0,
        10000.0,
    )
    enriched["recency_days"] = _clip_series(enriched["recency_days"].fillna(14.0), 1.0, 3650.0)
    enriched["quantity"] = _clip_series(enriched["quantity"].fillna(1.0), 1.0, 200.0)
    enriched["price_anchor"] = _clip_series(enriched["price_anchor"].fillna(enriched["price"]), 0.5, 5000.0)
    enriched["price_sensitivity_score"] = _clip_series(
        enriched["price_sensitivity_score"].fillna(0.45),
        0.05,
        0.95,
    )
    enriched["price_gap"] = enriched["price_gap"].fillna(0.0).astype(float)
    return enriched[REAL_BEHAVIOR_COLUMNS].copy(), profiles


def _load_olist_behavior_frame(base_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    required = {
        "orders": ["olist_orders_dataset.csv", "orders_dataset.csv"],
        "items": ["olist_order_items_dataset.csv", "order_items_dataset.csv"],
        "customers": ["olist_customers_dataset.csv", "customers_dataset.csv"],
        "payments": ["olist_order_payments_dataset.csv", "order_payments_dataset.csv"],
    }
    optional = {"products": ["olist_products_dataset.csv", "products_dataset.csv"]}

    resolved = {name: _resolve_existing_file(base_dir, candidates) for name, candidates in required.items()}
    if any(path is None for path in resolved.values()):
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame(), {
            "raw_rows": 0,
            "normalized_rows": 0,
            "customer_profiles": 0,
            "status": "missing_files",
        }

    orders = _read_table(resolved["orders"]).rename(columns=str.lower)
    items = _read_table(resolved["items"]).rename(columns=str.lower)
    customers = _read_table(resolved["customers"]).rename(columns=str.lower)
    payments = _read_table(resolved["payments"]).rename(columns=str.lower)
    products_path = _resolve_existing_file(base_dir, optional["products"])
    products = _read_table(products_path).rename(columns=str.lower) if products_path else pd.DataFrame()

    orders = orders[["order_id", "customer_id", "order_purchase_timestamp", "order_status"]].copy()
    orders["order_purchase_timestamp"] = pd.to_datetime(orders["order_purchase_timestamp"], errors="coerce")
    orders = orders.loc[
        orders["order_purchase_timestamp"].notna()
        & orders["order_status"].isin(["delivered", "shipped", "invoiced"])
    ]

    items = items[["order_id", "product_id", "order_item_id", "price", "freight_value"]].copy()
    items["quantity"] = 1
    items = (
        items.groupby(["order_id", "product_id"], as_index=False)
        .agg(
            quantity=("quantity", "sum"),
            price=("price", "mean"),
            freight_value=("freight_value", "sum"),
        )
    )
    payments = payments.groupby("order_id", as_index=False)["payment_value"].sum()
    customers = customers[["customer_id", "customer_unique_id"]].copy()

    merged = items.merge(orders, on="order_id", how="inner").merge(customers, on="customer_id", how="inner")
    merged = merged.merge(payments, on="order_id", how="left")
    if not products.empty:
        product_cols = [column for column in ["product_id", "product_category_name"] if column in products.columns]
        merged = merged.merge(products[product_cols], on="product_id", how="left")

    merged["category_l2"] = merged.get(
        "product_category_name",
        pd.Series(index=merged.index, dtype="object"),
    ).fillna("general")
    merged["category_l1"] = merged["category_l2"].astype(str).map(
        lambda value: normalize_product_category(raw_category=value)
    )
    merged["product_group"] = merged["category_l2"].astype(str)
    price_anchor = merged.groupby("product_group")["price"].transform("median")
    merged["price_anchor"] = price_anchor.fillna(float(merged["price"].median()) if not merged.empty else 1.0)
    merged["discount"] = (
        (merged["price_anchor"] - merged["price"]) / merged["price_anchor"].replace(0, np.nan) * 100
    ).fillna(0.0).clip(-5.0, 55.0)

    positive = pd.DataFrame(
        {
            "event_id": merged["order_id"].astype(str) + "-" + merged["product_id"].astype(str),
            "order_key": merged["order_id"].astype(str),
            "customer_key": merged["customer_unique_id"].astype(str),
            "event_time": merged["order_purchase_timestamp"],
            "price": _clip_series(merged["price"], 1.0, 5000.0),
            "quantity": _clip_series(merged["quantity"], 1.0, 50.0),
            "observed_order_value": _clip_series(
                merged["payment_value"].fillna(merged["price"] * merged["quantity"]),
                1.0,
                10000.0,
            ),
            "price_anchor": _clip_series(merged["price_anchor"], 1.0, 5000.0),
            "discount": merged["discount"],
            "country": "Brazil",
            "product_group": merged["product_group"].astype(str),
            "category_l1": merged["category_l1"].astype(str),
            "category_l2": merged["category_l2"].astype(str),
        }
    )

    behavior_frame, profiles = _finalize_behavior_frame(positive, "olist")
    return behavior_frame, profiles, {
        "raw_rows": int(merged.shape[0]),
        "normalized_rows": int(behavior_frame.shape[0]),
        "customer_profiles": int(profiles.shape[0]),
        "status": "loaded" if not behavior_frame.empty else "empty_after_cleaning",
    }


def _load_online_retail_behavior_frame(base_dir: Path) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    source_path = _resolve_existing_file(
        base_dir,
        [
            "Online Retail.xlsx",
            "OnlineRetail.xlsx",
            "online_retail.xlsx",
            "Online Retail.csv",
            "online_retail.csv",
        ],
    )
    if not source_path:
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame(), {
            "raw_rows": 0,
            "normalized_rows": 0,
            "customer_profiles": 0,
            "status": "missing_files",
        }

    retail = _read_table(source_path).rename(columns=lambda value: str(value).strip().lower())
    column_aliases = {
        "invoiceno": "invoice_no",
        "stockcode": "stock_code",
        "description": "description",
        "quantity": "quantity",
        "invoicedate": "invoice_date",
        "unitprice": "unit_price",
        "customerid": "customer_id",
        "country": "country",
    }
    retail = retail.rename(columns=column_aliases)
    required_columns = [
        "invoice_no",
        "stock_code",
        "description",
        "quantity",
        "invoice_date",
        "unit_price",
        "customer_id",
        "country",
    ]
    missing = [column for column in required_columns if column not in retail.columns]
    if missing:
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame(), {
            "raw_rows": 0,
            "normalized_rows": 0,
            "customer_profiles": 0,
            "status": f"missing_columns:{','.join(missing)}",
        }

    retail["invoice_date"] = pd.to_datetime(retail["invoice_date"], errors="coerce")
    retail = retail.loc[
        retail["invoice_date"].notna()
        & retail["customer_id"].notna()
        & (retail["quantity"].astype(float) > 0)
        & (retail["unit_price"].astype(float) > 0)
        & ~retail["invoice_no"].astype(str).str.startswith("C", na=False)
    ].copy()

    retail["customer_key"] = retail["customer_id"].astype(str).str.replace(".0", "", regex=False)
    retail["product_group"] = (
        retail["description"]
        .astype(str)
        .str.lower()
        .str.replace(r"[^a-z0-9 ]", " ", regex=True)
        .str.split()
        .str[:2]
        .str.join("_")
        .replace("", "general")
        .fillna("general")
    )
    retail["category_l2"] = retail["product_group"].astype(str)
    retail["category_l1"] = retail["product_group"].astype(str).map(
        lambda value: normalize_product_category(raw_category=value)
    )
    price_anchor = retail.groupby("product_group")["unit_price"].transform("median")
    retail["price_anchor"] = price_anchor.fillna(float(retail["unit_price"].median()) if not retail.empty else 1.0)
    retail["discount"] = (
        (retail["price_anchor"] - retail["unit_price"]) / retail["price_anchor"].replace(0, np.nan) * 100
    ).fillna(0.0).clip(-5.0, 55.0)

    positive = pd.DataFrame(
        {
            "event_id": retail["invoice_no"].astype(str) + "-" + retail["stock_code"].astype(str),
            "order_key": retail["invoice_no"].astype(str),
            "customer_key": retail["customer_key"],
            "event_time": retail["invoice_date"],
            "price": _clip_series(retail["unit_price"], 0.5, 5000.0),
            "quantity": _clip_series(retail["quantity"], 1.0, 500.0),
            "observed_order_value": _clip_series(retail["unit_price"] * retail["quantity"], 1.0, 10000.0),
            "price_anchor": _clip_series(retail["price_anchor"], 0.5, 5000.0),
            "discount": retail["discount"],
            "country": retail["country"].fillna("unknown").astype(str),
            "product_group": retail["product_group"].fillna("general").astype(str),
            "category_l1": retail["category_l1"].astype(str),
            "category_l2": retail["category_l2"].astype(str),
        }
    )

    behavior_frame, profiles = _finalize_behavior_frame(positive, "online_retail")
    return behavior_frame, profiles, {
        "raw_rows": int(retail.shape[0]),
        "normalized_rows": int(behavior_frame.shape[0]),
        "customer_profiles": int(profiles.shape[0]),
        "status": "loaded" if not behavior_frame.empty else "empty_after_cleaning",
    }


def _build_retailrocket_category_tree(base_dir: Path) -> pd.DataFrame:
    category_path = _resolve_existing_file(base_dir, ["category_tree.csv"])
    if not category_path:
        return pd.DataFrame(columns=["categoryid", "parentid"])
    return _read_table(category_path).rename(columns=str.lower)


def _build_retailrocket_item_catalog(base_dir: Path) -> pd.DataFrame:
    part1 = _resolve_existing_file(base_dir, ["item_properties_part1.csv"])
    part2 = _resolve_existing_file(base_dir, ["item_properties_part2.csv"])
    if not part1 or not part2:
        return pd.DataFrame(columns=["itemid", "category_l1", "category_l2", "product_group"])

    item_props = pd.concat(
        [
            _read_table(part1, usecols=["timestamp", "itemid", "property", "value"]),
            _read_table(part2, usecols=["timestamp", "itemid", "property", "value"]),
        ],
        ignore_index=True,
    )
    item_props["timestamp"] = pd.to_numeric(item_props["timestamp"], errors="coerce")
    category_props = item_props.loc[item_props["property"].astype(str) == "categoryid"].copy()
    if category_props.empty:
        return pd.DataFrame(columns=["itemid", "category_l1", "category_l2", "product_group"])

    category_props = category_props.sort_values(["itemid", "timestamp"]).drop_duplicates("itemid", keep="last")
    category_props["categoryid"] = category_props["value"].astype(str)

    tree = _build_retailrocket_category_tree(base_dir)
    parent_lookup = {
        str(row["categoryid"]): str(row["parentid"])
        for _, row in tree.dropna(subset=["categoryid"]).iterrows()
        if pd.notna(row.get("parentid"))
    }

    def resolve_root(category_id: str) -> str:
        current = str(category_id)
        visited: set[str] = set()
        while current in parent_lookup and current not in visited:
            visited.add(current)
            current = parent_lookup[current]
        return current

    category_props["category_l2"] = category_props["categoryid"].map(lambda value: f"Retailrocket > {value}")
    category_props["category_l1"] = category_props["categoryid"].map(
        lambda value: f"Retailrocket > {resolve_root(value)}"
    )
    category_props["product_group"] = category_props["category_l2"]
    return category_props[["itemid", "category_l1", "category_l2", "product_group"]].copy()


def build_real_negatives(events_df: pd.DataFrame, item_props_df: pd.DataFrame) -> pd.DataFrame:
    if events_df.empty:
        return pd.DataFrame(columns=["visitorid", "itemid", "timestamp", "label", "negative_source", "data_source"])

    negatives: list[pd.DataFrame] = []

    cart_events = events_df[events_df["event"] == "addtocart"][["visitorid", "itemid", "timestamp"]].copy()
    buy_events = events_df[events_df["event"] == "transaction"][["visitorid", "itemid"]].copy()
    buy_events["purchased"] = 1
    merged = cart_events.merge(buy_events, on=["visitorid", "itemid"], how="left")
    abandoned = merged[merged["purchased"].isna()].copy()
    if not abandoned.empty:
        abandoned["label"] = 0
        abandoned["negative_source"] = "abandoned_cart"
        abandoned["data_source"] = "retailrocket"
        negatives.append(abandoned[["visitorid", "itemid", "timestamp", "label", "negative_source", "data_source"]])

    sessions = events_df.copy().sort_values(["visitorid", "timestamp"])
    sessions["session_id"] = (
        sessions.groupby("visitorid")["timestamp"]
        .transform(lambda values: (values.diff().fillna(0) > 1_800_000).cumsum())
        .astype(int)
    )
    purchased_in_session = sessions[sessions["event"] == "transaction"][
        ["visitorid", "session_id", "itemid"]
    ].rename(columns={"itemid": "purchased_itemid"})
    viewed_in_session = sessions[sessions["event"] == "view"][["visitorid", "session_id", "itemid", "timestamp"]]
    session_negs = viewed_in_session.merge(purchased_in_session, on=["visitorid", "session_id"])
    session_negs = session_negs[session_negs["itemid"] != session_negs["purchased_itemid"]].copy()
    if not session_negs.empty:
        session_negs["label"] = 0
        session_negs["negative_source"] = "session_exposure"
        session_negs["data_source"] = "retailrocket"
        negatives.append(
            session_negs[["visitorid", "itemid", "timestamp", "label", "negative_source", "data_source"]]
        )

    if not negatives:
        return pd.DataFrame(columns=["visitorid", "itemid", "timestamp", "label", "negative_source", "data_source"])

    merged_negatives = pd.concat(negatives, ignore_index=True).drop_duplicates(
        subset=["visitorid", "itemid", "negative_source"]
    )
    if not item_props_df.empty:
        merged_negatives = merged_negatives.merge(item_props_df, on="itemid", how="left")
    return merged_negatives


def _build_retailrocket_profiles(events_df: pd.DataFrame) -> pd.DataFrame:
    if events_df.empty:
        return pd.DataFrame(
            columns=[
                "customer_key",
                "budget",
                "customer_type",
                "customer_frequency",
                "avg_order_value",
                "recency_days",
                "price_sensitivity_score",
            ]
        )

    working = events_df.copy()
    working["event_date"] = pd.to_datetime(working["timestamp"], unit="ms", errors="coerce", utc=True).dt.tz_localize(None)
    working = working.dropna(subset=["event_date"])
    if working.empty:
        return pd.DataFrame(
            columns=[
                "customer_key",
                "budget",
                "customer_type",
                "customer_frequency",
                "avg_order_value",
                "recency_days",
                "price_sensitivity_score",
            ]
        )

    max_event = working["event_date"].max()
    grouped = (
        working.groupby("visitorid", as_index=False)
        .agg(
            event_count=("event", "count"),
            cart_count=("event", lambda values: int((values == "addtocart").sum())),
            buy_count=("event", lambda values: int((values == "transaction").sum())),
            view_count=("event", lambda values: int((values == "view").sum())),
            last_event=("event_date", "max"),
        )
    )
    grouped["recency_days"] = (max_event - grouped["last_event"]).dt.days.clip(lower=1).astype(float)
    grouped["customer_frequency"] = grouped["event_count"] / grouped["recency_days"].clip(lower=1.0)
    grouped["avg_order_value"] = np.clip(40 + grouped["buy_count"] * 35 + grouped["cart_count"] * 12, 15, 900).astype(float)
    grouped["budget"] = np.clip(grouped["avg_order_value"] * 1.8 + grouped["cart_count"] * 10, 25, 2200).astype(float)
    grouped["price_sensitivity_score"] = np.clip(
        0.62 + (grouped["view_count"] / grouped["event_count"].clip(lower=1)) * 0.18 - grouped["buy_count"] * 0.02,
        0.1,
        0.95,
    )
    grouped["customer_type"] = np.where(
        grouped["buy_count"] >= 2,
        "impulsive",
        np.where(grouped["cart_count"] >= 2, "premium", "budget"),
    )
    result = grouped.rename(columns={"visitorid": "customer_key"})[
        [
            "customer_key",
            "budget",
            "customer_type",
            "customer_frequency",
            "avg_order_value",
            "recency_days",
            "price_sensitivity_score",
        ]
    ].copy()
    result["customer_key"] = result["customer_key"].astype(str)
    return result


def _load_retailrocket_behavior_frame(
    base_dir: Path,
    reference_frame: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    events_path = _resolve_existing_file(base_dir, ["events.csv"])
    if not events_path:
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame(), {
            "raw_rows": 0,
            "normalized_rows": 0,
            "customer_profiles": 0,
            "status": "missing_files",
        }

    events_df = _read_table(events_path, usecols=["timestamp", "visitorid", "event", "itemid", "transactionid"])
    if events_df.empty:
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame(), {
            "raw_rows": 0,
            "normalized_rows": 0,
            "customer_profiles": 0,
            "status": "empty_file",
        }

    item_catalog = _build_retailrocket_item_catalog(base_dir)
    profiles = _build_retailrocket_profiles(events_df)
    anchor_lookup = _category_price_anchors(reference_frame)
    global_anchor = float(reference_frame["price"].median()) if not reference_frame.empty else 120.0

    transactions = events_df.loc[events_df["event"] == "transaction"].copy().merge(item_catalog, on="itemid", how="left")
    if not transactions.empty:
        transactions["normalized_category"] = transactions["product_group"].fillna("general").astype(str).map(
            lambda value: normalize_product_category(raw_category=value)
        )
        transactions["price_anchor"] = transactions["normalized_category"].map(anchor_lookup).fillna(global_anchor)
        transactions["price"] = transactions["price_anchor"]
        transactions["discount"] = 0.0
        transactions["quantity"] = 1.0
        transactions["observed_order_value"] = transactions["price"]
        transactions["country"] = "retailrocket"
        transactions["customer_key"] = transactions["visitorid"].astype(str)
        transactions["event_time"] = pd.to_datetime(transactions["timestamp"], unit="ms", errors="coerce", utc=True).dt.tz_localize(None)
        transactions["product_group"] = transactions["product_group"].fillna("general")
        transactions["category_l1"] = transactions["category_l1"].fillna("Retailrocket > general")
        transactions["category_l2"] = transactions["category_l2"].fillna(transactions["product_group"].astype(str))

    positive_frame = (
        pd.DataFrame(
            {
                "event_id": transactions["visitorid"].astype(str) + "-" + transactions["itemid"].astype(str) + "-tx",
                "order_key": transactions["transactionid"].fillna(transactions["itemid"]).astype(str),
                "customer_key": transactions["customer_key"].astype(str),
                "event_time": transactions["event_time"],
                "price": transactions["price"].astype(float),
                "quantity": transactions["quantity"].astype(float),
                "observed_order_value": transactions["observed_order_value"].astype(float),
                "price_anchor": transactions["price_anchor"].astype(float),
                "discount": transactions["discount"].astype(float),
                "country": transactions["country"].astype(str),
                "product_group": transactions["product_group"].astype(str),
                "category_l1": transactions["category_l1"].astype(str),
                "category_l2": transactions["category_l2"].astype(str),
            }
        )
        if not transactions.empty
        else pd.DataFrame()
    )

    negatives = build_real_negatives(events_df, item_catalog)
    negative_behavior = pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS)
    if not negatives.empty:
        negatives["customer_key"] = negatives["visitorid"].astype(str)
        negatives["event_date"] = pd.to_datetime(negatives["timestamp"], unit="ms", errors="coerce", utc=True).dt.tz_localize(None)
        negatives["normalized_category"] = negatives["product_group"].fillna("general").astype(str).map(
            lambda value: normalize_product_category(raw_category=value)
        )
        negatives["price_anchor"] = negatives["normalized_category"].map(anchor_lookup).fillna(global_anchor)
        negatives["price"] = negatives["price_anchor"]
        negatives["discount"] = 0.0
        negatives["quantity"] = 1.0
        negatives = negatives.merge(profiles, on="customer_key", how="left")
        negatives["customer_type"] = negatives["customer_type"].fillna("budget")
        negatives["budget"] = negatives["budget"].fillna(negatives["price"] * 1.85).clip(lower=25.0, upper=2500.0)
        negatives["customer_frequency"] = negatives["customer_frequency"].fillna(0.2)
        negatives["avg_order_value"] = negatives["avg_order_value"].fillna(negatives["price"])
        negatives["recency_days"] = negatives["recency_days"].fillna(14.0)
        negatives["price_sensitivity_score"] = negatives["price_sensitivity_score"].fillna(0.62)
        negatives["source_dataset"] = "retailrocket"
        negatives["dataset_source"] = "retailrocket"
        negatives["buy"] = negatives["label"].fillna(0).astype(int)
        negatives["product_group"] = negatives["product_group"].fillna("general").astype(str)
        negatives["category_l1"] = negatives["category_l1"].fillna("Retailrocket > general").astype(str)
        negatives["category_l2"] = negatives["category_l2"].fillna(negatives["product_group"]).astype(str)
        negatives["price_gap"] = (
            (negatives["price"] - negatives["price_anchor"]) / negatives["price_anchor"].replace(0, np.nan)
        ).fillna(0.0)
        negative_behavior = negatives[REAL_BEHAVIOR_COLUMNS].copy()

    positive_behavior, positive_profiles = _finalize_behavior_frame(positive_frame, "retailrocket")
    if not positive_profiles.empty:
        profiles = pd.concat([profiles, positive_profiles], ignore_index=True, sort=False)
    combined_rr = pd.concat([positive_behavior, negative_behavior], ignore_index=True, sort=False)
    combined_rr = combined_rr.reindex(columns=REAL_BEHAVIOR_COLUMNS)
    return combined_rr, profiles, {
        "raw_rows": int(events_df.shape[0]),
        "normalized_rows": int(combined_rr.shape[0]),
        "customer_profiles": int(profiles.shape[0]),
        "positive_rows": int(positive_behavior.shape[0]),
        "negative_rows": int((combined_rr["buy"] == 0).sum()) if not combined_rr.empty else 0,
        "status": "loaded" if not combined_rr.empty else "empty_after_cleaning",
    }


def _load_amazon_esci_frames(base_dir: Path) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    raw_root = base_dir / "raw" if (base_dir / "raw").exists() else base_dir
    cache_root = base_dir / "cache"
    cache_examples_path = cache_root / "amazon_esci_examples.parquet"
    cache_products_path = cache_root / "amazon_esci_products.parquet"
    cache_sources_path = cache_root / "amazon_esci_sources.csv"
    cache_meta_path = cache_root / "amazon_esci_metrics.json"
    if cache_examples_path.exists() and cache_products_path.exists() and cache_sources_path.exists():
        try:
            examples = _read_parquet(cache_examples_path).rename(columns=str.lower)
            products = _read_parquet(cache_products_path).rename(columns=str.lower)
            sources = _read_table(cache_sources_path).rename(columns=str.lower)
            metrics = {
                "raw_rows": int(examples.shape[0]),
                "normalized_rows": int(examples.shape[0]),
                "product_rows": int(products.shape[0]),
                "query_rows": int(sources.shape[0]),
                "status": "loaded_from_cache",
            }
            if cache_meta_path.exists():
                try:
                    import json

                    metrics.update(json.loads(cache_meta_path.read_text(encoding="utf-8")))
                    metrics["status"] = "loaded_from_cache"
                except Exception:
                    pass
            return {
                "amazon_esci_examples": examples,
                "amazon_esci_products": products,
                "amazon_esci_sources": sources,
            }, metrics
        except Exception:
            pass

    examples_path = _resolve_existing_file(raw_root, ["shopping_queries_dataset_examples.parquet"])
    products_path = _resolve_existing_file(raw_root, ["shopping_queries_dataset_products.parquet"])
    sources_path = _resolve_existing_file(raw_root, ["shopping_queries_dataset_sources.csv"])
    if not examples_path or not products_path or not sources_path:
        return {}, {
            "raw_rows": 0,
            "normalized_rows": 0,
            "product_rows": 0,
            "query_rows": 0,
            "status": "missing_files",
        }

    try:
        examples = _read_parquet(
            examples_path,
            columns=[
                "example_id",
                "query",
                "query_id",
                "product_id",
                "product_locale",
                "esci_label",
                "small_version",
                "large_version",
                "split",
            ],
        ).rename(columns=str.lower)
        sources = _read_table(sources_path).rename(columns=str.lower)
    except Exception as exc:
        return {}, {
            "raw_rows": 0,
            "normalized_rows": 0,
            "product_rows": 0,
            "query_rows": 0,
            "status": f"load_error:{type(exc).__name__}",
        }

    if examples.empty:
        return {}, {
            "raw_rows": int(examples.shape[0]),
            "normalized_rows": 0,
            "product_rows": 0,
            "query_rows": int(sources.shape[0]) if not sources.empty else 0,
            "status": "examples_empty_after_read",
        }

    examples["query_id"] = examples["query_id"].astype(str)
    examples["product_id"] = examples["product_id"].astype(str)
    examples["product_locale"] = examples["product_locale"].fillna("unknown").astype(str)
    examples["query"] = examples["query"].fillna("").astype(str)
    examples["esci_label"] = examples["esci_label"].fillna("Irrelevant").astype(str)
    examples["dataset_source"] = "amazon_esci"
    examples["source_dataset"] = "amazon_esci"

    candidate_weights = {"Exact": 1.0, "Substitute": 0.82, "Complement": 0.58, "Irrelevant": 0.04}
    candidate_frame = examples.copy()
    candidate_frame["candidate_score"] = candidate_frame["esci_label"].map(candidate_weights).fillna(0.04)
    top_candidates = (
        candidate_frame.groupby(["product_id", "product_locale"], as_index=False)
        .agg(
            candidate_score=("candidate_score", "sum"),
            query_count=("query_id", "nunique"),
        )
        .sort_values(["candidate_score", "query_count"], ascending=False)
        .head(2500)
    )
    candidate_keys = top_candidates[["product_id", "product_locale"]].drop_duplicates()
    candidate_ids = candidate_keys["product_id"].astype(str).unique().tolist()
    examples = examples.merge(candidate_keys, on=["product_id", "product_locale"], how="inner")

    product_columns = [
        "product_id",
        "product_title",
        "product_description",
        "product_bullet_point",
        "product_brand",
        "product_color",
        "product_locale",
    ]
    try:
        import pyarrow.dataset as ds

        dataset = ds.dataset(str(products_path), format="parquet")
        products = dataset.to_table(
            columns=product_columns,
            filter=ds.field("product_id").isin(candidate_ids),
        ).to_pandas()
        products = products.rename(columns=str.lower)
    except Exception:
        try:
            products = _read_parquet(products_path, columns=product_columns).rename(columns=str.lower)
            products = products.loc[products["product_id"].astype(str).isin(candidate_ids)].copy()
        except Exception as exc:
            return {}, {
                "raw_rows": int(candidate_frame.shape[0]),
                "normalized_rows": int(examples.shape[0]),
                "product_rows": 0,
                "query_rows": int(sources.shape[0]) if not sources.empty else 0,
                "status": f"product_load_error:{type(exc).__name__}",
            }

    products["product_id"] = products["product_id"].astype(str)
    products["product_locale"] = products["product_locale"].fillna("unknown").astype(str)
    for column in [
        "product_title",
        "product_description",
        "product_bullet_point",
        "product_brand",
        "product_color",
    ]:
        products[column] = products[column].fillna("").astype(str)

    products = products.drop_duplicates(subset=["product_id", "product_locale"]).reset_index(drop=True)
    product_keys = examples[["product_id", "product_locale"]].drop_duplicates()
    products = products.merge(product_keys, on=["product_id", "product_locale"], how="inner")
    products["dataset_source"] = "amazon_esci"
    products["source_dataset"] = "amazon_esci"

    if not sources.empty:
        sources["query_id"] = sources["query_id"].astype(str)
        if "source" not in sources.columns:
            sources["source"] = "unknown"
        sources["source"] = sources["source"].fillna("unknown").astype(str)
    sources["dataset_source"] = "amazon_esci"
    sources["source_dataset"] = "amazon_esci"

    cache_root.mkdir(parents=True, exist_ok=True)
    metrics = {
        "raw_rows": int(candidate_frame.shape[0]),
        "normalized_rows": int(examples.shape[0]),
        "product_rows": int(products.shape[0]),
        "query_rows": int(sources.shape[0]) if not sources.empty else 0,
        "candidate_products": int(candidate_keys.shape[0]),
        "locales": sorted(examples["product_locale"].astype(str).unique().tolist()),
        "status": "loaded",
    }
    try:
        import json

        examples.to_parquet(cache_examples_path, index=False)
        products.to_parquet(cache_products_path, index=False)
        sources.to_csv(cache_sources_path, index=False)
        cache_meta_path.write_text(json.dumps(metrics, ensure_ascii=True, indent=2), encoding="utf-8")
    except Exception:
        pass

    return {
        "amazon_esci_examples": examples,
        "amazon_esci_products": products,
        "amazon_esci_sources": sources,
    }, metrics


def _load_amazon_m2_frames(base_dir: Path) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    raw_root = base_dir / "raw" if (base_dir / "raw").exists() else base_dir
    cache_root = base_dir / "cache"
    cache_stats_path = cache_root / "amazon_m2_stats.parquet"
    cache_products_path = cache_root / "amazon_m2_products.parquet"
    cache_meta_path = cache_root / "amazon_m2_metrics.json"
    if cache_stats_path.exists() and cache_products_path.exists():
        try:
            stats = _read_parquet(cache_stats_path).rename(columns=str.lower)
            products = _read_parquet(cache_products_path).rename(columns=str.lower)
            metrics = {
                "raw_rows": int(stats["session_count"].sum()) if not stats.empty and "session_count" in stats.columns else 0,
                "normalized_rows": int(stats.shape[0]),
                "product_rows": int(products.shape[0]),
                "status": "loaded_from_cache",
            }
            if cache_meta_path.exists():
                try:
                    import json

                    metrics.update(json.loads(cache_meta_path.read_text(encoding="utf-8")))
                    metrics["status"] = "loaded_from_cache"
                except Exception:
                    pass
            return {
                "amazon_m2_stats": stats,
                "amazon_m2_products": products,
            }, metrics
        except Exception:
            pass

    sessions_path = _resolve_existing_file(raw_root, ["sessions_train.csv"])
    products_path = _resolve_existing_file(raw_root, ["products_train.csv"])
    if not sessions_path or not products_path:
        return {}, {
            "raw_rows": 0,
            "normalized_rows": 0,
            "product_rows": 0,
            "status": "missing_files",
        }

    chunk_frames: list[pd.DataFrame] = []
    session_rows = 0
    for chunk in pd.read_csv(sessions_path, usecols=["prev_items", "next_item", "locale"], chunksize=250000):
        chunk = chunk.rename(columns=str.lower)
        chunk["next_item"] = chunk["next_item"].fillna("").astype(str)
        chunk["locale"] = chunk["locale"].fillna("unknown").astype(str)
        chunk = chunk.loc[chunk["next_item"].str.len() > 0].copy()
        if chunk.empty:
            continue
        chunk["history_length"] = chunk["prev_items"].apply(lambda value: len(_extract_array_tokens(value)))
        grouped = (
            chunk.groupby(["next_item", "locale"], as_index=False)
            .agg(
                session_count=("next_item", "count"),
                history_length_sum=("history_length", "sum"),
                avg_history_length=("history_length", "mean"),
            )
        )
        chunk_frames.append(grouped)
        session_rows += int(chunk.shape[0])

    if not chunk_frames:
        return {}, {
            "raw_rows": 0,
            "normalized_rows": 0,
            "product_rows": 0,
            "status": "empty_file",
        }

    stats = pd.concat(chunk_frames, ignore_index=True)
    stats = (
        stats.groupby(["next_item", "locale"], as_index=False)
        .agg(
            session_count=("session_count", "sum"),
            history_length_sum=("history_length_sum", "sum"),
        )
        .sort_values(["session_count", "history_length_sum"], ascending=False)
        .reset_index(drop=True)
    )
    stats["avg_history_length"] = stats["history_length_sum"] / stats["session_count"].clip(lower=1)
    stats = stats.head(3200).reset_index(drop=True)
    candidate_ids = set(stats["next_item"].astype(str).tolist())

    product_columns = ["id", "locale", "title", "price", "brand", "color", "size", "model", "material", "author", "desc"]
    product_parts: list[pd.DataFrame] = []
    for chunk in pd.read_csv(products_path, usecols=product_columns, chunksize=120000):
        chunk = chunk.rename(columns=str.lower)
        chunk["id"] = chunk["id"].astype(str)
        filtered = chunk.loc[chunk["id"].isin(candidate_ids)].copy()
        if not filtered.empty:
            product_parts.append(filtered)

    products = pd.concat(product_parts, ignore_index=True) if product_parts else pd.DataFrame(columns=[col.lower() for col in product_columns])
    if products.empty:
        return {}, {
            "raw_rows": session_rows,
            "normalized_rows": int(stats.shape[0]),
            "product_rows": 0,
            "status": "products_empty_after_filter",
        }

    products["id"] = products["id"].astype(str)
    products["locale"] = products["locale"].fillna("unknown").astype(str)
    for column in ["title", "brand", "color", "size", "model", "material", "author", "desc"]:
        products[column] = products[column].fillna("").astype(str)
    products["price"] = pd.to_numeric(products["price"], errors="coerce").fillna(0.0)
    products = products.drop_duplicates(subset=["id", "locale"]).reset_index(drop=True)

    cache_root.mkdir(parents=True, exist_ok=True)
    metrics = {
        "raw_rows": session_rows,
        "normalized_rows": int(stats.shape[0]),
        "product_rows": int(products.shape[0]),
        "candidate_products": int(len(candidate_ids)),
        "locales": sorted(stats["locale"].astype(str).unique().tolist()),
        "status": "loaded",
    }
    try:
        import json

        stats.to_parquet(cache_stats_path, index=False)
        products.to_parquet(cache_products_path, index=False)
        cache_meta_path.write_text(json.dumps(metrics, ensure_ascii=True, indent=2), encoding="utf-8")
    except Exception:
        pass

    return {
        "amazon_m2_stats": stats,
        "amazon_m2_products": products,
    }, metrics


def _build_yoochoose_profiles(clicks_df: pd.DataFrame, buys_df: pd.DataFrame) -> pd.DataFrame:
    if clicks_df.empty and buys_df.empty:
        return pd.DataFrame(
            columns=[
                "customer_key",
                "budget",
                "customer_type",
                "customer_frequency",
                "avg_order_value",
                "recency_days",
                "price_sensitivity_score",
            ]
        )

    click_events = clicks_df.copy()
    if not click_events.empty:
        click_events["event_time"] = pd.to_datetime(click_events["event_time"], errors="coerce")
    buy_events = buys_df.copy()
    if not buy_events.empty:
        buy_events["event_time"] = pd.to_datetime(buy_events["event_time"], errors="coerce")
    max_event = pd.concat(
        [
            click_events["event_time"] if not click_events.empty else pd.Series(dtype="datetime64[ns]"),
            buy_events["event_time"] if not buy_events.empty else pd.Series(dtype="datetime64[ns]"),
        ],
        ignore_index=True,
    ).max()

    click_agg = (
        click_events.groupby("session_id", as_index=False)
        .agg(
            click_count=("item_id", "count"),
            last_click=("event_time", "max"),
        )
        if not click_events.empty
        else pd.DataFrame(columns=["session_id", "click_count", "last_click"])
    )
    buy_agg = (
        buy_events.groupby("session_id", as_index=False)
        .agg(
            buy_count=("item_id", "count"),
            total_spend=("observed_order_value", "sum"),
            avg_order_value=("observed_order_value", "mean"),
            last_buy=("event_time", "max"),
        )
        if not buy_events.empty
        else pd.DataFrame(columns=["session_id", "buy_count", "total_spend", "avg_order_value", "last_buy"])
    )
    profiles = click_agg.merge(buy_agg, on="session_id", how="outer")
    profiles["click_count"] = profiles["click_count"].fillna(0).astype(float)
    profiles["buy_count"] = profiles["buy_count"].fillna(0).astype(float)
    profiles["total_spend"] = profiles["total_spend"].fillna(0.0).astype(float)
    profiles["avg_order_value"] = profiles["avg_order_value"].fillna(0.0).astype(float)
    profiles["last_event"] = pd.to_datetime(
        profiles[["last_click", "last_buy"]].max(axis=1),
        errors="coerce",
    )
    profiles["last_event"] = profiles["last_event"].fillna(max_event)
    profiles["recency_days"] = (max_event - profiles["last_event"]).dt.days.clip(lower=1).fillna(7.0).astype(float)
    profiles["event_count"] = profiles["click_count"] + profiles["buy_count"]
    default_order_value = float(profiles["avg_order_value"].replace(0, np.nan).median()) if not profiles.empty else 45.0
    if np.isnan(default_order_value):
        default_order_value = 45.0
    profiles["avg_order_value"] = profiles["avg_order_value"].replace(0, np.nan).fillna(default_order_value).clip(lower=5.0, upper=4000.0)
    profiles["customer_frequency"] = profiles["event_count"] / profiles["recency_days"].clip(lower=1.0)
    profiles["budget"] = (
        profiles["avg_order_value"] * 1.28
        + profiles["click_count"] * 2.4
        + profiles["buy_count"] * 8.5
    ).clip(lower=20.0, upper=3500.0)
    profiles["price_sensitivity_score"] = np.clip(
        0.54 + (profiles["click_count"] / profiles["event_count"].clip(lower=1.0)) * 0.22 - profiles["buy_count"] * 0.05,
        0.08,
        0.95,
    )
    high_spend = float(profiles["avg_order_value"].quantile(0.72)) if not profiles.empty else default_order_value
    profiles["customer_type"] = np.where(
        profiles["avg_order_value"] >= high_spend,
        "premium",
        np.where((profiles["click_count"] >= 5) | (profiles["buy_count"] > 1), "impulsive", "budget"),
    )
    return profiles.rename(columns={"session_id": "customer_key"})[
        [
            "customer_key",
            "budget",
            "customer_type",
            "customer_frequency",
            "avg_order_value",
            "recency_days",
            "price_sensitivity_score",
        ]
    ].copy()


def _load_yoochoose_behavior_frame(
    base_dir: Path,
    reference_frame: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, Any]]:
    raw_root = base_dir / "raw" if (base_dir / "raw").exists() else base_dir
    cache_root = base_dir / "cache"
    cache_behavior_path = cache_root / "yoochoose_behavior.parquet"
    cache_profiles_path = cache_root / "yoochoose_profiles.parquet"
    cache_meta_path = cache_root / "yoochoose_metrics.json"
    if cache_behavior_path.exists() and cache_profiles_path.exists():
        try:
            behavior = _read_parquet(cache_behavior_path).rename(columns=str.lower)
            profiles = _read_parquet(cache_profiles_path).rename(columns=str.lower)
            metrics = {
                "raw_rows": int(behavior.shape[0]),
                "normalized_rows": int(behavior.shape[0]),
                "customer_profiles": int(profiles.shape[0]),
                "status": "loaded_from_cache",
            }
            if cache_meta_path.exists():
                try:
                    import json

                    metrics.update(json.loads(cache_meta_path.read_text(encoding="utf-8")))
                    metrics["status"] = "loaded_from_cache"
                except Exception:
                    pass
            return behavior, profiles, metrics
        except Exception:
            pass

    clicks_path = _resolve_existing_file(raw_root, ["yoochoose-clicks.dat"])
    buys_path = _resolve_existing_file(raw_root, ["yoochoose-buys.dat"])
    if not clicks_path or not buys_path:
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame(), {
            "raw_rows": 0,
            "normalized_rows": 0,
            "customer_profiles": 0,
            "status": "missing_files",
        }

    buys = pd.read_csv(
        buys_path,
        header=None,
        names=["session_id", "event_time", "item_id", "price", "quantity"],
    )
    buys["event_time"] = pd.to_datetime(buys["event_time"], errors="coerce")
    buys = buys.dropna(subset=["event_time"]).copy()
    buys["session_id"] = buys["session_id"].astype(str)
    buys["item_id"] = buys["item_id"].astype(str)
    buys["price"] = pd.to_numeric(buys["price"], errors="coerce").fillna(0.0)
    buys["quantity"] = pd.to_numeric(buys["quantity"], errors="coerce").fillna(1.0)
    buys = buys.loc[(buys["price"] > 0) & (buys["quantity"] > 0)].copy()
    if buys.empty:
        return pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS), pd.DataFrame(), {
            "raw_rows": 0,
            "normalized_rows": 0,
            "customer_profiles": 0,
            "status": "empty_buys",
        }

    session_ids = buys["session_id"].drop_duplicates().astype(str)
    max_sessions = 120000
    if session_ids.shape[0] > max_sessions:
        rng = np.random.default_rng(42)
        chosen_sessions = set(rng.choice(session_ids.to_numpy(), size=max_sessions, replace=False).tolist())
    else:
        chosen_sessions = set(session_ids.tolist())
    buys = buys.loc[buys["session_id"].isin(chosen_sessions)].copy()

    item_price_lookup = buys.groupby("item_id")["price"].median().to_dict()
    global_price = float(buys["price"].median()) if not buys.empty else 45.0
    buy_price_q = buys["price"].quantile([0.33, 0.67]).to_list()
    low_q, high_q = (buy_price_q + [global_price, global_price])[:2]

    click_parts: list[pd.DataFrame] = []
    raw_click_rows = 0
    for chunk in pd.read_csv(
        clicks_path,
        header=None,
        names=["session_id", "event_time", "item_id", "category"],
        dtype={"session_id": "string", "item_id": "string", "category": "string"},
        chunksize=700000,
    ):
        chunk["session_id"] = chunk["session_id"].astype(str)
        raw_click_rows += int(chunk.shape[0])
        filtered = chunk.loc[chunk["session_id"].isin(chosen_sessions)].copy()
        if filtered.empty:
            continue
        filtered["event_time"] = pd.to_datetime(filtered["event_time"], errors="coerce")
        filtered = filtered.dropna(subset=["event_time"])
        filtered["item_id"] = filtered["item_id"].astype(str)
        filtered["category"] = filtered["category"].fillna("0").astype(str)
        click_parts.append(filtered)

    clicks = pd.concat(click_parts, ignore_index=True) if click_parts else pd.DataFrame(columns=["session_id", "event_time", "item_id", "category"])
    item_category_lookup = (
        clicks.loc[clicks["category"].astype(str) != "0"]
        .groupby("item_id")["category"]
        .agg(lambda values: values.mode().iloc[0] if not values.mode().empty else "0")
        .to_dict()
        if not clicks.empty
        else {}
    )

    def _price_band(value: float) -> str:
        if value <= low_q:
            return "budget"
        if value >= high_q:
            return "premium"
        return "core"

    def _product_group(item_id: str, price: float) -> str:
        category = str(item_category_lookup.get(item_id, "0"))
        if category and category != "0":
            return f"yoochoose_cat_{category}"
        return f"yoochoose_{_price_band(price)}"

    buys["observed_order_value"] = (buys["price"] * buys["quantity"]).clip(lower=1.0, upper=10000.0)
    buys["price_anchor"] = buys["item_id"].map(item_price_lookup).fillna(global_price).clip(lower=1.0, upper=5000.0)
    buys["discount"] = 0.0
    buys["product_group"] = buys.apply(lambda row: _product_group(str(row["item_id"]), float(row["price"])), axis=1)
    buys["category_l2"] = buys["product_group"].astype(str)
    buys["category_l1"] = buys["product_group"].astype(str)
    buys["customer_key"] = buys["session_id"].astype(str)
    positive = pd.DataFrame(
        {
            "event_id": buys["session_id"].astype(str) + "-" + buys["item_id"].astype(str) + "-buy",
            "order_key": buys["session_id"].astype(str),
            "customer_key": buys["customer_key"],
            "event_time": buys["event_time"],
            "price": _clip_series(buys["price"], 1.0, 5000.0),
            "quantity": _clip_series(buys["quantity"], 1.0, 80.0),
            "observed_order_value": _clip_series(buys["observed_order_value"], 1.0, 10000.0),
            "price_anchor": _clip_series(buys["price_anchor"], 1.0, 5000.0),
            "discount": buys["discount"],
            "country": "yoochoose",
            "product_group": buys["product_group"].astype(str),
            "category_l1": buys["category_l1"].astype(str),
            "category_l2": buys["category_l2"].astype(str),
        }
    )

    profiles = _build_yoochoose_profiles(clicks, buys)
    positive_behavior, positive_profiles = _finalize_behavior_frame(positive, "yoochoose")
    if not positive_profiles.empty:
        profiles = profiles.drop_duplicates(subset=["customer_key"], keep="first")
        positive_profiles = positive_profiles.drop_duplicates(subset=["customer_key"], keep="first")
        profiles = profiles.merge(
            positive_profiles[["customer_key", "budget", "customer_type", "customer_frequency", "avg_order_value", "recency_days", "price_sensitivity_score"]],
            on="customer_key",
            how="outer",
            suffixes=("_session", "_positive"),
        )
        for column in ["budget", "customer_type", "customer_frequency", "avg_order_value", "recency_days", "price_sensitivity_score"]:
            session_col = f"{column}_session"
            positive_col = f"{column}_positive"
            if session_col in profiles.columns and positive_col in profiles.columns:
                profiles[column] = profiles[session_col].combine_first(profiles[positive_col])
        keep_columns = ["customer_key", "budget", "customer_type", "customer_frequency", "avg_order_value", "recency_days", "price_sensitivity_score"]
        profiles = profiles[keep_columns].copy()

    negative_behavior = pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS)
    if not clicks.empty:
        bought_pairs = buys[["session_id", "item_id"]].drop_duplicates().copy()
        bought_pairs["_purchased"] = 1
        negatives = clicks.merge(bought_pairs, on=["session_id", "item_id"], how="left")
        negatives = negatives.loc[negatives["_purchased"].isna()].copy()
        if not negatives.empty:
            negatives["customer_key"] = negatives["session_id"].astype(str)
            negatives["price"] = negatives["item_id"].map(item_price_lookup).fillna(global_price).astype(float)
            negatives["quantity"] = 1.0
            negatives["price_anchor"] = negatives["price"].clip(lower=1.0, upper=5000.0)
            negatives["discount"] = 0.0
            negatives["product_group"] = negatives.apply(lambda row: _product_group(str(row["item_id"]), float(row["price"])), axis=1)
            negatives["category_l1"] = negatives["product_group"].astype(str)
            negatives["category_l2"] = negatives["product_group"].astype(str)
            negatives = negatives.merge(profiles, on="customer_key", how="left")
            negatives["source_dataset"] = "yoochoose"
            negatives["dataset_source"] = "yoochoose"
            negatives["buy"] = 0
            negatives["negative_source"] = "clicked_not_bought"
            negatives["event_date"] = pd.to_datetime(negatives["event_time"], errors="coerce").dt.normalize()
            negatives["price_gap"] = 0.0
            negatives["customer_type"] = negatives["customer_type"].fillna("budget").astype(str)
            negatives["budget"] = negatives["budget"].fillna(negatives["price"] * 1.35).clip(lower=20.0, upper=3500.0)
            negatives["customer_frequency"] = negatives["customer_frequency"].fillna(0.12).astype(float)
            negatives["avg_order_value"] = negatives["avg_order_value"].fillna(negatives["price"]).clip(lower=1.0, upper=10000.0)
            negatives["recency_days"] = negatives["recency_days"].fillna(7.0).clip(lower=1.0, upper=3650.0)
            negatives["price_sensitivity_score"] = negatives["price_sensitivity_score"].fillna(0.62).clip(lower=0.08, upper=0.95)
            negative_behavior = negatives[REAL_BEHAVIOR_COLUMNS].copy()

    combined = pd.concat([positive_behavior, negative_behavior], ignore_index=True, sort=False)
    combined = combined.reindex(columns=REAL_BEHAVIOR_COLUMNS)
    cache_root.mkdir(parents=True, exist_ok=True)
    metrics = {
        "raw_rows": raw_click_rows + int(buys.shape[0]),
        "normalized_rows": int(combined.shape[0]),
        "customer_profiles": int(profiles.shape[0]),
        "positive_rows": int(positive_behavior.shape[0]),
        "negative_rows": int((combined["buy"] == 0).sum()) if not combined.empty else 0,
        "status": "loaded" if not combined.empty else "empty_after_cleaning",
    }
    try:
        import json

        combined.to_parquet(cache_behavior_path, index=False)
        profiles.to_parquet(cache_profiles_path, index=False)
        cache_meta_path.write_text(json.dumps(metrics, ensure_ascii=True, indent=2), encoding="utf-8")
    except Exception:
        pass
    return combined, profiles, metrics


def _load_coveo_frames(base_dir: Path) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    raw_root = base_dir / "raw" if (base_dir / "raw").exists() else base_dir
    samples_root = base_dir / "samples"
    search_path = _resolve_existing_file(raw_root, ["search_train.csv"]) or _resolve_existing_file(samples_root, ["search_train_sample.csv"])
    browse_path = _resolve_existing_file(raw_root, ["browsing_train.csv"]) or _resolve_existing_file(samples_root, ["browsing_train_sample.csv"])
    sku_path = _resolve_existing_file(raw_root, ["sku_to_content.csv"]) or _resolve_existing_file(samples_root, ["sku_to_content_sample.csv"])
    if not search_path or not sku_path:
        return {}, {
            "raw_rows": 0,
            "normalized_rows": 0,
            "product_rows": 0,
            "status": "missing_files",
        }

    search = _read_table(search_path).rename(columns=str.lower)
    sku = _read_table(sku_path).rename(columns=str.lower)
    browse = _read_table(browse_path).rename(columns=str.lower) if browse_path else pd.DataFrame()
    for frame in [search, sku, browse]:
        if not frame.empty:
            frame["dataset_source"] = "coveo"
            frame["source_dataset"] = "coveo"
    status = "sample_only_loaded" if "_sample" in search_path.name.lower() or "_sample" in sku_path.name.lower() else "loaded"
    return {
        "coveo_search": search,
        "coveo_sku_content": sku,
        "coveo_browsing": browse,
    }, {
        "raw_rows": int(search.shape[0]) + int(browse.shape[0]),
        "normalized_rows": int(search.shape[0]),
        "product_rows": int(sku.shape[0]),
        "status": status,
    }


def load_real_behavior_payload(data_dir: Path) -> RealBehaviorPayload:
    real_root = data_dir / "real"
    real_root.mkdir(parents=True, exist_ok=True)
    (real_root / "olist").mkdir(parents=True, exist_ok=True)
    (real_root / "online_retail").mkdir(parents=True, exist_ok=True)
    (real_root / "amazon_esci" / "raw").mkdir(parents=True, exist_ok=True)
    (real_root / "amazon_m2" / "raw").mkdir(parents=True, exist_ok=True)
    (real_root / "yoochoose" / "raw").mkdir(parents=True, exist_ok=True)
    (real_root / "coveo" / "raw").mkdir(parents=True, exist_ok=True)
    (real_root / "coveo" / "samples").mkdir(parents=True, exist_ok=True)

    olist_frame, olist_profiles, olist_metrics = _load_olist_behavior_frame(real_root / "olist")
    online_frame, online_profiles, online_metrics = _load_online_retail_behavior_frame(real_root / "online_retail")

    reference_frames = [frame for frame in [olist_frame, online_frame] if not frame.empty]
    reference_frame = pd.concat(reference_frames, ignore_index=True) if reference_frames else pd.DataFrame()
    retailrocket_dir = data_dir.parent / "market_engine" / "data" / "retailrocket"
    if not retailrocket_dir.exists():
        retailrocket_dir = data_dir / "retailrocket"
    retailrocket_frame, retailrocket_profiles, retailrocket_metrics = _load_retailrocket_behavior_frame(
        retailrocket_dir,
        reference_frame,
    )
    amazon_esci_frames, amazon_esci_metrics = _load_amazon_esci_frames(real_root / "amazon_esci")
    amazon_m2_frames, amazon_m2_metrics = _load_amazon_m2_frames(real_root / "amazon_m2")
    yoochoose_frame, yoochoose_profiles, yoochoose_metrics = _load_yoochoose_behavior_frame(
        real_root / "yoochoose",
        reference_frame,
    )
    coveo_frames, coveo_metrics = _load_coveo_frames(real_root / "coveo")

    frames = [frame for frame in [olist_frame, online_frame, retailrocket_frame, yoochoose_frame] if not frame.empty]
    profiles = [frame for frame in [olist_profiles, online_profiles, retailrocket_profiles, yoochoose_profiles] if not frame.empty]
    auxiliary_frames = {
        **amazon_esci_frames,
        **amazon_m2_frames,
        **coveo_frames,
    }

    if not frames:
        return RealBehaviorPayload(
            behavior_frame=pd.DataFrame(columns=REAL_BEHAVIOR_COLUMNS),
            customer_profiles=pd.DataFrame(),
            source_metrics={
                "olist": olist_metrics,
                "online_retail": online_metrics,
                "retailrocket": retailrocket_metrics,
                "amazon_esci": amazon_esci_metrics,
                "amazon_m2": amazon_m2_metrics,
                "yoochoose": yoochoose_metrics,
                "coveo": coveo_metrics,
            },
            auxiliary_frames=auxiliary_frames,
        )

    behavior_frame = pd.concat(frames, ignore_index=True)
    behavior_frame = _normalize_category_labels(behavior_frame)
    behavior_frame["data_source"] = behavior_frame["dataset_source"].astype(str)
    behavior_frame = normalize_by_source(behavior_frame)

    customer_profiles = pd.concat(profiles, ignore_index=True) if profiles else pd.DataFrame()
    return RealBehaviorPayload(
        behavior_frame=behavior_frame,
        customer_profiles=customer_profiles,
        source_metrics={
            "olist": olist_metrics,
            "online_retail": online_metrics,
            "retailrocket": retailrocket_metrics,
            "amazon_esci": amazon_esci_metrics,
            "amazon_m2": amazon_m2_metrics,
            "yoochoose": yoochoose_metrics,
            "coveo": coveo_metrics,
        },
        auxiliary_frames=auxiliary_frames,
    )

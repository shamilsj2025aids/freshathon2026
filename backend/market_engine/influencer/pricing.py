from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.core.config import Settings, get_settings


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@dataclass(slots=True)
class PricingOverride:
    cost_per_post: float
    currency: str
    source: str
    confidence: float


class CreatorPricingSheetStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = self.settings.influencer_pricing_import_enabled
        self.data_dir = self.settings.data_dir / "influencers" / "pricing"
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def count(self) -> int:
        return len(self._load_rows()) if self.enabled else 0

    def lookup(self, profile: dict[str, Any]) -> PricingOverride | None:
        if not self.enabled:
            return None

        influencer_id = str(profile.get("influencer_id", "")).strip().lower()
        handle = str(profile.get("handle", "")).strip().lower()
        platform = str(profile.get("primary_platform", "")).strip().lower()
        for row in self._load_rows():
            row_id = str(row.get("influencer_id", "")).strip().lower()
            row_handle = str(row.get("handle", "")).strip().lower()
            row_platform = str(row.get("platform", "")).strip().lower()
            if influencer_id and row_id and influencer_id == row_id:
                return self._to_override(row, platform)
            if handle and row_handle == handle and (not row_platform or row_platform == platform):
                return self._to_override(row, platform)
        return None

    @lru_cache(maxsize=1)
    def _load_rows(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for path in sorted(self.data_dir.glob("*.csv")):
            try:
                with path.open("r", encoding="utf-8-sig", newline="") as handle:
                    rows.extend(list(csv.DictReader(handle)))
            except Exception:
                continue
        for path in sorted(self.data_dir.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(payload, list):
                rows.extend([row for row in payload if isinstance(row, dict)])
            elif isinstance(payload, dict):
                rows.extend([row for row in payload.get("quotes", []) if isinstance(row, dict)])
        return rows

    def _to_override(self, row: dict[str, Any], platform: str) -> PricingOverride | None:
        if "instagram" in platform:
            amount = (
                _safe_float(row.get("reel_cost"))
                or _safe_float(row.get("post_cost"))
                or _safe_float(row.get("base_cost_per_post"))
            )
        elif "youtube" in platform:
            amount = (
                _safe_float(row.get("video_cost"))
                or _safe_float(row.get("integration_cost"))
                or _safe_float(row.get("base_cost_per_post"))
            )
        else:
            amount = _safe_float(row.get("base_cost_per_post"))
        if amount <= 0:
            return None
        return PricingOverride(
            cost_per_post=amount,
            currency=str(row.get("currency") or row.get("pricing_currency") or "INR").strip().upper() or "INR",
            source=str(row.get("rate_source") or "pricing_sheet_import").strip() or "pricing_sheet_import",
            confidence=min(max(_safe_float(row.get("pricing_confidence"), 0.84), 0.05), 1.0),
        )

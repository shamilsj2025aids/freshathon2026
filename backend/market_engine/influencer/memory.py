from __future__ import annotations

import csv
import json
import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from app.core.config import Settings, get_settings


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "general"


@dataclass(slots=True)
class CampaignMemorySignal:
    success_score: float
    visibility_lift: float
    conversion_lift: float
    roas: float
    campaign_count: int
    confidence: float


@dataclass(slots=True)
class CampaignMemoryRecord:
    key: str
    product_category: str
    price_band: str
    platform: str
    niche_slug: str
    source: str
    success_score: float
    visibility_lift: float
    conversion_lift: float
    roas: float
    campaign_count: int
    updated_at: str


class CampaignOutcomeMemoryStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = self.settings.campaign_outcome_memory_enabled
        self.import_dir = self.settings.data_dir / "influencers" / "outcomes"
        self.memory_dir = self.settings.data_dir / "influencers" / "memory"
        self.memory_path = self.memory_dir / "campaign_memory.json"
        self.log_path = self.memory_dir / "campaign_outcome_log.jsonl"
        self.import_dir.mkdir(parents=True, exist_ok=True)
        self.memory_dir.mkdir(parents=True, exist_ok=True)

    def entry_count(self) -> int:
        if not self.enabled:
            return 0
        return len(self._load_import_records()) + len(self._load_memory_records())

    def get_signal(
        self,
        *,
        profile: dict[str, Any],
        product_category: str,
        price_band: str,
    ) -> CampaignMemorySignal:
        if not self.enabled:
            return CampaignMemorySignal(0.0, 0.0, 0.0, 0.0, 0, 0.0)

        platform = str(profile.get("primary_platform", "")).strip().lower() or "unknown"
        niche_slug = _slug(str(profile.get("niche", "")))
        sources = [*self._load_import_records(), *self._load_memory_records()]
        weighted_matches: list[tuple[CampaignMemoryRecord, float]] = []
        for record in sources:
            weight = self._match_weight(
                record=record,
                product_category=product_category,
                price_band=price_band,
                platform=platform,
                niche_slug=niche_slug,
            )
            if weight > 0:
                weighted_matches.append((record, weight))

        if not weighted_matches:
            return CampaignMemorySignal(0.0, 0.0, 0.0, 0.0, 0, 0.0)

        total_weight = sum(weight * max(record.campaign_count, 1) for record, weight in weighted_matches)
        success = sum(record.success_score * weight * max(record.campaign_count, 1) for record, weight in weighted_matches) / total_weight
        visibility = sum(record.visibility_lift * weight * max(record.campaign_count, 1) for record, weight in weighted_matches) / total_weight
        conversion = sum(record.conversion_lift * weight * max(record.campaign_count, 1) for record, weight in weighted_matches) / total_weight
        roas = sum(record.roas * weight * max(record.campaign_count, 1) for record, weight in weighted_matches) / total_weight
        count = sum(record.campaign_count for record, _ in weighted_matches)
        confidence = _clip((count / 14.0) * min(max(total_weight / max(len(weighted_matches), 1), 0.35), 1.0), 0.08, 1.0)
        return CampaignMemorySignal(
            success_score=round(success, 4),
            visibility_lift=round(visibility, 4),
            conversion_lift=round(conversion, 4),
            roas=round(roas, 4),
            campaign_count=int(count),
            confidence=round(confidence, 4),
        )

    def record_campaign_batch(
        self,
        *,
        config: Any,
        product_category: str,
        price_band: str,
        top_influencers: list[dict[str, Any]],
        daily_metrics: list[Any],
        social_channel_share: float,
        social_channel_conversion: float,
        recommendation_lift: float,
    ) -> None:
        if not self.enabled or not top_influencers:
            return

        memory_records = {record.key: record for record in self._load_memory_records()}
        friction_total = sum(_safe_int(getattr(metric, "returns", 0)) + _safe_int(getattr(metric, "cancellations", 0)) for metric in daily_metrics)
        buyer_total = sum(_safe_int(getattr(metric, "buyers", 0)) for metric in daily_metrics)
        friction_rate = friction_total / max(buyer_total, 1)
        market_conversion = buyer_total / max(getattr(config, "agent_count", buyer_total) or 1, 1)
        visibility_average = (
            sum(_safe_float(getattr(metric, "target_visibility_rate", 0.0)) for metric in daily_metrics) / max(len(daily_metrics), 1)
            if daily_metrics
            else 0.0
        )
        now = datetime.now(timezone.utc).isoformat()

        for rank, suggestion in enumerate(top_influencers, start=1):
            platform = str(suggestion.get("primary_platform", "unknown")).lower()
            niche_slug = _slug(str(suggestion.get("niche", "")))
            key = self._record_key(product_category=product_category, price_band=price_band, platform=platform, niche_slug=niche_slug)
            success = _clip(
                _safe_float(suggestion.get("fit_score")) * 0.24
                + min(_safe_float(suggestion.get("expected_visibility_lift")) / 0.28, 1.0) * 0.16
                + min(_safe_float(suggestion.get("expected_conversion_lift")) / 0.11, 1.0) * 0.18
                + min(_safe_float(suggestion.get("estimated_roas")) / 4.5, 1.0) * 0.18
                + min(market_conversion / 0.65, 1.0) * 0.14
                + min(social_channel_conversion / 0.25, 1.0) * 0.06
                + min(recommendation_lift / 0.18, 1.0) * 0.05
                + min(visibility_average / 0.55, 1.0) * 0.03
                - friction_rate * 0.08
                - (rank - 1) * 0.015,
                0.02,
                0.98,
            )
            record = memory_records.get(key)
            if record is None:
                record = CampaignMemoryRecord(
                    key=key,
                    product_category=product_category,
                    price_band=price_band,
                    platform=platform,
                    niche_slug=niche_slug,
                    source=str(suggestion.get("source") or "simulation_memory"),
                    success_score=success,
                    visibility_lift=_safe_float(suggestion.get("expected_visibility_lift")),
                    conversion_lift=_safe_float(suggestion.get("expected_conversion_lift")),
                    roas=_safe_float(suggestion.get("estimated_roas")),
                    campaign_count=1,
                    updated_at=now,
                )
            else:
                prior = max(record.campaign_count, 1)
                next_count = prior + 1
                record.success_score = ((record.success_score * prior) + success) / next_count
                record.visibility_lift = ((record.visibility_lift * prior) + _safe_float(suggestion.get("expected_visibility_lift"))) / next_count
                record.conversion_lift = ((record.conversion_lift * prior) + _safe_float(suggestion.get("expected_conversion_lift"))) / next_count
                record.roas = ((record.roas * prior) + _safe_float(suggestion.get("estimated_roas"))) / next_count
                record.campaign_count = next_count
                record.updated_at = now
            memory_records[key] = record
            self._append_log(
                {
                    "recorded_at": now,
                    "product_name": str(getattr(config, "product_name", "")),
                    "product_category": product_category,
                    "price_band": price_band,
                    "platform": platform,
                    "niche": str(suggestion.get("niche", "")),
                    "influencer_id": str(suggestion.get("influencer_id", "")),
                    "source": str(suggestion.get("source", "")),
                    "success_score": round(success, 4),
                    "expected_visibility_lift": round(_safe_float(suggestion.get("expected_visibility_lift")), 4),
                    "expected_conversion_lift": round(_safe_float(suggestion.get("expected_conversion_lift")), 4),
                    "estimated_roas": round(_safe_float(suggestion.get("estimated_roas")), 4),
                }
            )

        self._save_memory_records(memory_records.values())
        type(self)._load_memory_records.cache_clear()

    @lru_cache(maxsize=1)
    def _load_memory_records(self) -> list[CampaignMemoryRecord]:
        if not self.memory_path.exists():
            return []
        try:
            payload = json.loads(self.memory_path.read_text(encoding="utf-8"))
        except Exception:
            return []
        rows = payload.get("records", []) if isinstance(payload, dict) else []
        records: list[CampaignMemoryRecord] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            records.append(
                CampaignMemoryRecord(
                    key=str(row.get("key", "")),
                    product_category=str(row.get("product_category", "general")),
                    price_band=str(row.get("price_band", "core")),
                    platform=str(row.get("platform", "unknown")),
                    niche_slug=str(row.get("niche_slug", "general")),
                    source=str(row.get("source", "simulation_memory")),
                    success_score=_safe_float(row.get("success_score")),
                    visibility_lift=_safe_float(row.get("visibility_lift")),
                    conversion_lift=_safe_float(row.get("conversion_lift")),
                    roas=_safe_float(row.get("roas")),
                    campaign_count=max(_safe_int(row.get("campaign_count"), 1), 1),
                    updated_at=str(row.get("updated_at", "")),
                )
            )
        return records

    @lru_cache(maxsize=1)
    def _load_import_records(self) -> list[CampaignMemoryRecord]:
        records: list[CampaignMemoryRecord] = []
        for path in sorted(self.import_dir.glob("*.csv")):
            try:
                with path.open("r", encoding="utf-8-sig", newline="") as handle:
                    rows = list(csv.DictReader(handle))
            except Exception:
                continue
            records.extend(self._rows_to_records(rows))
        for path in sorted(self.import_dir.glob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(payload, list):
                rows = [row for row in payload if isinstance(row, dict)]
            elif isinstance(payload, dict):
                rows = [row for row in payload.get("outcomes", []) if isinstance(row, dict)]
            else:
                rows = []
            records.extend(self._rows_to_records(rows))
        return records

    def _rows_to_records(self, rows: Iterable[dict[str, Any]]) -> list[CampaignMemoryRecord]:
        records: list[CampaignMemoryRecord] = []
        for row in rows:
            product_category = str(row.get("product_category") or row.get("category") or "general").strip().lower()
            price_band = str(row.get("price_band") or "core").strip().lower() or "core"
            platform = str(row.get("platform") or "unknown").strip().lower() or "unknown"
            niche_slug = _slug(str(row.get("niche") or row.get("niche_slug") or "general"))
            records.append(
                CampaignMemoryRecord(
                    key=self._record_key(
                        product_category=product_category,
                        price_band=price_band,
                        platform=platform,
                        niche_slug=niche_slug,
                    ),
                    product_category=product_category,
                    price_band=price_band,
                    platform=platform,
                    niche_slug=niche_slug,
                    source=str(row.get("source") or "historical_import").strip() or "historical_import",
                    success_score=_clip(_safe_float(row.get("success_score"), 0.62), 0.02, 0.99),
                    visibility_lift=_clip(_safe_float(row.get("visibility_lift"), 0.08), 0.0, 0.4),
                    conversion_lift=_clip(_safe_float(row.get("conversion_lift"), 0.03), 0.0, 0.2),
                    roas=max(_safe_float(row.get("roas"), 1.6), 0.0),
                    campaign_count=max(_safe_int(row.get("campaign_count"), 1), 1),
                    updated_at=str(row.get("updated_at") or datetime.now(timezone.utc).isoformat()),
                )
            )
        return records

    def _save_memory_records(self, records: Iterable[CampaignMemoryRecord]) -> None:
        payload = {
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "records": [asdict(record) for record in records],
        }
        self.memory_path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")

    def _append_log(self, row: dict[str, Any]) -> None:
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=True) + "\n")

    def _match_weight(
        self,
        *,
        record: CampaignMemoryRecord,
        product_category: str,
        price_band: str,
        platform: str,
        niche_slug: str,
    ) -> float:
        weight = 0.0
        if record.product_category == product_category:
            weight += 0.36
        if record.platform == platform:
            weight += 0.26
        if record.price_band == price_band:
            weight += 0.18
        if record.niche_slug == niche_slug:
            weight += 0.2
        return weight

    def _record_key(self, *, product_category: str, price_band: str, platform: str, niche_slug: str) -> str:
        return f"{product_category}|{price_band}|{platform}|{niche_slug}"

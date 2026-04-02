from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

from app.core.config import Settings, get_settings


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "general"


def _tokenize(value: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", value.lower())
    return {token for token in cleaned.split() if token}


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


def _parse_tags(value: Any) -> set[str]:
    if isinstance(value, list):
        return {str(item).strip().lower() for item in value if str(item).strip()}
    if value is None:
        return set()
    text = str(value).strip()
    if not text:
        return set()
    if text.startswith("[") and text.endswith("]"):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            return {str(item).strip().lower() for item in parsed if str(item).strip()}
    return {token.strip().lower() for token in re.split(r"[|,/;]+", text) if token.strip()}


class InstagramCreatorDataClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = self.settings.instagram_creator_import_enabled
        self.data_dir = self.settings.data_dir / "influencers" / "instagram"
        self.data_dir.mkdir(parents=True, exist_ok=True)

    def discover(
        self,
        *,
        product_name: str,
        category: str,
        product_tags: set[str],
        price_band: str,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        if not self.enabled:
            return []

        query_tokens = _tokenize(f"{product_name} {category}")
        profiles = self._load_profiles()
        ranked = sorted(
            profiles,
            key=lambda profile: self._match_score(
                profile=profile,
                product_tags=product_tags,
                query_tokens=query_tokens,
                category=category,
                price_band=price_band,
            ),
            reverse=True,
        )
        filtered = [profile for profile in ranked if profile.get("_match_score", 0.0) >= 0.18]
        return filtered[:limit]

    def count(self) -> int:
        return len(self._load_profiles()) if self.enabled else 0

    @lru_cache(maxsize=1)
    def _load_profiles(self) -> list[dict[str, Any]]:
        profiles: list[dict[str, Any]] = []
        for path in sorted(self.data_dir.glob("*.csv")):
            profiles.extend(self._load_csv(path))
        for path in sorted(self.data_dir.glob("*.json")):
            profiles.extend(self._load_json(path))
        return profiles

    def _load_csv(self, path: Path) -> list[dict[str, Any]]:
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                reader = csv.DictReader(handle)
                return [profile for row in reader if (profile := self._normalize_row(row, source_path=path))]
        except Exception:
            return []

    def _load_json(self, path: Path) -> list[dict[str, Any]]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []

        rows: Iterable[dict[str, Any]]
        if isinstance(payload, list):
            rows = [row for row in payload if isinstance(row, dict)]
        elif isinstance(payload, dict):
            rows = [row for row in payload.get("creators", []) if isinstance(row, dict)]
        else:
            rows = []
        return [profile for row in rows if (profile := self._normalize_row(row, source_path=path))]

    def _normalize_row(self, row: dict[str, Any], *, source_path: Path) -> dict[str, Any] | None:
        handle = str(row.get("handle") or row.get("instagram_handle") or "").strip()
        name = str(row.get("name") or row.get("creator_name") or "").strip()
        if not handle and not name:
            return None
        if handle and not handle.startswith("@"):
            handle = f"@{handle.lstrip('@')}"
        if not name:
            name = handle.lstrip("@").replace("_", " ").title()

        niche = str(row.get("niche") or row.get("category_focus") or "Instagram commerce creator").strip()
        audience_focus = str(row.get("audience_focus") or row.get("audience") or "High-intent social shoppers").strip()
        campaign_angle = str(
            row.get("campaign_angle")
            or row.get("content_style")
            or row.get("hook_style")
            or "short-form product discovery and social proof storytelling"
        ).strip()
        tags = _parse_tags(row.get("tags")) or _tokenize(f"{niche} {audience_focus} {campaign_angle}")
        followers = _safe_int(row.get("follower_count") or row.get("followers") or row.get("subscriber_count"), 0)
        estimated_reach_k = _safe_int(row.get("estimated_reach_k"), 0)
        if estimated_reach_k <= 0:
            base_reach = max(followers * _safe_float(row.get("reach_multiplier"), 0.14), 12000)
            estimated_reach_k = max(int(base_reach / 1000), 12)

        engagement_rate = _safe_float(row.get("engagement_rate"), 0.045)
        trust_score = _safe_float(row.get("trust_score"), 0.72)
        social_strength = _safe_float(row.get("social_strength"), 0.96)
        price_band = str(row.get("price_band") or "core").strip().lower() or "core"
        audience_geography = str(row.get("audience_geography") or self.settings.influencer_region_code).strip() or self.settings.influencer_region_code
        audience_language = str(row.get("audience_language") or self.settings.influencer_language).strip() or self.settings.influencer_language
        geography_alignment = _safe_float(row.get("geography_alignment"), 0.82)
        audience_quality_score = _safe_float(row.get("audience_quality_score"), _clip(engagement_rate * 4.0 + trust_score * 0.3, 0.36, 0.92))
        authenticity_score = _safe_float(row.get("authenticity_score"), _clip(audience_quality_score * 0.78 + 0.12, 0.38, 0.95))
        category_performance_score = _safe_float(row.get("category_performance_score"), 0.68)
        historical_performance_score = _safe_float(row.get("historical_performance_score"), category_performance_score)
        brand_safety_score = _safe_float(row.get("brand_safety_score"), 0.82)
        content_style_fit = _safe_float(row.get("content_style_fit"), 0.76)
        sponsorship_saturation = _safe_float(row.get("sponsorship_saturation"), 0.18)
        competitor_history_score = _safe_float(row.get("competitor_history_score"), 0.1)
        cross_platform_score = _safe_float(row.get("cross_platform_score"), 0.48)
        estimated_cost_per_post = _safe_float(row.get("estimated_cost_per_post"), max(estimated_reach_k * 7.4, 8500.0))
        pricing_currency = str(row.get("pricing_currency") or "INR").strip().upper() or "INR"
        follower_count = followers if followers > 0 else estimated_reach_k * 4_500
        platform_alignment = {
            "Instagram": _safe_float(row.get("instagram_alignment"), 0.97),
            "YouTube": _safe_float(row.get("youtube_alignment"), 0.34),
            "Threads": _safe_float(row.get("threads_alignment"), 0.52),
        }
        profile_url = str(
            row.get("profile_url")
            or row.get("channel_url")
            or f"https://www.instagram.com/{handle.lstrip('@')}/"
        ).strip()
        return {
            "influencer_id": str(row.get("influencer_id") or _slug(f"instagram-{handle or name}")),
            "name": name,
            "handle": handle or f"@{_slug(name).replace('-', '_')}",
            "source": "instagram_import",
            "primary_platform": "Instagram",
            "secondary_platform": str(row.get("secondary_platform") or "Threads").strip() or "Threads",
            "niche": niche,
            "audience_focus": audience_focus,
            "campaign_angle": campaign_angle,
            "tags": tags,
            "budget_affinity": _safe_float(row.get("budget_affinity"), 0.32),
            "premium_affinity": _safe_float(row.get("premium_affinity"), 0.24),
            "impulsive_affinity": _safe_float(row.get("impulsive_affinity"), 0.44),
            "engagement_rate": _clip(engagement_rate, 0.01, 0.18),
            "estimated_reach_k": estimated_reach_k,
            "trust_score": _clip(trust_score, 0.22, 0.96),
            "social_strength": _clip(social_strength, 0.35, 0.99),
            "platform_alignment": platform_alignment,
            "price_band": price_band,
            "audience_geography": audience_geography,
            "audience_language": audience_language,
            "geography_alignment": _clip(geography_alignment, 0.2, 1.0),
            "audience_quality_score": _clip(audience_quality_score, 0.2, 0.98),
            "authenticity_score": _clip(authenticity_score, 0.2, 0.98),
            "category_performance_score": _clip(category_performance_score, 0.18, 0.98),
            "historical_performance_score": _clip(historical_performance_score, 0.18, 0.98),
            "brand_safety_score": _clip(brand_safety_score, 0.18, 0.99),
            "content_style_fit": _clip(content_style_fit, 0.18, 0.99),
            "sponsorship_saturation": _clip(sponsorship_saturation, 0.0, 0.95),
            "competitor_history_score": _clip(competitor_history_score, 0.0, 0.95),
            "cross_platform_score": _clip(cross_platform_score, 0.0, 0.98),
            "estimated_cost_per_post": max(estimated_cost_per_post, 2500.0),
            "pricing_currency": pricing_currency,
            "subscriber_count": follower_count,
            "channel_url": profile_url,
            "thumbnail_url": str(row.get("thumbnail_url") or "").strip() or None,
            "recent_relevant_videos": _safe_int(row.get("recent_relevant_posts") or row.get("recent_relevant_videos"), 0),
            "import_path": str(source_path),
        }

    def _match_score(
        self,
        *,
        profile: dict[str, Any],
        product_tags: set[str],
        query_tokens: set[str],
        category: str,
        price_band: str,
    ) -> float:
        tags = {str(tag).lower() for tag in profile.get("tags", set())}
        overlap = len(product_tags.intersection(tags))
        name_tokens = _tokenize(
            " ".join(
                [
                    str(profile.get("name", "")),
                    str(profile.get("niche", "")),
                    str(profile.get("audience_focus", "")),
                    str(profile.get("campaign_angle", "")),
                ]
            )
        )
        token_overlap = len(query_tokens.intersection(name_tokens))
        price_fit = 1.0 if str(profile.get("price_band", "core")) == price_band else 0.72
        score = _clip(
            overlap * 0.18
            + token_overlap * 0.08
            + float(profile.get("engagement_rate", 0.04)) * 2.2
            + float(profile.get("audience_quality_score", 0.5)) * 0.26
            + float(profile.get("authenticity_score", 0.5)) * 0.18
            + price_fit * 0.14
            + (0.12 if category.replace("_", " ") in str(profile.get("niche", "")).lower() else 0.0),
            0.0,
            1.4,
        )
        profile["_match_score"] = round(score, 4)
        return score

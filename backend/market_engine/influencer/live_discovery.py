from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from market_engine.recommendation.ontology import (
    infer_semantic_category,
    semantic_category_family,
    semantic_profile_overlap,
)


def _slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "general"


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


def _tokenize(value: str) -> set[str]:
    cleaned = re.sub(r"[^a-z0-9]+", " ", value.lower())
    return {token for token in cleaned.split() if token}


def _contains_brand_channel(title: str, description: str) -> bool:
    text = f"{title} {description}".lower()
    blocked = ("official", "customer care", "brand", "shop", "store", "outlet", "company", "pvt ltd")
    return any(token in text for token in blocked)


def _safe_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _safe_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _json_safe(value: Any) -> Any:
    if isinstance(value, set):
        return sorted(value)
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


class YouTubeInfluencerDiscoveryClient:
    search_url = "https://www.googleapis.com/youtube/v3/search"
    channels_url = "https://www.googleapis.com/youtube/v3/channels"
    playlist_items_url = "https://www.googleapis.com/youtube/v3/playlistItems"
    videos_url = "https://www.googleapis.com/youtube/v3/videos"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.enabled = bool(
            self.settings.live_influencer_discovery_enabled and self.settings.youtube_data_api_key
        )
        self.cache_dir = self.settings.data_dir / "influencers" / "cache"
        self.cache_dir.mkdir(parents=True, exist_ok=True)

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

        cache_path = self._cache_path(product_name, category, price_band)
        cached = self._read_cache(cache_path)
        if cached is not None:
            return cached[:limit]

        queries = self._build_queries(product_name=product_name, category=category, product_tags=product_tags)
        channel_ids: list[str] = []
        for query, search_type in queries:
            channel_ids.extend(self._search_channels(query, search_type=search_type))
        channel_ids = list(dict.fromkeys(channel_ids))[:18]
        if not channel_ids:
            self._write_cache(cache_path, [])
            return []

        profiles = self._load_channel_profiles(
            channel_ids=channel_ids,
            product_name=product_name,
            category=category,
            product_tags=product_tags,
            price_band=price_band,
        )
        self._write_cache(cache_path, profiles)
        return profiles[:limit]

    def _cache_path(self, product_name: str, category: str, price_band: str) -> Path:
        return self.cache_dir / f"{_slug(product_name)}-{_slug(category)}-{_slug(price_band)}-v6.json"

    def _read_cache(self, path: Path) -> list[dict[str, Any]] | None:
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return None
        cached_at = payload.get("cached_at")
        if not isinstance(cached_at, str):
            return None
        try:
            cached_dt = datetime.fromisoformat(cached_at)
        except ValueError:
            return None
        if datetime.now(timezone.utc) - cached_dt > timedelta(hours=max(self.settings.influencer_cache_ttl_hours, 1)):
            return None
        profiles = payload.get("profiles")
        return profiles if isinstance(profiles, list) else None

    def _write_cache(self, path: Path, profiles: list[dict[str, Any]]) -> None:
        payload = {
            "cached_at": datetime.now(timezone.utc).isoformat(),
            "profiles": _json_safe(profiles),
        }
        path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")

    def _build_queries(self, *, product_name: str, category: str, product_tags: set[str]) -> list[tuple[str, str]]:
        queries: list[tuple[str, str]] = [(f"{product_name} review", "video")]
        if {"bottle", "hydration", "wellness", "fitness"} & product_tags:
            queries.extend(
                [
                    ("water bottle review", "video"),
                    ("hydration bottle review", "video"),
                    ("fitness lifestyle india", "channel"),
                    ("wellness routine india", "channel"),
                ]
            )
        elif {"kitchen", "cooker", "cooking", "lunch"} & product_tags:
            queries.extend(
                [
                    ("pressure cooker review", "video"),
                    ("kitchen utility review", "video"),
                    ("home cooking india", "channel"),
                    ("kitchen hacks india", "channel"),
                ]
            )
        elif {"tech", "gadgets", "audio", "phone"} & product_tags:
            queries.extend(
                [
                    ("tech review channel", "video"),
                    ("gadget buying guide", "video"),
                    ("tech youtuber india", "channel"),
                    ("gadget review india", "channel"),
                ]
            )
        elif {"beauty", "fashion", "style"} & product_tags:
            queries.extend(
                [
                    ("beauty review channel", "video"),
                    ("daily routine product review", "video"),
                    ("beauty influencer india", "channel"),
                    ("skincare routine india", "channel"),
                ]
            )
        elif {"home", "decor", "bed", "bath", "comfort"} & product_tags:
            queries.extend(
                [
                    ("home product review", "video"),
                    ("bedsheet review", "video"),
                    ("home decor india", "channel"),
                    ("family lifestyle india", "channel"),
                ]
            )
        else:
            category_phrase = category.replace("_", " ").strip() or "product"
            queries.append((f"{category_phrase} buying guide", "video"))
        deduped: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for query in queries:
            if query not in seen:
                seen.add(query)
                deduped.append(query)
        return deduped[:5]

    def _search_channels(self, query: str, *, search_type: str) -> list[str]:
        params = {
            "part": "snippet",
            "type": search_type,
            "q": query,
            "maxResults": 8 if search_type == "channel" else 10,
            "regionCode": self.settings.influencer_region_code,
            "relevanceLanguage": self.settings.influencer_language,
            "key": self.settings.youtube_data_api_key,
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                response = client.get(self.search_url, params=params)
                response.raise_for_status()
                items = response.json().get("items", [])
        except Exception:
            return []

        channel_ids: list[str] = []
        for item in items:
            channel_id = (
                item.get("snippet", {}).get("channelId")
                or item.get("id", {}).get("channelId")
                or item.get("id")
            )
            if isinstance(channel_id, str) and channel_id:
                channel_ids.append(channel_id)
        return channel_ids

    def _load_channel_profiles(
        self,
        *,
        channel_ids: list[str],
        product_name: str,
        category: str,
        product_tags: set[str],
        price_band: str,
    ) -> list[dict[str, Any]]:
        params = {
            "part": "snippet,statistics,brandingSettings,contentDetails",
            "id": ",".join(channel_ids),
            "key": self.settings.youtube_data_api_key,
        }
        try:
            with httpx.Client(timeout=20.0) as client:
                response = client.get(self.channels_url, params=params)
                response.raise_for_status()
                items = response.json().get("items", [])
        except Exception:
            return []

        profiles: list[dict[str, Any]] = []
        target_semantic_category = infer_semantic_category(product_name=product_name, raw_category=category)
        target_family = semantic_category_family(target_semantic_category)
        for item in items:
            snippet = item.get("snippet", {}) or {}
            statistics = item.get("statistics", {}) or {}
            branding = item.get("brandingSettings", {}).get("channel", {}) or {}
            content_details = item.get("contentDetails", {}) or {}

            title = str(snippet.get("title", "")).strip()
            description = str(snippet.get("description", "")).strip()
            if not title or _contains_brand_channel(title, description):
                continue

            subscribers = _safe_int(statistics.get("subscriberCount"))
            views = _safe_int(statistics.get("viewCount"))
            videos = max(_safe_int(statistics.get("videoCount")), 1)
            if subscribers < 500 or videos < 8:
                continue

            combined_tags = _tokenize(" ".join([title, description, branding.get("keywords", "")]))
            overlap = len(product_tags.intersection(combined_tags))
            if overlap == 0 and category.replace("_", " ").lower() not in description.lower():
                continue

            uploads_playlist = (
                content_details.get("relatedPlaylists", {}).get("uploads")
                if isinstance(content_details.get("relatedPlaylists"), dict)
                else None
            )
            recent_signals = self._recent_video_signals(
                uploads_playlist_id=str(uploads_playlist or ""),
                product_tags=product_tags,
                product_name=product_name,
            )

            avg_views_per_video = views / videos
            geography = str(snippet.get("country") or self.settings.influencer_region_code)
            language = self._infer_language(
                text=" ".join([title, description, branding.get("keywords", "")]),
                recent_signals=recent_signals,
            )
            geography_alignment = self._geography_alignment(geography)
            language_alignment = 0.9 if language.startswith(self.settings.influencer_language[:2]) else 0.72
            engagement_rate = max(
                recent_signals["engagement_rate"],
                _clip(avg_views_per_video / max(subscribers, 1), 0.01, 0.14),
            )
            audience_quality = _clip(
                recent_signals["engagement_quality"] * 0.38
                + recent_signals["relevance_ratio"] * 0.18
                + geography_alignment * 0.12
                + language_alignment * 0.1
                + recent_signals["consistency_score"] * 0.12
                + recent_signals["cross_platform_score"] * 0.1,
                0.24,
                0.94,
            )
            authenticity_score = _clip(
                recent_signals["authenticity_score"] * 0.52
                + recent_signals["comment_quality_score"] * 0.18
                + recent_signals["consistency_score"] * 0.14
                + recent_signals["brand_safety_score"] * 0.16,
                0.22,
                0.94,
            )
            trust_score = _clip(
                0.34
                + min(subscribers / 250000, 0.18)
                + audience_quality * 0.18
                + authenticity_score * 0.14
                + recent_signals["category_performance_score"] * 0.08
                + geography_alignment * 0.04
                + language_alignment * 0.04,
                0.36,
                0.96,
            )
            price_band_inferred = (
                "premium"
                if any(token in combined_tags for token in {"luxury", "premium", "flagship"})
                else "value"
                if any(token in combined_tags for token in {"budget", "affordable", "under"})
                else price_band
            )
            budget_affinity = 0.58 if price_band_inferred == "value" else 0.2 if price_band_inferred == "premium" else 0.34
            premium_affinity = 0.62 if price_band_inferred == "premium" else 0.12 if price_band_inferred == "value" else 0.28
            impulsive_affinity = _clip(0.24 + engagement_rate * 0.95 + recent_signals["sponsorship_saturation"] * 0.08, 0.18, 0.62)
            profile_tags = combined_tags.union(recent_signals["aggregate_tags"])
            profile_semantic_category = infer_semantic_category(product_name=" ".join(sorted(profile_tags)))
            profile_family = semantic_category_family(profile_semantic_category)
            semantic_fit = semantic_profile_overlap(profile_tags, target_semantic_category)
            if semantic_fit < 0.14 and profile_family not in {target_family, "general"}:
                continue

            niche = self._infer_niche(
                profile_tags,
                category,
                target_semantic_category=target_semantic_category,
                profile_semantic_category=profile_semantic_category,
            )
            audience_focus = self._infer_audience_focus(
                profile_tags,
                category,
                target_semantic_category=target_semantic_category,
            )
            campaign_angle = self._infer_campaign_angle(
                product_name,
                category,
                profile_tags,
                target_semantic_category=target_semantic_category,
            )
            custom_url = str(snippet.get("customUrl", "")).strip()
            handle = f"@{custom_url.lstrip('@')}" if custom_url else f"@{_slug(title)}"
            estimated_cost_per_post = self._estimate_cost_per_post_inr(
                subscribers=subscribers,
                avg_recent_views=recent_signals["avg_recent_views"],
                engagement_rate=engagement_rate,
                sponsorship_saturation=recent_signals["sponsorship_saturation"],
            )
            profiles.append(
                {
                    "influencer_id": f"youtube:{item.get('id')}",
                    "name": title,
                    "handle": handle,
                    "primary_platform": "YouTube",
                    "secondary_platform": "Instagram" if recent_signals["cross_platform_score"] >= 0.42 else "Shorts",
                    "niche": niche,
                    "audience_focus": audience_focus,
                    "campaign_angle": campaign_angle,
                    "tags": profile_tags,
                    "semantic_category": profile_semantic_category,
                    "semantic_fit": round(semantic_fit, 4),
                    "budget_affinity": budget_affinity,
                    "premium_affinity": premium_affinity,
                    "impulsive_affinity": impulsive_affinity,
                    "engagement_rate": round(engagement_rate, 4),
                    "estimated_reach_k": int(round(subscribers / 1000)),
                    "trust_score": round(trust_score, 4),
                    "social_strength": round(_clip(engagement_rate * 4.8 + recent_signals["cross_platform_score"] * 0.1, 0.46, 0.94), 4),
                    "platform_alignment": {
                        "YouTube": 0.96,
                        "Instagram": 0.68 if recent_signals["cross_platform_score"] >= 0.42 else 0.54,
                    },
                    "price_band": price_band_inferred,
                    "source": "youtube_live",
                    "subscriber_count": subscribers,
                    "channel_url": f"https://www.youtube.com/channel/{item.get('id')}",
                    "thumbnail_url": (
                        snippet.get("thumbnails", {}).get("high", {}).get("url")
                        or snippet.get("thumbnails", {}).get("default", {}).get("url")
                        or ""
                    ),
                    "audience_geography": geography,
                    "audience_language": language,
                    "geography_alignment": round(geography_alignment, 4),
                    "audience_quality_score": round(audience_quality, 4),
                    "authenticity_score": round(authenticity_score, 4),
                    "category_performance_score": round(recent_signals["category_performance_score"], 4),
                    "historical_performance_score": round(recent_signals["category_performance_score"], 4),
                    "brand_safety_score": round(recent_signals["brand_safety_score"], 4),
                    "content_style_fit": round(recent_signals["content_style_fit"], 4),
                    "cross_platform_score": round(recent_signals["cross_platform_score"], 4),
                    "sponsorship_saturation": round(recent_signals["sponsorship_saturation"], 4),
                    "competitor_history_score": round(recent_signals["competitor_mention_rate"], 4),
                    "recent_relevant_videos": int(recent_signals["relevant_videos"]),
                    "estimated_cost_per_post": round(estimated_cost_per_post, 2),
                    "pricing_currency": "INR",
                }
            )

        profiles.sort(
            key=lambda profile: (
                float(profile.get("audience_quality_score", 0.0)),
                float(profile.get("authenticity_score", 0.0)),
                float(profile.get("category_performance_score", 0.0)),
                float(profile.get("trust_score", 0.0)),
                int(profile.get("estimated_reach_k", 0)),
            ),
            reverse=True,
        )
        return profiles[:12]

    def _recent_video_signals(
        self,
        *,
        uploads_playlist_id: str,
        product_tags: set[str],
        product_name: str,
    ) -> dict[str, Any]:
        if not uploads_playlist_id:
            return self._empty_recent_signals()

        playlist_params = {
            "part": "contentDetails,snippet",
            "playlistId": uploads_playlist_id,
            "maxResults": 6,
            "key": self.settings.youtube_data_api_key,
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                playlist_response = client.get(self.playlist_items_url, params=playlist_params)
                playlist_response.raise_for_status()
                playlist_items = playlist_response.json().get("items", [])
        except Exception:
            return self._empty_recent_signals()

        video_ids: list[str] = []
        raw_titles: list[str] = []
        raw_descriptions: list[str] = []
        for item in playlist_items:
            content_details = item.get("contentDetails", {}) or {}
            snippet = item.get("snippet", {}) or {}
            video_id = str(content_details.get("videoId") or "").strip()
            if video_id:
                video_ids.append(video_id)
                raw_titles.append(str(snippet.get("title", "")))
                raw_descriptions.append(str(snippet.get("description", "")))
        if not video_ids:
            return self._empty_recent_signals()

        video_params = {
            "part": "snippet,statistics",
            "id": ",".join(video_ids),
            "key": self.settings.youtube_data_api_key,
        }
        try:
            with httpx.Client(timeout=15.0) as client:
                video_response = client.get(self.videos_url, params=video_params)
                video_response.raise_for_status()
                video_items = video_response.json().get("items", [])
        except Exception:
            return self._empty_recent_signals()

        sponsor_tokens = {"sponsor", "sponsored", "affiliate", "ad", "promotion", "paid"}
        style_tokens = {
            "review": 0.92,
            "comparison": 0.88,
            "vs": 0.84,
            "demo": 0.84,
            "unboxing": 0.76,
            "guide": 0.82,
            "test": 0.78,
            "routine": 0.7,
        }
        unsafe_tokens = {"prank", "nsfw", "abuse", "fight", "clickbait", "18+", "hate"}
        relevant_videos = 0
        sponsored_videos = 0
        competitor_mentions = 0
        unsafe_mentions = 0
        views: list[float] = []
        engagement_ratios: list[float] = []
        comment_view_ratios: list[float] = []
        relevant_engagements: list[float] = []
        style_fits: list[float] = []
        aggregate_tags: set[str] = set()
        product_name_tokens = _tokenize(product_name)

        for item in video_items:
            snippet = item.get("snippet", {}) or {}
            statistics = item.get("statistics", {}) or {}
            title = str(snippet.get("title", ""))
            description = str(snippet.get("description", ""))
            text = f"{title} {description}"
            tokens = _tokenize(text)
            aggregate_tags.update(tokens)
            view_count = max(_safe_float(statistics.get("viewCount")), 1.0)
            like_count = _safe_float(statistics.get("likeCount"))
            comment_count = _safe_float(statistics.get("commentCount"))
            engagement = _clip((like_count * 1.0 + comment_count * 2.4) / view_count, 0.0, 0.22)
            comment_ratio = _clip(comment_count / view_count, 0.0, 0.06)
            views.append(view_count)
            engagement_ratios.append(engagement)
            comment_view_ratios.append(comment_ratio)

            overlap = len(product_tags.intersection(tokens)) + len(product_name_tokens.intersection(tokens))
            relevant = overlap > 0
            if relevant:
                relevant_videos += 1
                relevant_engagements.append(engagement)
            if sponsor_tokens.intersection(tokens):
                sponsored_videos += 1
            if {"vs", "comparison", "compare"} & tokens:
                competitor_mentions += 1
            if unsafe_tokens.intersection(tokens):
                unsafe_mentions += 1

            style_score = max((score for token, score in style_tokens.items() if token in tokens), default=0.56)
            if relevant:
                style_score += 0.08
            style_fits.append(_clip(style_score, 0.4, 0.95))

        avg_views = float(sum(views) / max(len(views), 1))
        avg_engagement = float(sum(engagement_ratios) / max(len(engagement_ratios), 1))
        avg_comment_ratio = float(sum(comment_view_ratios) / max(len(comment_view_ratios), 1))
        relevant_ratio = relevant_videos / max(len(video_items), 1)
        category_performance = _clip(
            (float(sum(relevant_engagements) / max(len(relevant_engagements), 1)) if relevant_engagements else avg_engagement) * 4.2
            + relevant_ratio * 0.42,
            0.2,
            0.94,
        )
        consistency = 0.52
        if len(views) > 1:
            mean_views = max(avg_views, 1.0)
            variance = float(sum((value - mean_views) ** 2 for value in views) / len(views))
            volatility = (variance**0.5) / mean_views
            consistency = _clip(1 - min(volatility, 1.0) * 0.75, 0.22, 0.94)

        authenticity = _clip(
            min(avg_engagement / 0.08, 1.0) * 0.34
            + min(avg_comment_ratio / 0.012, 1.0) * 0.22
            + consistency * 0.22
            + relevant_ratio * 0.22,
            0.18,
            0.94,
        )
        comment_quality = _clip(min(avg_comment_ratio / 0.01, 1.0) * 0.7 + min(avg_engagement / 0.06, 1.0) * 0.3, 0.16, 0.94)
        brand_safety = _clip(1 - (unsafe_mentions / max(len(video_items), 1)) * 0.75, 0.32, 0.96)
        cross_platform_score = 0.58 if {"instagram", "reels", "shorts", "facebook"} & aggregate_tags else 0.34
        sponsorship_saturation = _clip(sponsored_videos / max(len(video_items), 1), 0.0, 0.95)

        return {
            "avg_recent_views": avg_views,
            "engagement_rate": _clip(avg_engagement, 0.01, 0.16),
            "engagement_quality": _clip(min(avg_engagement / 0.07, 1.0) * 0.6 + consistency * 0.4, 0.18, 0.94),
            "comment_quality_score": comment_quality,
            "authenticity_score": authenticity,
            "consistency_score": consistency,
            "relevance_ratio": round(relevant_ratio, 4),
            "category_performance_score": category_performance,
            "brand_safety_score": brand_safety,
            "content_style_fit": _clip(float(sum(style_fits) / max(len(style_fits), 1)), 0.4, 0.95),
            "sponsorship_saturation": sponsorship_saturation,
            "competitor_mention_rate": _clip(competitor_mentions / max(len(video_items), 1), 0.0, 0.95),
            "cross_platform_score": cross_platform_score,
            "relevant_videos": relevant_videos,
            "aggregate_tags": aggregate_tags,
        }

    def _estimate_cost_per_post_inr(
        self,
        *,
        subscribers: int,
        avg_recent_views: float,
        engagement_rate: float,
        sponsorship_saturation: float,
    ) -> float:
        base = 2500 + subscribers * 0.28 + avg_recent_views * 0.045
        efficiency_multiplier = 1 + engagement_rate * 2.4
        saturation_discount = 1 - sponsorship_saturation * 0.12
        return _clip(base * efficiency_multiplier * saturation_discount, 3000.0, 850000.0)

    def _geography_alignment(self, geography: str) -> float:
        region = self.settings.influencer_region_code.upper()
        geo = geography.upper()
        if geo == region:
            return 0.94
        if not geo:
            return 0.62
        return 0.68 if geo in {"IN", "US", "GB", "CA", "AU"} else 0.54

    def _infer_language(self, *, text: str, recent_signals: dict[str, Any]) -> str:
        lowered = text.lower()
        if any(token in lowered for token in ("hindi", "namaste", "bharat", "kaise", "kya")):
            return "hi"
        if recent_signals.get("aggregate_tags") and any(token in recent_signals["aggregate_tags"] for token in {"hindi", "india"}):
            return "hi"
        return self.settings.influencer_language or "en"

    @staticmethod
    def _empty_recent_signals() -> dict[str, Any]:
        return {
            "avg_recent_views": 0.0,
            "engagement_rate": 0.018,
            "engagement_quality": 0.42,
            "comment_quality_score": 0.34,
            "authenticity_score": 0.4,
            "consistency_score": 0.4,
            "relevance_ratio": 0.0,
            "category_performance_score": 0.36,
            "brand_safety_score": 0.74,
            "content_style_fit": 0.56,
            "sponsorship_saturation": 0.12,
            "competitor_mention_rate": 0.08,
            "cross_platform_score": 0.34,
            "relevant_videos": 0,
            "aggregate_tags": set(),
        }

    def _infer_niche(
        self,
        tags: set[str],
        category: str,
        *,
        target_semantic_category: str,
        profile_semantic_category: str,
    ) -> str:
        semantic_key = (
            target_semantic_category
            if semantic_profile_overlap(tags, target_semantic_category) >= 0.22
            else profile_semantic_category
        )
        if semantic_key == "home_kitchen":
            return "Kitchen reviews and utility-led cooking creators"
        if semantic_key == "beauty_personal_care":
            return "Beauty, skincare, and personal-care reviews"
        if semantic_key.startswith("electronics"):
            return "Tech reviews and gadget explainers"
        if semantic_key in {"home_living", "home_bedding"}:
            return "Home improvement, family, and lifestyle commerce"
        if semantic_key == "sports_fitness":
            return "Wellness, fitness, and lifestyle utility creators"
        if semantic_key in {"fashion_clothing", "fashion_accessories"}:
            return "Fashion, style, and daily-use product reviews"
        if {"kitchen", "cooking", "recipe", "cookware", "cooker"} & tags:
            return "Kitchen reviews and utility-led cooking creators"
        if {"tech", "gadgets", "audio", "phone", "laptop", "macbook", "pc", "computer"} & tags:
            return "Tech reviews and gadget explainers"
        if {"beauty", "fashion", "style", "routine"} & tags:
            return "Beauty, style, and daily-use product reviews"
        if {"home", "decor", "family", "lifestyle", "bed", "bath"} & tags:
            return "Home improvement, family, and lifestyle commerce"
        if {"bottle", "hydration", "fitness", "wellness"} & tags:
            return "Wellness, hydration, and lifestyle utility creators"
        return f"{category.replace('_', ' ').title()} creator discovery"

    def _infer_audience_focus(self, tags: set[str], category: str, *, target_semantic_category: str) -> str:
        target_family = semantic_category_family(target_semantic_category)
        if target_family == "beauty":
            return "Beauty-led self-care shoppers"
        if target_family == "electronics":
            return "Tech-curious shoppers and upgrade planners"
        if target_semantic_category == "home_kitchen":
            return "Family cooks and utility-led homemakers"
        if target_family == "home":
            return "Family-led practical buyers"
        if target_family == "fashion":
            return "Style-driven shoppers and trend followers"
        if target_family == "fitness":
            return "Lifestyle and wellness-led buyers"
        if {"family", "home", "parenting"} & tags:
            return "Family-led practical buyers"
        if {"budget", "affordable", "under", "deal"} & tags:
            return "Budget-conscious shoppers"
        if {"luxury", "premium", "flagship"} & tags:
            return "Premium and aspiration-driven shoppers"
        if {"student", "college"} & tags:
            return "Students and younger first-job shoppers"
        if {"fitness", "wellness", "hydration"} & tags:
            return "Lifestyle and wellness-led buyers"
        return f"Shoppers discovering {category.replace('_', ' ')} content"

    def _infer_campaign_angle(
        self,
        product_name: str,
        category: str,
        tags: set[str],
        *,
        target_semantic_category: str,
    ) -> str:
        if target_semantic_category == "beauty_personal_care":
            return f"routine-led demos and honest before-after reviews for {product_name}"
        if target_semantic_category.startswith("electronics"):
            return f"review-led comparisons and upgrade guidance for {product_name}"
        if target_semantic_category == "home_kitchen":
            return f"in-use cooking demos that naturally feature {product_name}"
        if {"review", "comparison", "vs", "guide"} & tags:
            return f"review-led comparisons for {product_name}"
        if {"recipe", "cook", "meal"} & tags:
            return f"in-use cooking demos that naturally feature {product_name}"
        if {"routine", "daily", "lifestyle"} & tags:
            return f"daily routine placements that normalize {category.replace('_', ' ')} usage"
        if {"fitness", "hydration", "wellness"} & tags:
            return f"habit-led hydration and daily carry placements for {product_name}"
        return f"trust-building demos and buying-guide content for {product_name}"

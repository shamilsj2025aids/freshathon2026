from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from typing import Any

import numpy as np

from market_engine.customer_types import normalize_customer_family
from market_engine.influencer.instagram_data import InstagramCreatorDataClient
from market_engine.influencer.live_discovery import YouTubeInfluencerDiscoveryClient
from market_engine.influencer.memory import CampaignOutcomeMemoryStore
from market_engine.influencer.pricing import CreatorPricingSheetStore
from market_engine.recommendation.ontology import (
    expand_product_intent_tags,
    infer_semantic_category,
    semantic_category_label,
    semantic_profile_overlap,
)
from market_engine.simulation.schemas import DailyMetrics, SimulationConfig


def _clip(value: float, lower: float, upper: float) -> float:
    return float(min(max(value, lower), upper))


@dataclass(slots=True)
class InfluencerSuggestion:
    influencer_id: str
    name: str
    handle: str
    source: str
    primary_platform: str
    secondary_platform: str
    niche: str
    audience_focus: str
    campaign_angle: str
    fit_score: float
    engagement_rate: float
    estimated_reach_k: int
    expected_visibility_lift: float
    expected_conversion_lift: float
    trust_score: float
    audience_geography: str
    audience_language: str
    geography_alignment: float
    audience_quality_score: float
    authenticity_score: float
    category_performance_score: float
    historical_performance_score: float
    brand_safety_score: float
    content_style_fit: float
    sponsorship_saturation: float
    competitor_history_score: float
    cross_platform_score: float
    estimated_cost_per_post: float
    pricing_currency: str
    pricing_source: str
    pricing_confidence: float
    estimated_cac: float
    estimated_roas: float
    campaign_memory_score: float
    campaign_memory_confidence: float
    historical_campaign_count: int
    reason_summary: str
    rationale: list[str]
    subscriber_count: int | None = None
    channel_url: str | None = None
    thumbnail_url: str | None = None
    recent_relevant_videos: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


INFLUENCER_CATALOG: tuple[dict[str, Any], ...] = (
    {
        "influencer_id": "creator-home-01",
        "name": "Studio Niva Home",
        "handle": "@studionivahome",
        "primary_platform": "Instagram",
        "secondary_platform": "YouTube",
        "niche": "Home styling and comfort commerce",
        "audience_focus": "Family households and first-home buyers",
        "campaign_angle": "room refresh and lifestyle transformation reels",
        "tags": {"home", "decor", "family", "comfort", "bed", "bath", "lifestyle"},
        "budget_affinity": 0.52,
        "premium_affinity": 0.21,
        "impulsive_affinity": 0.27,
        "engagement_rate": 0.061,
        "estimated_reach_k": 920,
        "trust_score": 0.76,
        "social_strength": 0.88,
        "platform_alignment": {"Instagram": 0.92, "YouTube": 0.74},
        "price_band": "core",
    },
    {
        "influencer_id": "creator-kitchen-01",
        "name": "Kian Kitchen Lab",
        "handle": "@kiankitchenlab",
        "primary_platform": "YouTube",
        "secondary_platform": "Instagram",
        "niche": "Kitchen utility and cookware explainers",
        "audience_focus": "Family kitchens and value-conscious homemakers",
        "campaign_angle": "daily-use demos, recipe hooks, and performance comparisons",
        "tags": {"kitchen", "cooking", "family", "cooker", "utility", "home", "lunch"},
        "budget_affinity": 0.49,
        "premium_affinity": 0.18,
        "impulsive_affinity": 0.33,
        "engagement_rate": 0.058,
        "estimated_reach_k": 1080,
        "trust_score": 0.81,
        "social_strength": 0.72,
        "platform_alignment": {"Instagram": 0.68, "YouTube": 0.91},
        "price_band": "core",
    },
    {
        "influencer_id": "creator-budget-01",
        "name": "Budget Bliss Living",
        "handle": "@budgetblissliving",
        "primary_platform": "Instagram",
        "secondary_platform": "Moj",
        "niche": "Budget finds and high-conversion deal drops",
        "audience_focus": "Budget shoppers and impulse deal hunters",
        "campaign_angle": "price anchor, savings proof, and quick comparison stories",
        "tags": {"budget", "deal", "home", "kitchen", "utility", "lifestyle", "value"},
        "budget_affinity": 0.67,
        "premium_affinity": 0.08,
        "impulsive_affinity": 0.25,
        "engagement_rate": 0.074,
        "estimated_reach_k": 760,
        "trust_score": 0.66,
        "social_strength": 0.94,
        "platform_alignment": {"Instagram": 0.94, "Moj": 0.9, "YouTube": 0.52},
        "price_band": "value",
    },
    {
        "influencer_id": "creator-wellness-01",
        "name": "Wellness Loop by Tara",
        "handle": "@wellnessloopbytara",
        "primary_platform": "Instagram",
        "secondary_platform": "YouTube",
        "niche": "Wellness gear, hydration, and active routines",
        "audience_focus": "Fitness-minded lifestyle buyers",
        "campaign_angle": "habit stacking, challenge formats, and daily routine placements",
        "tags": {"wellness", "fitness", "bottle", "hydration", "lifestyle", "health"},
        "budget_affinity": 0.3,
        "premium_affinity": 0.24,
        "impulsive_affinity": 0.46,
        "engagement_rate": 0.067,
        "estimated_reach_k": 840,
        "trust_score": 0.71,
        "social_strength": 0.89,
        "platform_alignment": {"Instagram": 0.9, "YouTube": 0.7},
        "price_band": "core",
    },
    {
        "influencer_id": "creator-tech-01",
        "name": "Arin Tech Frame",
        "handle": "@arintechframe",
        "primary_platform": "YouTube",
        "secondary_platform": "Instagram",
        "niche": "Consumer tech and gadget review content",
        "audience_focus": "Premium tech-curious shoppers",
        "campaign_angle": "feature-led reviews and category comparison breakdowns",
        "tags": {"tech", "gadgets", "creator", "audio", "phone", "productivity"},
        "budget_affinity": 0.14,
        "premium_affinity": 0.6,
        "impulsive_affinity": 0.26,
        "engagement_rate": 0.054,
        "estimated_reach_k": 1240,
        "trust_score": 0.84,
        "social_strength": 0.66,
        "platform_alignment": {"YouTube": 0.94, "Instagram": 0.62},
        "price_band": "premium",
    },
    {
        "influencer_id": "creator-family-01",
        "name": "Everyday Family Grid",
        "handle": "@everydayfamilygrid",
        "primary_platform": "Instagram",
        "secondary_platform": "YouTube",
        "niche": "Family shopping, parenting, and home routines",
        "audience_focus": "Family-led practical buying decisions",
        "campaign_angle": "trust-led routines, family use cases, and utility-first storytelling",
        "tags": {"family", "home", "kitchen", "parenting", "student", "lifestyle", "comfort"},
        "budget_affinity": 0.45,
        "premium_affinity": 0.16,
        "impulsive_affinity": 0.39,
        "engagement_rate": 0.063,
        "estimated_reach_k": 980,
        "trust_score": 0.79,
        "social_strength": 0.86,
        "platform_alignment": {"Instagram": 0.88, "YouTube": 0.72},
        "price_band": "core",
    },
    {
        "influencer_id": "creator-premium-01",
        "name": "Luxe Habit Studio",
        "handle": "@luxehabitstudio",
        "primary_platform": "Instagram",
        "secondary_platform": "YouTube",
        "niche": "Premium lifestyle and aspirational buying",
        "audience_focus": "Affluent shoppers with premium taste",
        "campaign_angle": "design-led premium positioning and taste signaling",
        "tags": {"premium", "lifestyle", "decor", "beauty", "style", "home"},
        "budget_affinity": 0.08,
        "premium_affinity": 0.74,
        "impulsive_affinity": 0.18,
        "engagement_rate": 0.049,
        "estimated_reach_k": 690,
        "trust_score": 0.82,
        "social_strength": 0.81,
        "platform_alignment": {"Instagram": 0.9, "YouTube": 0.68},
        "price_band": "premium",
    },
    {
        "influencer_id": "creator-beauty-01",
        "name": "Mira Beauty Circuit",
        "handle": "@mirabeautycircuit",
        "primary_platform": "Instagram",
        "secondary_platform": "YouTube",
        "niche": "Beauty launches and personal-care discovery",
        "audience_focus": "Impulse-friendly beauty and lifestyle shoppers",
        "campaign_angle": "before-after content and review-led trust building",
        "tags": {"beauty", "fashion", "lifestyle", "style", "comfort"},
        "budget_affinity": 0.2,
        "premium_affinity": 0.33,
        "impulsive_affinity": 0.47,
        "engagement_rate": 0.079,
        "estimated_reach_k": 880,
        "trust_score": 0.74,
        "social_strength": 0.93,
        "platform_alignment": {"Instagram": 0.95, "YouTube": 0.66},
        "price_band": "core",
    },
    {
        "influencer_id": "creator-student-01",
        "name": "Campus Utility Club",
        "handle": "@campusutilityclub",
        "primary_platform": "YouTube",
        "secondary_platform": "Instagram",
        "niche": "Student utility and everyday carry products",
        "audience_focus": "Younger deal-seeking students and first-job shoppers",
        "campaign_angle": "practical checklist videos and value-for-money explainers",
        "tags": {"student", "utility", "bottle", "lunch", "tech", "budget", "deal"},
        "budget_affinity": 0.58,
        "premium_affinity": 0.08,
        "impulsive_affinity": 0.34,
        "engagement_rate": 0.071,
        "estimated_reach_k": 630,
        "trust_score": 0.68,
        "social_strength": 0.77,
        "platform_alignment": {"YouTube": 0.82, "Instagram": 0.72},
        "price_band": "value",
    },
    {
        "influencer_id": "creator-food-01",
        "name": "Chef Siya Fast Table",
        "handle": "@chefsiyafasttable",
        "primary_platform": "Instagram",
        "secondary_platform": "YouTube",
        "niche": "Food demos and quick kitchen conversions",
        "audience_focus": "Recipe-led discovery and kitchen impulse buyers",
        "campaign_angle": "meal-led hooks and direct product-in-use moments",
        "tags": {"kitchen", "cooker", "cooking", "family", "lunch", "home"},
        "budget_affinity": 0.36,
        "premium_affinity": 0.18,
        "impulsive_affinity": 0.46,
        "engagement_rate": 0.082,
        "estimated_reach_k": 1110,
        "trust_score": 0.72,
        "social_strength": 0.95,
        "platform_alignment": {"Instagram": 0.93, "YouTube": 0.7},
        "price_band": "core",
    },
)


class InfluencerRecommendationEngine:
    def __init__(self) -> None:
        self.enabled = True
        self.live_client = YouTubeInfluencerDiscoveryClient()
        self.instagram_client = InstagramCreatorDataClient()
        self.pricing_store = CreatorPricingSheetStore()
        self.memory_store = CampaignOutcomeMemoryStore()

    def suggest(
        self,
        *,
        config: SimulationConfig,
        agents: list[Any],
        daily_metrics: list[DailyMetrics],
        target_product: dict[str, Any],
        channel_performance: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        if not agents:
            return {
                "influencer_engine_enabled": True,
                "top_influencers": [],
                "social_channel_share": 0.0,
                "dominant_creator_audience": "balanced",
                "instagram_influencer_count": 0,
                "pricing_sheet_active": False,
                "pricing_entries_loaded": 0,
                "campaign_memory_enabled": self.memory_store.enabled,
                "campaign_memory_entries": self.memory_store.entry_count(),
            }

        buyers = [agent for agent in agents if getattr(agent, "purchase_count", 0) > 0] or agents
        buyer_count = max(len(buyers), 1)
        buyer_mix = {
            customer_type: sum(
                1
                for agent in buyers
                if normalize_customer_family(getattr(agent, "customer_type", "")) == customer_type
            )
            / buyer_count
            for customer_type in ("budget", "premium", "impulsive")
        }
        dominant_audience = max(buyer_mix, key=buyer_mix.get)

        social_channel_share = round(
            float(
                np.mean(
                    [
                        float(metric.channel_mix.get("social", 0.0))
                        for metric in daily_metrics
                        if metric.channel_mix
                    ]
                )
            )
            if any(metric.channel_mix for metric in daily_metrics)
            else 0.0,
            4,
        )
        recommendation_share = round(
            float(
                np.mean(
                    [
                        float(metric.channel_mix.get("recommendation", 0.0))
                        for metric in daily_metrics
                        if metric.channel_mix
                    ]
                )
            )
            if any(metric.channel_mix for metric in daily_metrics)
            else 0.0,
            4,
        )

        raw_target_category = str(
            target_product.get("raw_category")
            or target_product.get("category")
            or "general"
        )
        target_semantic_category = str(
            target_product.get("semantic_category")
            or infer_semantic_category(product_name=config.product_name, raw_category=raw_target_category)
        )
        target_category = semantic_category_label(target_semantic_category)
        target_brand = str(target_product.get("brand_name", ""))
        target_quality = float(target_product.get("quality_score", 0.58))
        effective_price = float(config.price) * (1 - float(config.discount) / 100)
        price_band = (
            "value"
            if effective_price <= 80
            else "premium"
            if effective_price >= 200
            else str(target_product.get("variant_tier", "core"))
        )
        product_tags = expand_product_intent_tags(
            product_name=config.product_name,
            raw_category=raw_target_category,
            semantic_category=target_semantic_category,
        )

        source_labels = {"curated_catalog"}
        candidate_profiles = list(INFLUENCER_CATALOG)
        live_profiles = self.live_client.discover(
            product_name=config.product_name,
            category=target_category,
            product_tags=product_tags,
            price_band=price_band,
            limit=10,
        )
        if live_profiles:
            candidate_profiles.extend(live_profiles)
            source_labels.add("youtube_live")
        instagram_profiles = self.instagram_client.discover(
            product_name=config.product_name,
            category=target_category,
            product_tags=product_tags,
            price_band=price_band,
            limit=10,
        )
        if instagram_profiles:
            candidate_profiles.extend(instagram_profiles)
            source_labels.add("instagram_import")
        pricing_entries_loaded = self.pricing_store.count()
        if pricing_entries_loaded:
            source_labels.add("pricing_sheet")
        memory_entries = self.memory_store.entry_count()
        if memory_entries:
            source_labels.add("campaign_memory")

        ranked: list[InfluencerSuggestion] = []
        for profile in candidate_profiles:
            tag_overlap = len(product_tags.intersection(set(profile["tags"])))
            semantic_fit = semantic_profile_overlap(profile["tags"], target_semantic_category)
            category_alignment = max(semantic_fit, min(tag_overlap / 3.0, 1.0))
            niche_match = _clip(
                (tag_overlap / max(len(set(profile["tags"])) * 0.55, 1.0)) * 0.72 + semantic_fit * 0.28,
                0.0,
                1.0,
            )
            memory_signal = self.memory_store.get_signal(
                profile=profile,
                product_category=target_semantic_category,
                price_band=price_band,
            )
            memory_fit = _clip(memory_signal.success_score, 0.0, 1.0)
            memory_confidence = _clip(memory_signal.confidence, 0.0, 1.0)
            audience_fit = (
                buyer_mix["budget"] * float(profile["budget_affinity"])
                + buyer_mix["premium"] * float(profile["premium_affinity"])
                + buyer_mix["impulsive"] * float(profile["impulsive_affinity"])
            )
            price_fit = (
                0.96
                if profile["price_band"] == price_band
                else 0.78
                if {profile["price_band"], price_band} <= {"core", "premium"}
                or {profile["price_band"], price_band} <= {"core", "value"}
                else 0.58
            )
            social_fit = _clip(
                social_channel_share * float(profile["social_strength"])
                + recommendation_share * 0.24
                + float(profile["platform_alignment"].get("Instagram", 0.0)) * 0.08,
                0.0,
                1.0,
            )
            trust_fit = _clip((target_quality * 0.55) + (float(profile["trust_score"]) * 0.45), 0.0, 1.0)
            engagement_fit = _clip(float(profile["engagement_rate"]) / 0.09, 0.0, 1.0)
            geography_alignment = float(profile.get("geography_alignment", 0.72))
            audience_quality = float(profile.get("audience_quality_score", _clip(engagement_fit * 0.62 + trust_fit * 0.38, 0.32, 0.9)))
            authenticity = float(profile.get("authenticity_score", _clip(trust_fit * 0.7 + engagement_fit * 0.3, 0.32, 0.9)))
            category_performance = _clip(
                float(profile.get("category_performance_score", niche_match)) * (1 - 0.24 * memory_confidence)
                + ((memory_fit * 0.6) + _clip(memory_signal.conversion_lift / 0.11, 0.0, 1.0) * 0.4)
                * (0.24 * memory_confidence),
                0.05,
                0.98,
            )
            category_performance = _clip(
                category_performance * (0.42 + category_alignment * 0.58),
                0.05,
                0.98,
            )
            historical_performance = _clip(
                float(profile.get("historical_performance_score", category_performance)) * (1 - 0.38 * memory_confidence)
                + memory_fit * (0.38 * memory_confidence),
                0.05,
                0.98,
            )
            brand_safety = float(profile.get("brand_safety_score", 0.78))
            style_fit = float(profile.get("content_style_fit", _clip(niche_match * 0.6 + trust_fit * 0.4, 0.38, 0.92)))
            sponsorship_saturation = float(profile.get("sponsorship_saturation", 0.12))
            competitor_history = float(profile.get("competitor_history_score", 0.08))
            cross_platform = float(profile.get("cross_platform_score", 0.42))
            pricing_override = self.pricing_store.lookup(profile)
            cost_per_post = float(profile.get("estimated_cost_per_post", max(profile["estimated_reach_k"] * 8.5, 6500)))
            pricing_currency = str(profile.get("pricing_currency", "INR"))
            pricing_source = "modeled_estimate"
            pricing_confidence = 0.42
            if pricing_override:
                cost_per_post = pricing_override.cost_per_post
                pricing_currency = pricing_override.currency
                pricing_source = pricing_override.source
                pricing_confidence = pricing_override.confidence
            estimated_visibility_lift = _clip(
                0.035
                + niche_match * 0.045
                + audience_fit * 0.028
                + audience_quality * 0.022
                + cross_platform * 0.018
                + style_fit * 0.014,
                0.05,
                0.28,
            )
            estimated_visibility_lift = _clip(
                estimated_visibility_lift
                + _clip(memory_signal.visibility_lift / 0.28, 0.0, 1.0) * 0.018 * memory_confidence,
                0.05,
                0.28,
            )
            estimated_conversion_lift = _clip(
                0.008
                + category_performance * 0.025
                + authenticity * 0.016
                + trust_fit * 0.014
                + geography_alignment * 0.008
                - sponsorship_saturation * 0.006,
                0.01,
                0.11,
            )
            estimated_conversion_lift = _clip(
                estimated_conversion_lift
                + _clip(memory_signal.conversion_lift / 0.11, 0.0, 1.0) * 0.014 * memory_confidence,
                0.01,
                0.11,
            )
            estimated_reach = max(int(profile["estimated_reach_k"]) * 1000, 1)
            estimated_converting_visits = max(
                estimated_reach
                * float(profile["engagement_rate"])
                * 0.12
                * (0.46 + category_performance * 0.28 + audience_quality * 0.12),
                1.0,
            )
            estimated_customers = max(estimated_converting_visits * max(estimated_conversion_lift, 0.01), 1.0)
            estimated_cac = cost_per_post / estimated_customers
            effective_price = float(config.price) * (1 - float(config.discount) / 100)
            estimated_roas = (estimated_customers * effective_price) / max(cost_per_post, 1.0)
            if memory_confidence > 0:
                estimated_roas = estimated_roas * (
                    1.0 + (min(memory_signal.roas / max(estimated_roas, 0.01), 1.35) - 1.0) * 0.16 * memory_confidence
                )

            fit_score = _clip(
                niche_match * 0.16
                + semantic_fit * 0.08
                + audience_fit * 0.16
                + price_fit * 0.06
                + social_fit * 0.08
                + trust_fit * 0.06
                + engagement_fit * 0.05
                + geography_alignment * 0.06
                + audience_quality * 0.11
                + authenticity * 0.09
                + category_performance * 0.07
                + historical_performance * 0.04
                + brand_safety * 0.04
                + style_fit * 0.04
                + cross_platform * 0.03
                - sponsorship_saturation * 0.03
                - min(estimated_cac / max(effective_price, 1.0), 1.0) * 0.04
                + min(estimated_roas / 4.0, 1.0) * 0.05
                + memory_fit * 0.07 * memory_confidence,
                0.05,
                0.98,
            )
            fit_score = _clip(
                fit_score * (0.24 + category_alignment * 0.76),
                0.05,
                0.98,
            )
            if category_alignment < 0.18 and tag_overlap <= 1:
                fit_score = min(fit_score, 0.28)

            strongest_driver = max(
                (
                    ("product fit", niche_match),
                    ("audience fit", audience_fit),
                    ("audience quality", audience_quality),
                    ("authenticity", authenticity),
                    ("category performance", category_performance),
                    ("campaign memory", memory_fit * memory_confidence),
                ),
                key=lambda item: item[1],
            )[0]
            rationale = [
                f"Strong {strongest_driver} for {config.product_name}.",
                f"Audience skew matches {dominant_audience} buyers generated by the simulation.",
                f"{profile['primary_platform']} is well aligned with the product's social-discovery profile.",
            ]
            rationale.append(
                f"Estimated {pricing_currency} {round(cost_per_post):,} per post with modeled ROAS {estimated_roas:.2f}."
            )
            if pricing_override:
                rationale.append(
                    f"Imported pricing sheet overrides the creator rate with {pricing_currency} {round(cost_per_post):,} at {round(pricing_confidence * 100)}% confidence."
                )
            if memory_signal.campaign_count > 0:
                rationale.append(
                    f"Campaign memory found {memory_signal.campaign_count} similar launches with {round(memory_fit * 100)}% historical success."
                )
            if sponsorship_saturation > 0.35:
                rationale.append("Creator has a sponsorship-heavy recent history, so commercial fatigue risk is higher.")
            if competitor_history > 0.2:
                rationale.append("Recent comparison content suggests stronger competitor-context familiarity.")
            if target_brand:
                rationale.append(f"The product's current positioning can be framed credibly through {profile['campaign_angle']}.")

            ranked.append(
                InfluencerSuggestion(
                    influencer_id=str(profile["influencer_id"]),
                    name=str(profile["name"]),
                    handle=str(profile["handle"]),
                    source=str(profile.get("source", "curated_catalog")),
                    primary_platform=str(profile["primary_platform"]),
                    secondary_platform=str(profile["secondary_platform"]),
                    niche=str(profile["niche"]),
                    audience_focus=str(profile["audience_focus"]),
                    campaign_angle=str(profile["campaign_angle"]),
                    fit_score=round(fit_score, 4),
                    engagement_rate=round(float(profile["engagement_rate"]), 4),
                    estimated_reach_k=int(profile["estimated_reach_k"]),
                    expected_visibility_lift=round(estimated_visibility_lift, 4),
                    expected_conversion_lift=round(estimated_conversion_lift, 4),
                    trust_score=round(float(profile["trust_score"]), 4),
                    audience_geography=str(profile.get("audience_geography", self.live_client.settings.influencer_region_code)),
                    audience_language=str(profile.get("audience_language", self.live_client.settings.influencer_language)),
                    geography_alignment=round(geography_alignment, 4),
                    audience_quality_score=round(audience_quality, 4),
                    authenticity_score=round(authenticity, 4),
                    category_performance_score=round(category_performance, 4),
                    historical_performance_score=round(historical_performance, 4),
                    brand_safety_score=round(brand_safety, 4),
                    content_style_fit=round(style_fit, 4),
                    sponsorship_saturation=round(sponsorship_saturation, 4),
                    competitor_history_score=round(competitor_history, 4),
                    cross_platform_score=round(cross_platform, 4),
                    estimated_cost_per_post=round(cost_per_post, 2),
                    pricing_currency=pricing_currency,
                    pricing_source=pricing_source,
                    pricing_confidence=round(pricing_confidence, 4),
                    estimated_cac=round(estimated_cac, 2),
                    estimated_roas=round(estimated_roas, 2),
                    campaign_memory_score=round(memory_fit, 4),
                    campaign_memory_confidence=round(memory_confidence, 4),
                    historical_campaign_count=int(memory_signal.campaign_count),
                    subscriber_count=int(profile["subscriber_count"]) if profile.get("subscriber_count") is not None else None,
                    channel_url=str(profile["channel_url"]) if profile.get("channel_url") else None,
                    thumbnail_url=str(profile["thumbnail_url"]) if profile.get("thumbnail_url") else None,
                    recent_relevant_videos=int(profile.get("recent_relevant_videos", 0)),
                    reason_summary=(
                        f"{profile['name']} fits the {target_category} audience well, "
                        f"especially for {dominant_audience} buyers on {profile['primary_platform']}, with "
                        f"{round(audience_quality * 100)}% audience quality, ROAS {estimated_roas:.2f}, "
                        f"and historical memory confidence {round(memory_confidence * 100)}%."
                    ),
                    rationale=rationale,
                )
            )

        ranked_sorted = sorted(
            ranked,
            key=lambda suggestion: (
                suggestion.fit_score,
                suggestion.estimated_roas,
                suggestion.expected_conversion_lift,
                suggestion.authenticity_score,
                suggestion.engagement_rate,
            ),
            reverse=True,
        )
        top_five = ranked_sorted[:5]
        if live_profiles and not any(suggestion.source == "youtube_live" for suggestion in top_five):
            best_live = next(
                (suggestion for suggestion in ranked_sorted if suggestion.source == "youtube_live" and suggestion.fit_score >= 0.38),
                None,
            )
            if best_live:
                top_five = sorted(
                    [*top_five[:-1], best_live],
                    key=lambda suggestion: (
                        suggestion.fit_score,
                        suggestion.estimated_roas,
                        suggestion.expected_conversion_lift,
                        suggestion.authenticity_score,
                        suggestion.engagement_rate,
                    ),
                    reverse=True,
                )

        social_channel_row = next(
            (row for row in (channel_performance or []) if str(row.get("channel")) == "social"),
            None,
        )
        social_channel_conversion = round(float(social_channel_row.get("conversion", 0.0)), 4) if social_channel_row else 0.0
        recommendation_lift = round(
            float(np.mean([float(metric.recommendation_lift) for metric in daily_metrics])) if daily_metrics else 0.0,
            4,
        )
        self.memory_store.record_campaign_batch(
            config=config,
            product_category=target_semantic_category,
            price_band=price_band,
            top_influencers=[suggestion.to_dict() for suggestion in top_five],
            daily_metrics=daily_metrics,
            social_channel_share=social_channel_share,
            social_channel_conversion=social_channel_conversion,
            recommendation_lift=recommendation_lift,
        )
        campaign_memory_entries = self.memory_store.entry_count()
        if campaign_memory_entries:
            source_labels.add("campaign_memory")
        return {
            "influencer_engine_enabled": True,
            "live_influencer_discovery_enabled": bool(live_profiles),
            "influencer_data_sources": sorted(source_labels),
            "live_influencer_count": len(live_profiles),
            "instagram_influencer_count": len(instagram_profiles),
            "pricing_sheet_active": bool(pricing_entries_loaded),
            "pricing_entries_loaded": pricing_entries_loaded,
            "campaign_memory_enabled": self.memory_store.enabled,
            "campaign_memory_entries": campaign_memory_entries,
            "top_influencers": [suggestion.to_dict() for suggestion in top_five],
            "social_channel_share": social_channel_share,
            "dominant_creator_audience": dominant_audience,
            "social_channel_conversion": social_channel_conversion,
            "projected_creator_visibility_lift": round(
                float(np.mean([suggestion.expected_visibility_lift for suggestion in top_five])) if top_five else 0.0,
                4,
            ),
            "projected_creator_conversion_lift": round(
                float(np.mean([suggestion.expected_conversion_lift for suggestion in top_five])) if top_five else 0.0,
                4,
            ),
        }

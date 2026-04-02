from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


def _split_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(slots=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "Agentic Market Simulation Engine")
    environment: str = os.getenv("ENVIRONMENT", "development")
    api_prefix: str = os.getenv("API_PREFIX", "/api/v1")
    backend_host: str = os.getenv("BACKEND_HOST", "0.0.0.0")
    backend_port: int = int(os.getenv("BACKEND_PORT", "8000"))
    frontend_url: str = os.getenv("FRONTEND_URL", "http://localhost:3000")
    allowed_origins: list[str] = field(
        default_factory=lambda: _split_csv(
            os.getenv(
                "ALLOWED_ORIGINS",
                "http://localhost:3000,http://127.0.0.1:3000",
            )
        )
    )
    supabase_url: str = os.getenv("SUPABASE_URL", "").strip()
    supabase_anon_key: str = os.getenv("SUPABASE_ANON_KEY", "").strip()
    supabase_service_role_key: str = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
    supabase_jwt_secret: str = os.getenv("SUPABASE_JWT_SECRET", "").strip()
    stripe_secret_key: str = os.getenv("STRIPE_SECRET_KEY", "").strip()
    stripe_webhook_secret: str = os.getenv("STRIPE_WEBHOOK_SECRET", "").strip()
    stripe_price_pro: str = os.getenv("STRIPE_PRICE_PRO", "").strip()
    stripe_price_enterprise: str = os.getenv("STRIPE_PRICE_ENTERPRISE", "").strip()
    youtube_data_api_key: str = os.getenv("YOUTUBE_DATA_API_KEY", "").strip()
    live_influencer_discovery_enabled: bool = os.getenv("LIVE_INFLUENCER_DISCOVERY_ENABLED", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    instagram_creator_import_enabled: bool = os.getenv("INSTAGRAM_CREATOR_IMPORT_ENABLED", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    influencer_pricing_import_enabled: bool = os.getenv("INFLUENCER_PRICING_IMPORT_ENABLED", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    campaign_outcome_memory_enabled: bool = os.getenv("CAMPAIGN_OUTCOME_MEMORY_ENABLED", "true").strip().lower() in {
        "1",
        "true",
        "yes",
        "on",
    }
    influencer_region_code: str = os.getenv("INFLUENCER_REGION_CODE", "IN").strip() or "IN"
    influencer_language: str = os.getenv("INFLUENCER_LANGUAGE", "en").strip() or "en"
    influencer_cache_ttl_hours: int = int(os.getenv("INFLUENCER_CACHE_TTL_HOURS", "24"))
    model_random_seed: int = int(os.getenv("MODEL_RANDOM_SEED", "42"))
    simulation_random_seed: int = int(os.getenv("SIMULATION_RANDOM_SEED", "173"))
    data_dir: Path = Path(
        os.getenv(
            "DATA_DIR",
            str(Path(__file__).resolve().parents[2] / "data"),
        )
    )
    model_dir: Path = Path(
        os.getenv(
            "MODEL_DIR",
            str(Path(__file__).resolve().parents[2] / "model_artifacts"),
        )
    )

    @property
    def debug(self) -> bool:
        return self.environment.lower() != "production"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.model_dir.mkdir(parents=True, exist_ok=True)
    return settings

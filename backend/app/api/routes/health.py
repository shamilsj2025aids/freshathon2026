from __future__ import annotations

from fastapi import APIRouter

from app.core.config import get_settings
from app.core.persistence import SupabasePersistence

router = APIRouter(tags=["health"])
store = SupabasePersistence()


@router.get("/health")
def healthcheck() -> dict[str, object]:
    settings = get_settings()
    return {
        "success": True,
        "data": {
            "service": settings.app_name,
            "environment": settings.environment,
            "supabase_enabled": store.enabled,
        },
    }

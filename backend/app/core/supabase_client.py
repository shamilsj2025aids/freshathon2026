from __future__ import annotations

from functools import lru_cache
from typing import Any, Optional

from app.core.config import get_settings

try:
    from supabase import Client, create_client
except Exception:  # pragma: no cover - optional runtime dependency
    Client = Any  # type: ignore[assignment]
    create_client = None  # type: ignore[assignment]


@lru_cache(maxsize=1)
def get_supabase_admin() -> Optional[Client]:
    settings = get_settings()
    if not settings.supabase_url or not settings.supabase_service_role_key or create_client is None:
        return None
    return create_client(settings.supabase_url, settings.supabase_service_role_key)

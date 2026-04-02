from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.auth import AuthenticatedUser, get_current_user
from app.core.persistence import SupabasePersistence

router = APIRouter(prefix="/auth", tags=["auth"])
store = SupabasePersistence()


@router.get("/me")
def get_me(current_user: AuthenticatedUser = Depends(get_current_user)) -> dict[str, object]:
    profile = store.ensure_profile(current_user)
    return {"success": True, "data": profile}

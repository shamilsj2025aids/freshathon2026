from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.billing import router as billing_router
from app.api.routes.health import router as health_router
from app.api.routes.simulation import router as simulation_router
from app.core.config import get_settings
from market_engine.models.model_store import ensure_model_artifacts

settings = get_settings()
local_origin_regex = r"https?://(localhost|127\.0\.0\.1)(:\d+)?$"
allowed_origins = settings.allowed_origins or [
    settings.frontend_url,
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="ML-driven agent-based market simulator with Supabase persistence and Stripe billing hooks.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_origin_regex=local_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event() -> None:
    ensure_model_artifacts()


@app.get("/")
def root() -> dict[str, object]:
    return {
        "success": True,
        "data": {
            "service": settings.app_name,
            "api_prefix": settings.api_prefix,
        },
    }


app.include_router(health_router, prefix=settings.api_prefix)
app.include_router(auth_router, prefix=settings.api_prefix)
app.include_router(simulation_router, prefix=settings.api_prefix)
app.include_router(billing_router, prefix=settings.api_prefix)

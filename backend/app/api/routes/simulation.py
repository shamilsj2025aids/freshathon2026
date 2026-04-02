from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from typing import Literal

from app.core.auth import AuthenticatedUser, get_current_user, get_optional_user
from app.core.persistence import SupabasePersistence
from market_engine.competitor_intelligence import CompetitorAIAdvisor
from market_engine.learning.feedback import load_learning_state, load_memory_bank
from market_engine.models.model_store import get_model_metrics, retrain_model
from market_engine.simulation.engine import AgenticMarketSimulationEngine
from market_engine.simulation.schemas import SimulationConfig

router = APIRouter(prefix="/simulation", tags=["simulation"])
engine = AgenticMarketSimulationEngine()
store = SupabasePersistence()
competitor_ai = CompetitorAIAdvisor()


class SimulationRequest(BaseModel):
    price: float = Field(..., gt=1)
    discount: float = Field(default=10, ge=0, le=80)
    days: int = Field(default=14, ge=2, le=45)
    agent_count: int = Field(default=180, ge=100, le=300)
    market_temperature: float = Field(default=0.62, ge=0.05, le=1.0)
    volatility: float = Field(default=0.08, ge=0.01, le=0.3)
    product_name: str = Field(default="Nebula Core")
    start_month: int = Field(default=3, ge=1, le=12)
    mode: Literal["skill_matched", "brutal"] = Field(default="brutal")
    project_description: str | None = None
    project_budget: float | str | None = None
    competition_intensity: float = Field(default=0.5, ge=0.0, le=1.0)
    price_elasticity_preset: Literal["low", "calibrated", "high"] = Field(default="calibrated")
    budget_constraint_enabled: bool = Field(default=True)
    traffic_channel_mix: float = Field(default=0.5, ge=0.0, le=1.0)


class AIRoomSessionRequest(BaseModel):
    run_id: str = Field(..., min_length=1)
    guest_id: str | None = Field(default=None, max_length=120)
    run_payload: dict[str, Any] | None = None


class AIRoomMessageRequest(AIRoomSessionRequest):
    question: str = Field(..., min_length=1, max_length=4000)


def _build_ai_room_response(
    *,
    run_id: str,
    run_context: dict[str, Any],
    session: dict[str, Any],
    memory: dict[str, Any],
) -> dict[str, Any]:
    return {
        "run_id": run_id,
        "product_name": ((run_context.get("config") or {}).get("product_name") if isinstance(run_context.get("config"), dict) else None),
        "messages": session.get("messages", []),
        "updated_at": session.get("updated_at"),
        "memory_summary": competitor_ai.summarize_memory(memory),
    }


@router.get("/model")
def read_model_info() -> dict[str, object]:
    return {"success": True, "data": get_model_metrics()}


@router.get("/learning")
def read_learning_info() -> dict[str, object]:
    memory_bank = load_memory_bank()
    return {
        "success": True,
        "data": {
            "learning_state": load_learning_state(),
            "memory_bank_sizes": {key: len(value) for key, value in memory_bank.items()},
        },
    }


@router.get("/history-status")
def read_history_status(
    current_user: AuthenticatedUser | None = Depends(get_optional_user),
) -> dict[str, object]:
    status = store.cloud_history_status(force_refresh=True)
    if not current_user:
        return {"success": True, "data": status}

    sync_result = store.sync_local_history(current_user.id, force_refresh=True)
    return {
        "success": True,
        "data": {
            **status,
            "local_run_count": sync_result["local_run_count"],
            "synced_runs": sync_result["synced_runs"],
        },
    }


@router.post("/retrain")
def trigger_retrain(
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, object]:
    _ = current_user
    artifact = retrain_model()
    return {"success": True, "data": artifact["metrics"]}


@router.get("/runs")
def list_simulation_runs(
    current_user: AuthenticatedUser | None = Depends(get_optional_user),
) -> dict[str, object]:
    if not current_user:
        return {"success": True, "data": []}
    return {"success": True, "data": store.list_runs(current_user.id)}


@router.get("/runs/{run_id}")
def get_simulation_run(
    run_id: str,
    current_user: AuthenticatedUser = Depends(get_current_user),
) -> dict[str, object]:
    record = store.get_run(current_user.id, run_id)
    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run not found.")
    return {"success": True, "data": record}


@router.post("/run")
def run_simulation(
    payload: SimulationRequest,
    current_user: AuthenticatedUser | None = Depends(get_optional_user),
) -> dict[str, object]:
    result = engine.run_simulation(
        SimulationConfig(
            price=payload.price,
            discount=payload.discount,
            days=payload.days,
            agent_count=payload.agent_count,
            market_temperature=payload.market_temperature,
            volatility=payload.volatility,
            product_name=payload.product_name,
            start_month=payload.start_month,
            mode=payload.mode,
            project_description=payload.project_description,
            project_budget=payload.project_budget,
            competition_intensity=payload.competition_intensity,
            price_elasticity_preset=payload.price_elasticity_preset,
            budget_constraint_enabled=payload.budget_constraint_enabled,
            traffic_channel_mix=payload.traffic_channel_mix,
        )
    )
    serialized = result.to_dict()
    if current_user:
        store.ensure_profile(current_user)
        persisted_run_id = store.store_run(current_user.id, serialized)
        if persisted_run_id:
            serialized["run_id"] = persisted_run_id
    return {"success": True, "data": serialized}


@router.post("/ai-room/session")
def load_ai_room_session(
    payload: AIRoomSessionRequest,
    current_user: AuthenticatedUser | None = Depends(get_optional_user),
) -> dict[str, object]:
    user_id = current_user.id if current_user else None
    if current_user:
        store.ensure_profile(current_user)

    run_context = store.load_ai_run_context(
        user_id=user_id,
        run_id=payload.run_id,
        guest_id=payload.guest_id,
        run_payload=payload.run_payload,
    )
    if not run_context:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run context not found.")

    session = store.get_ai_room_session(
        user_id=user_id,
        run_id=payload.run_id,
        guest_id=payload.guest_id,
    )
    memory = store.get_ai_memory(user_id=user_id, guest_id=payload.guest_id)
    session, memory = competitor_ai.ensure_session(
        run_context=run_context,
        memory=memory,
        session=session,
    )
    store.save_ai_room_session(
        user_id=user_id,
        run_id=payload.run_id,
        guest_id=payload.guest_id,
        ai_room_state=session,
        run_context=run_context,
    )
    store.save_ai_memory(
        user_id=user_id,
        guest_id=payload.guest_id,
        memory=memory,
    )
    return {
        "success": True,
        "data": _build_ai_room_response(
            run_id=payload.run_id,
            run_context=run_context,
            session=session,
            memory=memory,
        ),
    }


@router.post("/ai-room/session/{run_id}/messages")
def send_ai_room_message(
    run_id: str,
    payload: AIRoomMessageRequest,
    current_user: AuthenticatedUser | None = Depends(get_optional_user),
) -> dict[str, object]:
    user_id = current_user.id if current_user else None
    if payload.run_id != run_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Run id mismatch.")
    if current_user:
        store.ensure_profile(current_user)

    run_context = store.load_ai_run_context(
        user_id=user_id,
        run_id=run_id,
        guest_id=payload.guest_id,
        run_payload=payload.run_payload,
    )
    if not run_context:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Run context not found.")

    session = store.get_ai_room_session(
        user_id=user_id,
        run_id=run_id,
        guest_id=payload.guest_id,
    )
    memory = store.get_ai_memory(user_id=user_id, guest_id=payload.guest_id)
    session, memory = competitor_ai.answer(
        question=payload.question,
        run_context=run_context,
        memory=memory,
        session=session,
    )
    store.save_ai_room_session(
        user_id=user_id,
        run_id=run_id,
        guest_id=payload.guest_id,
        ai_room_state=session,
        run_context=run_context,
    )
    store.save_ai_memory(
        user_id=user_id,
        guest_id=payload.guest_id,
        memory=memory,
    )
    return {
        "success": True,
        "data": _build_ai_room_response(
            run_id=run_id,
            run_context=run_context,
            session=session,
            memory=memory,
        ),
    }

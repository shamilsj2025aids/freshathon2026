from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx

from app.core.auth import AuthenticatedUser
from app.core.config import get_settings

logger = logging.getLogger(__name__)


class SupabasePersistence:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = self.settings.supabase_url.rstrip("/")
        self.service_role_key = self.settings.supabase_service_role_key
        self.rest_url = f"{self.base_url}/rest/v1" if self.base_url else ""
        self.local_history_root = self.settings.data_dir / "dashboard_history"
        self.local_profiles_dir = self.local_history_root / "profiles"
        self.local_runs_dir = self.local_history_root / "runs"
        self.local_ai_rooms_dir = self.local_history_root / "ai_rooms"
        self.local_ai_memory_dir = self.local_history_root / "ai_memory"
        self.local_profiles_dir.mkdir(parents=True, exist_ok=True)
        self.local_runs_dir.mkdir(parents=True, exist_ok=True)
        self.local_ai_rooms_dir.mkdir(parents=True, exist_ok=True)
        self.local_ai_memory_dir.mkdir(parents=True, exist_ok=True)
        self._cloud_history_status_cache: dict[str, Any] = {
            "checked_at": 0.0,
            "status": {
                "enabled": self.enabled,
                "profiles_available": False,
                "simulation_runs_available": False,
                "simulation_day_metrics_available": False,
                "cloud_history_ready": False,
                "local_fallback_available": True,
            },
        }

    @property
    def enabled(self) -> bool:
        return bool(self.base_url and self.service_role_key)

    def _headers(self, prefer: Optional[str] = None) -> dict[str, str]:
        headers = {
            "apikey": self.service_role_key,
            "Authorization": f"Bearer {self.service_role_key}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _request(
        self,
        method: str,
        table_or_path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json_payload: Any = None,
        prefer: Optional[str] = None,
    ) -> Any:
        if not self.enabled:
            return None

        url = table_or_path if table_or_path.startswith("http") else f"{self.rest_url}/{table_or_path.lstrip('/')}"
        try:
            with httpx.Client(timeout=20.0) as client:
                response = client.request(
                    method,
                    url,
                    params=params,
                    json=json_payload,
                    headers=self._headers(prefer=prefer),
                )
                response.raise_for_status()
                if not response.text:
                    return True
                return response.json()
        except httpx.HTTPError as exc:
            logger.warning("Supabase persistence request failed for %s %s: %s", method, url, exc)
            return None
        except Exception as exc:
            logger.exception("Unexpected persistence failure for %s %s: %s", method, url, exc)
            return None

    def cloud_history_status(self, force_refresh: bool = False) -> dict[str, Any]:
        cache_age = time.monotonic() - float(self._cloud_history_status_cache["checked_at"])
        if not force_refresh and cache_age < 30.0:
            return dict(self._cloud_history_status_cache["status"])

        status = {
            "enabled": self.enabled,
            "profiles_available": False,
            "simulation_runs_available": False,
            "simulation_day_metrics_available": False,
            "cloud_history_ready": False,
            "local_fallback_available": True,
        }
        if self.enabled:
            status["profiles_available"] = (
                self._request("GET", "profiles", params={"select": "id", "limit": 1}) is not None
            )
            status["simulation_runs_available"] = (
                self._request("GET", "simulation_runs", params={"select": "id", "limit": 1}) is not None
            )
            status["simulation_day_metrics_available"] = (
                self._request(
                    "GET",
                    "simulation_day_metrics",
                    params={"select": "id", "limit": 1},
                )
                is not None
            )
            status["cloud_history_ready"] = all(
                (
                    status["profiles_available"],
                    status["simulation_runs_available"],
                    status["simulation_day_metrics_available"],
                )
            )

        self._cloud_history_status_cache = {
            "checked_at": time.monotonic(),
            "status": status,
        }
        return dict(status)

    def _profile_path(self, user_id: str) -> Path:
        return self.local_profiles_dir / f"{user_id}.json"

    def _user_runs_dir(self, user_id: str) -> Path:
        path = self.local_runs_dir / user_id
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _run_path(self, user_id: str, run_id: str) -> Path:
        return self._user_runs_dir(user_id) / f"{run_id}.json"

    def _owner_key(self, user_id: str | None = None, guest_id: str | None = None) -> str:
        raw = user_id or f"guest-{guest_id or 'anonymous'}"
        safe = "".join(char if char.isalnum() or char in {"-", "_"} else "-" for char in raw)
        return safe[:120] or "guest-anonymous"

    def _ai_room_path(self, owner_key: str, run_id: str) -> Path:
        return self.local_ai_rooms_dir / owner_key / f"{run_id}.json"

    def _ai_memory_path(self, owner_key: str) -> Path:
        return self.local_ai_memory_dir / f"{owner_key}.json"

    @staticmethod
    def _default_ai_memory() -> dict[str, Any]:
        return {
            "focus_counts": {},
            "preferred_topics": [],
            "remembered_notes": [],
            "recent_products": [],
            "updated_at": None,
        }

    @staticmethod
    def _default_ai_room_state(run_id: str) -> dict[str, Any]:
        return {
            "run_id": run_id,
            "messages": [],
            "updated_at": None,
        }

    @staticmethod
    def _read_json(path: Path) -> Any | None:
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("Failed to read local persistence file %s: %s", path, exc)
            return None

    @staticmethod
    def _write_json(path: Path, payload: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=True, indent=2), encoding="utf-8")

    @staticmethod
    def _normalize_ai_room_state(run_id: str, payload: dict[str, Any] | None) -> dict[str, Any]:
        base = SupabasePersistence._default_ai_room_state(run_id)
        if not isinstance(payload, dict):
            return base
        messages = payload.get("messages")
        base["messages"] = messages if isinstance(messages, list) else []
        base["updated_at"] = payload.get("updated_at")
        return base

    @staticmethod
    def _build_ai_run_context(run_payload: dict[str, Any] | None) -> dict[str, Any] | None:
        if not isinstance(run_payload, dict):
            return None

        config = run_payload.get("config")
        summary = run_payload.get("summary")
        market_summary = run_payload.get("market_summary")
        if not isinstance(config, dict) or not isinstance(summary, dict) or not isinstance(market_summary, dict):
            return None

        return {
            "run_id": str(run_payload.get("run_id") or run_payload.get("id") or ""),
            "config": config,
            "summary": summary,
            "market_summary": market_summary,
            "mode_analysis": run_payload.get("mode_analysis") if isinstance(run_payload.get("mode_analysis"), dict) else {},
            "competitor_analysis": run_payload.get("competitor_analysis") if isinstance(run_payload.get("competitor_analysis"), dict) else {},
        }

    def _store_local_profile(self, profile: dict[str, Any]) -> dict[str, Any]:
        existing = self._read_json(self._profile_path(profile["id"])) or {}
        merged = {
            "plan_tier": "starter",
            "stripe_customer_id": None,
            "subscription_status": "inactive",
            "ai_memory": self._default_ai_memory(),
            **existing,
            **profile,
        }
        self._write_json(self._profile_path(profile["id"]), merged)
        return merged

    def _ensure_remote_profile_from_local(self, user_id: str) -> bool:
        if not self.enabled:
            return False

        existing = self._request(
            "GET",
            "profiles",
            params={"select": "id", "id": f"eq.{user_id}", "limit": 1},
        )
        if existing:
            return True

        local_profile = self._read_json(self._profile_path(user_id))
        if not isinstance(local_profile, dict) or not local_profile.get("email"):
            return False

        created = self._request(
            "POST",
            "profiles",
            json_payload={
                "id": user_id,
                "email": local_profile["email"],
                "full_name": local_profile.get("full_name"),
                "avatar_url": local_profile.get("avatar_url"),
                "plan_tier": local_profile.get("plan_tier", "starter"),
                "stripe_customer_id": local_profile.get("stripe_customer_id"),
                "subscription_status": local_profile.get("subscription_status", "inactive"),
                "ai_memory": local_profile.get("ai_memory", self._default_ai_memory()),
            },
            prefer="resolution=merge-duplicates,return=minimal",
        )
        return bool(created)

    def _store_local_run(self, user_id: str, run_record: dict[str, Any]) -> str:
        self._write_json(self._run_path(user_id, run_record["id"]), run_record)
        return str(run_record["id"])

    def _list_local_runs(self, user_id: str, limit: int = 8) -> list[dict[str, Any]]:
        runs_dir = self._user_runs_dir(user_id)
        items: list[dict[str, Any]] = []
        for path in runs_dir.glob("*.json"):
            record = self._read_json(path)
            if not isinstance(record, dict):
                continue
            items.append(
                {
                    "id": record.get("id"),
                    "product_name": record.get("product_name"),
                    "summary": record.get("summary", {}),
                    "market_summary": record.get("market_summary", {}),
                    "created_at": record.get("created_at"),
                }
            )
        items.sort(key=lambda row: str(row.get("created_at", "")), reverse=True)
        return items[:limit]

    def _get_local_run(self, user_id: str, run_id: str) -> Optional[dict[str, Any]]:
        record = self._read_json(self._run_path(user_id, run_id))
        return record if isinstance(record, dict) else None

    def _build_day_rows(self, run_id: str, daily_metrics: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [
            {
                "run_id": run_id,
                "day_index": metric["day"],
                "buyers": metric["buyers"],
                "waiting": metric["waiting"],
                "leaving": metric["leaving"],
                "revenue": max(float(metric["revenue"]), 0.0),
                "conversion_rate": metric["conversion_rate"],
                "average_satisfaction": metric["average_satisfaction"],
                "social_proof": metric["social_proof"],
                "missed_hits": metric["missed_hits"],
            }
            for metric in daily_metrics
        ]

    def _upsert_remote_run(self, run_record: dict[str, Any]) -> bool:
        if not self.cloud_history_status().get("cloud_history_ready"):
            return False

        created = self._request(
            "POST",
            "simulation_runs",
            json_payload={key: value for key, value in run_record.items() if key != "daily_metrics"},
            prefer="resolution=merge-duplicates,return=minimal",
        )
        if not created:
            return False

        day_rows = self._build_day_rows(str(run_record["id"]), run_record.get("daily_metrics", []))
        if not day_rows:
            return True

        inserted = self._request(
            "POST",
            "simulation_day_metrics?on_conflict=run_id,day_index",
            json_payload=day_rows,
            prefer="resolution=merge-duplicates,return=minimal",
        )
        return bool(inserted)

    def sync_local_history(self, user_id: str, force_refresh: bool = False) -> dict[str, Any]:
        status = self.cloud_history_status(force_refresh=force_refresh)
        local_paths = sorted(self._user_runs_dir(user_id).glob("*.json"))
        result = {
            "cloud_history_ready": bool(status.get("cloud_history_ready")),
            "local_run_count": len(local_paths),
            "synced_runs": 0,
            "profile_ready": False,
        }
        if not status.get("cloud_history_ready"):
            return result

        result["profile_ready"] = self._ensure_remote_profile_from_local(user_id)
        if not result["profile_ready"]:
            return result

        for path in local_paths:
            run_record = self._read_json(path)
            if not isinstance(run_record, dict) or not run_record.get("id"):
                continue
            if self._upsert_remote_run(run_record):
                result["synced_runs"] += 1
        return result

    def ensure_profile(self, user: AuthenticatedUser) -> dict[str, Any]:
        profile = {
            "id": user.id,
            "email": user.email or "",
            "full_name": user.full_name,
            "avatar_url": user.avatar_url,
            "ai_memory": self._default_ai_memory(),
        }

        if not self.enabled:
            return self._store_local_profile(profile)

        created = self._request(
            "POST",
            "profiles",
            json_payload=profile,
            prefer="resolution=merge-duplicates,return=minimal",
        )
        profile_rows = self._request(
            "GET",
            "profiles",
            params={"select": "*", "id": f"eq.{user.id}", "limit": 1},
        ) or []
        if profile_rows:
            return self._store_local_profile(profile_rows[0])
        if created:
            return self._store_local_profile(profile)
        return self._store_local_profile(profile)

    def store_run(self, user_id: str, run_payload: dict[str, Any]) -> Optional[str]:
        run_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        run_record = {
            "id": run_id,
            "user_id": user_id,
            "product_name": run_payload["config"]["product_name"],
            "config": run_payload["config"],
            "summary": run_payload["summary"],
            "model_metrics": run_payload["model_metrics"],
            "market_summary": run_payload["market_summary"],
            "mode_analysis": run_payload.get("mode_analysis", {}),
            "competitor_analysis": run_payload.get("competitor_analysis", {}),
            "ai_room_state": self._default_ai_room_state(run_id),
            "agent_highlights": run_payload["agent_snapshots"],
            "daily_metrics": run_payload["daily_metrics"],
            "created_at": created_at,
        }

        self._store_local_run(user_id, run_record)
        if not self.cloud_history_status().get("cloud_history_ready"):
            return run_id

        self._upsert_remote_run(run_record)
        return run_id

    def list_runs(self, user_id: str, limit: int = 8) -> list[dict[str, Any]]:
        local_runs = self._list_local_runs(user_id, limit=limit)
        status = self.cloud_history_status()
        if not status.get("cloud_history_ready"):
            return local_runs

        self.sync_local_history(user_id)

        remote_runs = self._request(
            "GET",
            "simulation_runs",
            params={
                "select": "id,product_name,summary,market_summary,created_at",
                "user_id": f"eq.{user_id}",
                "order": "created_at.desc",
                "limit": limit,
            },
        ) or []
        merged: dict[str, dict[str, Any]] = {
            str(run["id"]): run
            for run in local_runs
            if isinstance(run, dict) and run.get("id")
        }
        for run in remote_runs:
            if isinstance(run, dict) and run.get("id"):
                merged[str(run["id"])] = run
        items = list(merged.values())
        items.sort(key=lambda row: str(row.get("created_at", "")), reverse=True)
        return items[:limit]

    def get_run(self, user_id: str, run_id: str) -> Optional[dict[str, Any]]:
        local_run = self._get_local_run(user_id, run_id)
        status = self.cloud_history_status()
        if not status.get("cloud_history_ready"):
            return local_run

        run_rows = self._request(
            "GET",
            "simulation_runs",
            params={
                "select": "*",
                "id": f"eq.{run_id}",
                "user_id": f"eq.{user_id}",
                "limit": 1,
            },
        ) or []
        if not run_rows:
            return local_run

        daily_rows = self._request(
            "GET",
            "simulation_day_metrics",
            params={"select": "*", "run_id": f"eq.{run_id}", "order": "day_index.asc"},
        ) or []
        run_rows[0]["daily_metrics"] = daily_rows
        if isinstance(local_run, dict):
            if not run_rows[0].get("mode_analysis") and local_run.get("mode_analysis"):
                run_rows[0]["mode_analysis"] = local_run.get("mode_analysis")
            if not run_rows[0].get("competitor_analysis") and local_run.get("competitor_analysis"):
                run_rows[0]["competitor_analysis"] = local_run.get("competitor_analysis")
            if not run_rows[0].get("ai_room_state") and local_run.get("ai_room_state"):
                run_rows[0]["ai_room_state"] = local_run.get("ai_room_state")
        return run_rows[0]

    def _get_local_ai_room_record(self, owner_key: str, run_id: str) -> Optional[dict[str, Any]]:
        record = self._read_json(self._ai_room_path(owner_key, run_id))
        return record if isinstance(record, dict) else None

    def _store_local_ai_room_record(self, owner_key: str, run_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        self._write_json(self._ai_room_path(owner_key, run_id), payload)
        return payload

    def _store_local_ai_memory(self, owner_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        merged = {
            **self._default_ai_memory(),
            **(payload if isinstance(payload, dict) else {}),
        }
        self._write_json(self._ai_memory_path(owner_key), merged)
        return merged

    def _get_local_ai_memory(self, owner_key: str) -> dict[str, Any]:
        record = self._read_json(self._ai_memory_path(owner_key))
        if isinstance(record, dict):
            return {
                **self._default_ai_memory(),
                **record,
            }
        return self._default_ai_memory()

    def _update_local_run_ai_state(
        self,
        user_id: str,
        run_id: str,
        ai_room_state: dict[str, Any],
        run_context: dict[str, Any] | None = None,
    ) -> None:
        local_run = self._get_local_run(user_id, run_id)
        if not isinstance(local_run, dict):
            return
        local_run["ai_room_state"] = self._normalize_ai_room_state(run_id, ai_room_state)
        if isinstance(run_context, dict):
            if run_context.get("mode_analysis"):
                local_run["mode_analysis"] = run_context.get("mode_analysis")
            if run_context.get("competitor_analysis"):
                local_run["competitor_analysis"] = run_context.get("competitor_analysis")
        self._store_local_run(user_id, local_run)

    def load_ai_run_context(
        self,
        *,
        user_id: str | None,
        run_id: str,
        guest_id: str | None = None,
        run_payload: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        owner_key = self._owner_key(user_id, guest_id)
        local_room = self._get_local_ai_room_record(owner_key, run_id)
        if isinstance(local_room, dict):
            room_context = self._build_ai_run_context(local_room.get("run_context"))
            if room_context:
                return room_context

        if user_id:
            run_record = self.get_run(user_id, run_id)
            run_context = self._build_ai_run_context(run_record)
            if run_context:
                return run_context

        payload_context = self._build_ai_run_context(run_payload)
        if payload_context:
            return payload_context

        return None

    def get_ai_room_session(
        self,
        *,
        user_id: str | None,
        run_id: str,
        guest_id: str | None = None,
    ) -> dict[str, Any]:
        owner_key = self._owner_key(user_id, guest_id)
        local_room = self._get_local_ai_room_record(owner_key, run_id)
        if isinstance(local_room, dict):
            return self._normalize_ai_room_state(run_id, local_room)

        if user_id:
            run_record = self.get_run(user_id, run_id)
            if isinstance(run_record, dict):
                return self._normalize_ai_room_state(run_id, run_record.get("ai_room_state"))

        return self._default_ai_room_state(run_id)

    def save_ai_room_session(
        self,
        *,
        user_id: str | None,
        run_id: str,
        ai_room_state: dict[str, Any],
        guest_id: str | None = None,
        run_context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        owner_key = self._owner_key(user_id, guest_id)
        existing_record = self._get_local_ai_room_record(owner_key, run_id) or {}
        next_state = self._normalize_ai_room_state(run_id, ai_room_state)
        next_record = {
            **existing_record,
            "run_id": run_id,
            "owner_key": owner_key,
            "updated_at": next_state.get("updated_at"),
            "messages": next_state.get("messages", []),
            "run_context": self._build_ai_run_context(run_context or existing_record.get("run_context")),
        }
        self._store_local_ai_room_record(owner_key, run_id, next_record)

        if user_id:
            self._update_local_run_ai_state(
                user_id=user_id,
                run_id=run_id,
                ai_room_state=next_state,
                run_context=run_context,
            )
            self._request(
                "PATCH",
                "simulation_runs",
                params={"id": f"eq.{run_id}", "user_id": f"eq.{user_id}"},
                json_payload={
                    "ai_room_state": next_state,
                    **(
                        {"mode_analysis": run_context.get("mode_analysis")}
                        if isinstance(run_context, dict) and run_context.get("mode_analysis")
                        else {}
                    ),
                    **(
                        {"competitor_analysis": run_context.get("competitor_analysis")}
                        if isinstance(run_context, dict) and run_context.get("competitor_analysis")
                        else {}
                    ),
                },
                prefer="return=minimal",
            )

        return next_state

    def get_ai_memory(
        self,
        *,
        user_id: str | None,
        guest_id: str | None = None,
    ) -> dict[str, Any]:
        owner_key = self._owner_key(user_id, guest_id)
        local_memory = self._get_local_ai_memory(owner_key)
        if not user_id:
            return local_memory

        profile = self._read_json(self._profile_path(user_id)) or {}
        if isinstance(profile, dict) and isinstance(profile.get("ai_memory"), dict):
            local_memory = {
                **local_memory,
                **profile["ai_memory"],
            }

        if self.enabled:
            remote_rows = self._request(
                "GET",
                "profiles",
                params={"select": "id,ai_memory", "id": f"eq.{user_id}", "limit": 1},
            ) or []
            if remote_rows and isinstance(remote_rows[0], dict) and isinstance(remote_rows[0].get("ai_memory"), dict):
                local_memory = {
                    **local_memory,
                    **remote_rows[0]["ai_memory"],
                }
        return {
            **self._default_ai_memory(),
            **local_memory,
        }

    def save_ai_memory(
        self,
        *,
        user_id: str | None,
        memory: dict[str, Any],
        guest_id: str | None = None,
    ) -> dict[str, Any]:
        owner_key = self._owner_key(user_id, guest_id)
        next_memory = {
            **self._default_ai_memory(),
            **(memory if isinstance(memory, dict) else {}),
        }
        self._store_local_ai_memory(owner_key, next_memory)

        if not user_id:
            return next_memory

        local_profile = self._read_json(self._profile_path(user_id)) or {"id": user_id}
        if isinstance(local_profile, dict):
            self._store_local_profile({**local_profile, "ai_memory": next_memory})

        self._request(
            "PATCH",
            "profiles",
            params={"id": f"eq.{user_id}"},
            json_payload={"ai_memory": next_memory},
            prefer="return=minimal",
        )
        return next_memory

    def update_plan(
        self,
        user_id: str,
        plan_tier: str,
        stripe_customer_id: Optional[str] = None,
        subscription_status: Optional[str] = None,
    ) -> None:
        payload: dict[str, Any] = {"plan_tier": plan_tier}
        if stripe_customer_id:
            payload["stripe_customer_id"] = stripe_customer_id
        if subscription_status:
            payload["subscription_status"] = subscription_status

        local_profile = self._read_json(self._profile_path(user_id)) or {"id": user_id}
        self._store_local_profile({**local_profile, **payload})
        if not self.enabled:
            return

        self._request(
            "PATCH",
            "profiles",
            params={"id": f"eq.{user_id}"},
            json_payload=payload,
            prefer="return=minimal",
        )

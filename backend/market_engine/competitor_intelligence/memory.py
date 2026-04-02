from __future__ import annotations

import json
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import get_settings

MEMORY_STORE_FILENAME = "memory_store.json"


def _get_memory_store_path() -> Path:
    settings = get_settings()
    path = settings.data_dir / "competitor_intelligence"
    path.mkdir(parents=True, exist_ok=True)
    return path / MEMORY_STORE_FILENAME


def load_memory_store() -> dict[str, Any]:
    path = _get_memory_store_path()
    if not path.exists():
        return {
            "patterns": {},
            "recent_mistakes": [],
        }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {
            "patterns": {},
            "recent_mistakes": [],
        }

    patterns = payload.get("patterns")
    recent_mistakes = payload.get("recent_mistakes")
    return {
        "patterns": patterns if isinstance(patterns, dict) else {},
        "recent_mistakes": recent_mistakes if isinstance(recent_mistakes, list) else [],
    }


def update_memory_store(identified_mistakes: list[dict[str, Any]]) -> dict[str, Any]:
    store = load_memory_store()
    patterns = dict(store.get("patterns", {}))
    recent_items = deque(store.get("recent_mistakes", []), maxlen=24)
    timestamp = datetime.now(timezone.utc).isoformat()

    for item in identified_mistakes:
        pattern_key = str(item.get("pattern_key") or "").strip()
        if not pattern_key:
            continue

        existing = patterns.get(pattern_key, {})
        patterns[pattern_key] = {
            "count": int(existing.get("count", 0)) + 1,
            "mistake": item.get("mistake"),
            "last_seen_at": timestamp,
            "last_success_probability_delta": float(item.get("success_probability_delta", 0.0)),
        }
        recent_items.append(
            {
                "pattern_key": pattern_key,
                "mistake": item.get("mistake"),
                "recorded_at": timestamp,
            }
        )

    next_store = {
        "patterns": patterns,
        "recent_mistakes": list(recent_items),
    }
    _get_memory_store_path().write_text(json.dumps(next_store, indent=2), encoding="utf-8")
    return next_store

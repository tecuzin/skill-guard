"""Tiny JSON-file store for submissions (one record per analyzed skill)."""

import json
import threading
import uuid
from datetime import datetime, timezone
from typing import Any

from .config import settings

_lock = threading.Lock()
_records: dict[str, dict[str, Any]] = {}
_path = settings.data_dir / "submissions.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _load() -> None:
    if _path.exists():
        _records.update(json.loads(_path.read_text()))


def _save() -> None:
    _path.parent.mkdir(parents=True, exist_ok=True)
    tmp = _path.with_suffix(".tmp")
    tmp.write_text(json.dumps(_records, ensure_ascii=False, indent=2))
    tmp.replace(_path)


def create(name: str, code: str, analysis: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        rec = {
            "id": uuid.uuid4().hex[:12],
            "name": name,
            "code": code,
            "analysis": analysis,
            "status": "allowed" if analysis["verdict"] == "allowed" else "needs_review",
            "created_at": _now(),
            "updated_at": _now(),
            "resume_url": None,
            "decision": None,
            "launch": None,
        }
        _records[rec["id"]] = rec
        _save()
        return rec


def get(sub_id: str) -> dict[str, Any] | None:
    with _lock:
        rec = _records.get(sub_id)
        return dict(rec) if rec else None


def update(sub_id: str, **fields: Any) -> dict[str, Any]:
    with _lock:
        rec = _records[sub_id]
        rec.update(fields, updated_at=_now())
        _save()
        return dict(rec)


def all_records() -> list[dict[str, Any]]:
    with _lock:
        return sorted((dict(r) for r in _records.values()), key=lambda r: r["created_at"], reverse=True)


try:
    _load()
except (OSError, json.JSONDecodeError):
    pass

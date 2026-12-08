from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def normalize_run_context(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        raise RuntimeError("Mage run context phai la object.")

    run_id = value.get("etl_run_id")
    started_at = value.get("started_at")
    if not isinstance(run_id, str) or not run_id.strip():
        raise RuntimeError("Mage run context thieu etl_run_id hop le.")
    if not isinstance(started_at, str) or not started_at.strip():
        raise RuntimeError("Mage run context thieu started_at hop le.")

    try:
        parsed_started_at = datetime.fromisoformat(started_at.replace("Z", "+00:00"))
    except ValueError as exc:
        raise RuntimeError("Mage run context started_at khong phai ISO datetime.") from exc
    if parsed_started_at.tzinfo is None:
        raise RuntimeError("Mage run context started_at phai co timezone.")

    return {
        "etl_run_id": run_id,
        "started_at": parsed_started_at.astimezone(timezone.utc).isoformat(),
    }


def extract_run_context(args: tuple[Any, ...]) -> dict[str, str]:
    contexts = [
        value for value in args
        if isinstance(value, dict) and "etl_run_id" in value and "started_at" in value
    ]
    if len(contexts) != 1:
        raise RuntimeError(
            "Transformer can dung dung mot Mage run context tu create_etl_run_context."
        )
    return normalize_run_context(contexts[0])

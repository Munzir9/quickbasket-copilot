"""JSON Lines logging for QuickBasket Support Copilot."""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
from typing import Any

from copilot.config import writable_runtime_path
from copilot.safety import mask_pii

_TEXT_LIMIT = 500
_BLOCKED_TEXT_LIMIT = 200
_TEXT_FIELDS = {"text", "reason", "error"}


def _mask_value(value: Any, *, limit: int | None = None) -> Any:
    """Mask PII in strings, dicts, and lists so nested data is safe to log."""
    if isinstance(value, str):
        masked = mask_pii(value)
        if limit is not None and len(masked) > limit:
            return masked[:limit]
        return masked
    if isinstance(value, dict):
        return {str(k): _mask_value(v, limit=_TEXT_LIMIT if k in _TEXT_FIELDS else None) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_mask_value(item) for item in value]
    return value


def _resolve_path(path: str | Path) -> Path:
    """Keep log files in /tmp on Vercel; leave local paths unchanged."""
    return Path(writable_runtime_path(path))


def log_event(path: str, event: str, level: str = "INFO", **fields: Any) -> dict[str, Any]:
    """Write one masked JSON log line and return the logged record."""
    text_limit = _BLOCKED_TEXT_LIMIT if event == "guardrail_blocked" else _TEXT_LIMIT
    record: dict[str, Any] = {
        "time": datetime.now().isoformat(timespec="seconds"),
        "level": level,
        "event": event,
    }
    for key, value in fields.items():
        record[key] = _mask_value(value, limit=text_limit if key == "text" else None)

    log_path = _resolve_path(path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return record


def summarize_logs(path: str) -> dict[str, int]:
    """Summarize log counts from a JSONL file. Missing file returns all zeros."""
    summary: dict[str, int] = {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }

    log_path = _resolve_path(path)
    if not log_path.exists():
        return summary

    with log_path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue

            event = record.get("event")
            if event == "message_in":
                summary["messages_in"] += 1
            elif event == "message_out":
                summary["messages_out"] += 1
            elif event == "tool_call":
                summary["tool_calls"] += 1
                if record.get("ok") is False:
                    summary["tool_errors"] += 1
            elif event in {"guardrail_blocked", "prompt_leak_blocked"}:
                summary["blocked"] += 1
            elif event == "approval" and record.get("tool") == "issue_refund":
                decision = record.get("decision")
                if decision in {"approve", "auto"}:
                    summary["refunds_approved"] += 1
                elif decision == "reject":
                    summary["refunds_rejected"] += 1
            if record.get("level") == "ERROR":
                summary["errors"] += 1

    return summary

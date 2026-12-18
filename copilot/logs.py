"""JSON Lines logging for QuickBasket Support Copilot."""

from __future__ import annotations

from typing import Any


def log_event(path: str, event: str, level: str = "INFO", **fields: Any) -> dict[str, Any]:
    """Write one masked JSON log line and return the logged record."""
    raise NotImplementedError


def summarize_logs(path: str) -> dict[str, int]:
    """Summarize log counts from a JSONL file. Missing file returns all zeros."""
    raise NotImplementedError

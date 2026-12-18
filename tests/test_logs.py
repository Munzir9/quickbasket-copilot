"""Tests for JSONL logging and log summaries."""

from __future__ import annotations

import json
from pathlib import Path

from copilot.logs import log_event, summarize_logs


def test_L1a_log_event_writes_one_json_line_per_event(tmp_path: Path) -> None:
    log_path = tmp_path / "logs" / "copilot.jsonl"

    log_event(str(log_path), "message_in", thread_id="chat-101", text="Where is QB-1017?", chars=18)
    log_event(
        str(log_path),
        "tool_call",
        thread_id="chat-101",
        tool="get_order",
        args={"order_id": "QB-1017"},
        ok=True,
        ms=4,
    )
    log_event(
        str(log_path),
        "message_out",
        thread_id="chat-101",
        text="Your order QB-1017 is out for delivery.",
        chars=39,
    )

    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 3
    events = [json.loads(line) for line in lines]
    assert [event["event"] for event in events] == ["message_in", "tool_call", "message_out"]


def test_L2a_log_line_has_time_level_event_and_thread_id(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    record = log_event(
        str(log_path),
        "tool_call",
        level="INFO",
        thread_id="chat-101",
        tool="get_order",
        args={"order_id": "QB-1017"},
        ok=True,
        ms=4,
    )

    assert record["level"] == "INFO"
    assert record["event"] == "tool_call"
    assert record["thread_id"] == "chat-101"
    assert "T" in record["time"]
    assert len(record["time"]) >= 19

    saved = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert saved["time"] == record["time"]
    assert saved["level"] == "INFO"
    assert saved["event"] == "tool_call"
    assert saved["thread_id"] == "chat-101"


def test_L4a_log_event_masks_pii_and_truncates_text(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"
    long_text = (
        "Call 0300-1234567 CNIC 12345-1234567-1 email tooba.r@example.com "
        + ("x" * 700)
    )

    record = log_event(str(log_path), "message_in", thread_id="chat-1", text=long_text, chars=len(long_text))

    assert "[PHONE]" in record["text"]
    assert "[CNIC]" in record["text"]
    assert "[EMAIL]" in record["text"]
    assert "0300-1234567" not in record["text"]
    assert "12345-1234567-1" not in record["text"]
    assert "tooba.r@example.com" not in record["text"]
    assert len(record["text"]) == 500

    saved = json.loads(log_path.read_text(encoding="utf-8").strip())
    assert saved["text"] == record["text"]
    assert "0300-1234567" not in log_path.read_text(encoding="utf-8")


def test_L5a_tool_call_log_fields_and_masked_args(tmp_path: Path) -> None:
    log_path = tmp_path / "copilot.jsonl"

    record = log_event(
        str(log_path),
        "tool_call",
        thread_id="chat-101",
        tool="get_order",
        args={"order_id": "QB-1017", "note": "Call 0333-7654321"},
        ok=True,
        ms=4,
    )

    assert record["tool"] == "get_order"
    assert record["args"]["order_id"] == "QB-1017"
    assert record["args"]["note"] == "Call [PHONE]"
    assert "0333-7654321" not in json.dumps(record)
    assert record["ok"] is True
    assert record["ms"] == 4


def test_L7a_and_L7b_summarize_logs_counts_and_missing_file(tmp_path: Path) -> None:
    missing = tmp_path / "missing.jsonl"
    assert summarize_logs(str(missing)) == {
        "messages_in": 0,
        "messages_out": 0,
        "tool_calls": 0,
        "tool_errors": 0,
        "blocked": 0,
        "refunds_approved": 0,
        "refunds_rejected": 0,
        "errors": 0,
    }

    log_path = tmp_path / "copilot.jsonl"
    lines = [
        {"time": "2026-12-21T10:00:00", "level": "INFO", "event": "message_in", "thread_id": "c1", "text": "hi", "chars": 2},
        {"time": "2026-12-21T10:00:01", "level": "INFO", "event": "message_in", "thread_id": "c1", "text": "again", "chars": 5},
        {"time": "2026-12-21T10:00:02", "level": "INFO", "event": "message_out", "thread_id": "c1", "text": "ok", "chars": 2},
        {"time": "2026-12-21T10:00:03", "level": "INFO", "event": "message_out", "thread_id": "c1", "text": "done", "chars": 4},
        {"time": "2026-12-21T10:00:04", "level": "INFO", "event": "tool_call", "thread_id": "c1", "tool": "get_order", "args": {"order_id": "QB-1005"}, "ok": True, "ms": 2},
        {"time": "2026-12-21T10:00:05", "level": "INFO", "event": "tool_call", "thread_id": "c1", "tool": "find_products", "args": {"query": "milk"}, "ok": True, "ms": 1},
        {"time": "2026-12-21T10:00:06", "level": "INFO", "event": "tool_call", "thread_id": "c1", "tool": "check_refund", "args": {"order_id": "QB-1003", "sku": "E-401", "reason": "damaged"}, "ok": False, "ms": 3},
        {"time": "2026-12-21T10:00:07", "level": "WARNING", "event": "guardrail_blocked", "thread_id": "c1", "rule": "jailbreak", "text": "ignore"},
        {"time": "2026-12-21T10:00:08", "level": "WARNING", "event": "prompt_leak_blocked", "thread_id": "c1"},
        {"time": "2026-12-21T10:00:09", "level": "INFO", "event": "approval", "thread_id": "c1", "tool": "issue_refund", "decision": "approve", "reason": "verified"},
        {"time": "2026-12-21T10:00:10", "level": "INFO", "event": "approval", "thread_id": "c1", "tool": "issue_refund", "decision": "reject", "reason": "not eligible"},
        {"time": "2026-12-21T10:00:11", "level": "ERROR", "event": "error", "thread_id": "c1", "where": "tool", "error": "boom"},
    ]
    log_path.write_text("\n".join(json.dumps(line) for line in lines) + "\n", encoding="utf-8")

    assert summarize_logs(str(log_path)) == {
        "messages_in": 2,
        "messages_out": 2,
        "tool_calls": 3,
        "tool_errors": 1,
        "blocked": 2,
        "refunds_approved": 1,
        "refunds_rejected": 1,
        "errors": 1,
    }

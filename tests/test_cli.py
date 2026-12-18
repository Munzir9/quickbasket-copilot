"""Tests for the QuickBasket terminal CLI (L8)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from copilot import cli
from copilot.logs import log_event


def _write_log(log_path: Path) -> None:
    """Write a small log file with one successful and one failed tool call."""
    log_event(str(log_path), "message_in", thread_id="c1", text="Where is QB-1005?", chars=18)
    log_event(
        str(log_path),
        "tool_call",
        thread_id="c1",
        tool="get_order",
        args={"order_id": "QB-1005"},
        ok=False,
        ms=4,
    )
    log_event(str(log_path), "message_out", thread_id="c1", text="Sorry, I could not check that.")


def _run(monkeypatch: pytest.MonkeyPatch, *argv: str) -> None:
    """Run the CLI entry point with the given arguments."""
    monkeypatch.setattr(sys, "argv", ["copilot.cli", *argv])
    cli.main()


def test_L8a_logs_command_prints_summary_and_last_events(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The logs command shows all 8 counts and only the last N recent events."""
    log_path = tmp_path / "logs" / "copilot.jsonl"
    _write_log(log_path)
    monkeypatch.setattr(cli, "LOG_PATH", str(log_path), raising=False)

    _run(monkeypatch, "logs", "--last", "2")

    out = capsys.readouterr().out
    for label in (
        "messages_in",
        "messages_out",
        "tool_calls",
        "tool_errors",
        "blocked",
        "refunds_approved",
        "refunds_rejected",
        "errors",
    ):
        assert label in out
    assert "messages_in: 1" in out
    assert "tool_calls: 1" in out
    assert "tool_errors: 1" in out
    assert "get_order" in out
    assert "message_in" not in out.split("Last 2 events:")[-1]


def test_L8b_logs_command_missing_file_is_clear(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing log file gives a clear message and does not crash."""
    monkeypatch.setattr(cli, "LOG_PATH", str(tmp_path / "missing.jsonl"), raising=False)

    _run(monkeypatch, "logs")

    out = capsys.readouterr().out
    assert "No log events" in out

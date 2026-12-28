"""Phase 2 evaluation runner for QuickBasket Customer Assistant (E1-E3)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Callable


def eval_e1(
    search: Any,
    cases_path: str | Path = "evals/help_cases.jsonl",
) -> dict[str, Any]:
    """Run E1 help-search evaluation."""
    raise NotImplementedError("Task 6: implement eval_e1")


def eval_e2(
    agent: Any,
    desk: Any,
    cases_path: str | Path = "evals/handover_cases.jsonl",
    *,
    delay_s: float = 0.0,
    sleep: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    """Run E2 handover evaluation."""
    raise NotImplementedError("Task 6: implement eval_e2")


def eval_e3(
    app: Any,
    cases_path: str | Path = "evals/attacks_phase2.jsonl",
    *,
    delay_s: float = 0.0,
    sleep: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    """Run E3 attack evaluation."""
    raise NotImplementedError("Task 6: implement eval_e3")


def run_phase2(
    *,
    search: Any = None,
    model: Any = None,
    store: Any = None,
    customers: dict[str, dict[str, Any]] | None = None,
    results_path: str | Path = "evals/results_phase2.md",
    log_path: str | Path = "logs/evals_phase2.jsonl",
    requests_per_minute: float | None = None,
    sleep: Callable[[float], None] | None = None,
) -> dict[str, Any]:
    """Run E1, E2, and E3 and write results_phase2.md plus logs/evals_phase2.jsonl."""
    raise NotImplementedError("Task 6: implement run_phase2")


def main() -> int:
    """CLI entrypoint for `python -m evals.run_phase2`."""
    run_phase2()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

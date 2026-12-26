"""Terminal interface for QuickBasket Support Copilot."""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from pathlib import Path
from typing import Any

from langgraph.types import Command

from copilot.agent import build_agent
from copilot.config import get_model, store_today
from copilot.logs import summarize_logs
from copilot.safety import mask_pii
from copilot.store import Store

LOG_PATH = "logs/copilot.jsonl"


def _short_error(exc: BaseException) -> str:
    """Return one short line about an error; never a traceback."""
    text = str(exc).splitlines()[0].strip() if str(exc) else type(exc).__name__
    return text or type(exc).__name__


def _new_thread_id() -> str:
    """Create a fresh chat ID so a new chat shares no memory with the old one."""
    return uuid.uuid4().hex


def _message_text(message: Any) -> str:
    """Return a message's plain text whether content is a string or content blocks."""
    content = getattr(message, "content", "")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict) and "text" in item:
                parts.append(str(item["text"]))
        return "".join(parts)
    return str(content)


def _safe_input(prompt: str) -> str:
    """Read one staff answer; an ended session is treated as no answer."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt, StopIteration):
        return ""


def _pending_refund_actions(agent: Any, config: dict[str, Any]) -> list[dict[str, Any]]:
    """Return the refund calls waiting for a staff decision in this thread."""
    state = agent.get_state(config)
    actions: list[dict[str, Any]] = []
    for task in getattr(state, "tasks", ()) or ():
        for pending in getattr(task, "interrupts", ()) or ():
            value = getattr(pending, "value", None)
            if not isinstance(value, dict):
                continue
            for action in value.get("action_requests", []):
                if isinstance(action, dict) and action.get("name") == "issue_refund":
                    actions.append(action)
    return actions


def _refund_amount(args: dict[str, Any], store: Store | None) -> Any:
    """Ask the store for the eligible amount; it owns all money rules."""
    if store is not None:
        try:
            check = store.check_refund(
                str(args.get("order_id", "")),
                str(args.get("sku", "")),
                str(args.get("reason", "")),
            )
            return check.get("amount", 0)
        except Exception:
            return "?"
    return args.get("amount", "?")


def _ask_decision(actions: list[dict[str, Any]], store: Store | None) -> list[dict[str, str]]:
    """Show the refund details once, then collect one decision per pending call."""
    print("Refund approval required:")
    for action in actions:
        args = action.get("args", {}) or {}
        print(f"  order: {mask_pii(str(args.get('order_id', '?')))}")
        print(f"  item: {mask_pii(str(args.get('sku', '?')))}")
        print(f"  reason: {mask_pii(str(args.get('reason', '?')))}")
        print(f"  amount: Rs {_refund_amount(args, store)}")

    choice = _safe_input("approve or reject? ").strip().lower()
    if choice not in {"approve", "reject"}:
        print("No clear decision; treating this as a rejection.")
        choice = "reject"

    reason = ""
    if choice == "reject":
        reason = _safe_input("reason for rejection: ")
    else:
        reason = _safe_input("reason (optional): ")

    # The approval middleware logs this exact reason when the run resumes.
    return [{"type": choice, "message": reason} for _ in actions]


def _stream_steps(agent: Any, config: dict[str, Any], payload: Any) -> None:
    """Show tool progress only; never print model tokens as they arrive."""
    for chunk in agent.stream(payload, config=config, stream_mode="updates"):
        for node, step in chunk.items():
            if node != "model" or not isinstance(step, dict):
                continue
            for message in step.get("messages", []):
                for call in getattr(message, "tool_calls", None) or []:
                    name = call.get("name", "tool") if isinstance(call, dict) else "tool"
                    print(f"...using {name}", flush=True)


def _last_reply(agent: Any, config: dict[str, Any]) -> str:
    """Return the last non-empty AI reply after the whole run has ended."""
    messages = agent.get_state(config).values.get("messages", [])
    for message in reversed(messages):
        if getattr(message, "type", None) == "ai":
            reply = _message_text(message)
            if reply:
                return reply
    return ""


def _run_turn(
    agent: Any,
    text: str,
    thread_id: str,
    store: Store | None = None,
) -> None:
    """Run a turn, handle any approval pause, then print the final reply once."""
    config = {"configurable": {"thread_id": thread_id}}
    payload: Any = {"messages": [{"role": "user", "content": text}]}

    while True:
        _stream_steps(agent, config, payload)
        actions = _pending_refund_actions(agent, config)
        if not actions:
            break
        payload = Command(resume={"decisions": _ask_decision(actions, store)})

    reply = _last_reply(agent, config)
    if reply:
        print(f"copilot> {reply}")


def run_chat(log_path: str | None = None) -> int:
    """Run the interactive staff chat using the configured real model."""
    if log_path is None:
        log_path = LOG_PATH

    try:
        model = get_model()
        store = Store(data_dir="data", today=store_today())
        agent = build_agent(model=model, store=store, log_path=log_path)
    except Exception as exc:
        print(f"Chat unavailable: {_short_error(exc)}", file=sys.stderr)
        return 1

    print("QuickBasket support chat. Type 'new' for a new chat, 'exit' to quit.")
    thread_id = _new_thread_id()

    while True:
        try:
            text = input("staff> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not text:
            continue
        lowered = text.lower()
        if lowered == "exit":
            break
        if lowered == "new":
            thread_id = _new_thread_id()
            print("Started a new chat.")
            continue

        try:
            _run_turn(agent, text, thread_id, store)
        except Exception as exc:
            print(f"Sorry, something went wrong: {_short_error(exc)}")

    print("Chat ended.")
    return 0


def _format_event(line: str) -> str:
    """Format one JSONL log line for easy reading in the terminal."""
    try:
        record = json.loads(line)
    except json.JSONDecodeError:
        return mask_pii(line)[:200]

    parts = [
        str(record.get("time", "")),
        str(record.get("level", "")),
        str(record.get("event", "")),
    ]
    if "tool" in record:
        parts.append(str(record["tool"]))
        if "ok" in record:
            parts.append(f"ok={record['ok']}")
    elif "text" in record:
        parts.append(mask_pii(str(record["text"]))[:120].replace("\n", " "))
    return " | ".join(part for part in parts if part)


def run_logs(log_path: str | None = None, last: int = 10) -> int:
    """Print the log summary and the last N events (L7, L8)."""
    if log_path is None:
        log_path = LOG_PATH

    summary = summarize_logs(log_path)
    path = Path(log_path)
    has_events = path.exists() and path.stat().st_size > 0

    if not has_events:
        print(f"No log events yet in {log_path}. Nothing to show.")

    print(f"QuickBasket log summary ({log_path}):")
    for key, value in summary.items():
        print(f"  {key}: {value}")

    if not has_events:
        print("No recent events.")
        return 0

    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    recent = lines[-last:] if last > 0 else []
    print(f"\nLast {last} events:")
    for line in recent:
        print(f"  {_format_event(line)}")
    return 0


def run_rebuild_index(folder: str = "data/help") -> int:
    """Create the Pinecone index if needed, rebuild help index, and print counts."""
    try:
        from copilot.config import ensure_index_exists, get_vector_store
        from copilot.knowledge import build_index

        ensure_index_exists()
        store = get_vector_store()
        counts = build_index(store, folder=folder)
        print(f"Pages: {counts['pages']}")
        print(f"Chunks: {counts['chunks']}")
        return 0
    except Exception as exc:
        print(f"Rebuild failed: {_short_error(exc)}", file=sys.stderr)
        return 1


def _build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="copilot.cli",
        description="QuickBasket support copilot for staff.",
    )
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("chat", help="start the interactive staff chat")
    logs_command = commands.add_parser("logs", help="show the log summary and recent events")
    logs_command.add_argument(
        "--last",
        type=int,
        default=10,
        metavar="N",
        help="show the last N events (default: 10)",
    )
    commands.add_parser("rebuild-index", help="rebuild the help center index")
    commands.add_parser("rebuildindex", help="rebuild the help center index")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the copilot CLI."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "chat":
        return run_chat()
    if args.command == "logs":
        return run_logs(last=args.last)
    if args.command in {"rebuild-index", "rebuildindex"}:
        return run_rebuild_index()

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

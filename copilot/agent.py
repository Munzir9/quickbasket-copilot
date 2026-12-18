"""LangChain 1.x support copilot agent for QuickBasket."""

from __future__ import annotations

from typing import Any

from copilot.store import Store

TOOL_NAMES: list[str] = [
    "get_order",
    "find_products",
    "check_refund",
    "issue_refund",
    "create_ticket",
]


def build_system_prompt(today: str) -> str:
    """Build the system prompt including policies, rules, date, and G5 reference line."""
    raise NotImplementedError


def make_tools(store: Store) -> list[Any]:
    """Create the 5 store-backed LangChain tools."""
    raise NotImplementedError


def build_agent(
    model: Any,
    store: Store,
    checkpointer: Any = None,
    log_path: str = "logs/copilot.jsonl",
) -> Any:
    """Build the QuickBasket support agent with tools, memory, and logging middleware."""
    raise NotImplementedError

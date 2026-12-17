"""Setup tests for S1 to S7 (offline, no real model calls)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from langchain.agents import create_agent
from langchain_core.tools import tool

from copilot.config import get_model, store_today
from tests.fakes import FakeChatModel, tool_reply


def test_S7a_data_files_load() -> None:
    """Data files exist and contain 25 orders and 20 products."""
    data_dir = Path("data")
    orders = json.loads((data_dir / "orders.json").read_text(encoding="utf-8"))
    products = json.loads((data_dir / "products.json").read_text(encoding="utf-8"))

    assert len(orders) == 25
    assert len(products) == 20


def test_S7b_fake_model_works_inside_create_agent_with_tool() -> None:
    """FakeChatModel executes a tool call inside LangChain create_agent offline."""

    @tool
    def echo_tool(text: str) -> str:
        """Echo the input text."""
        return f"echo:{text}"

    fake = FakeChatModel(
        replies=[
            tool_reply("echo_tool", {"text": "qb1001"}, call_id="call_1"),
            "Done: echo:qb1001",
        ]
    )
    agent = create_agent(model=fake, tools=[echo_tool])
    result = agent.invoke({"messages": [{"role": "user", "content": "Test tool"}]})

    assert fake.call_count == 2
    assert result["messages"][-1].content == "Done: echo:qb1001"
    assert any(
        getattr(msg, "content", "") == "echo:qb1001" for msg in result["messages"]
    )


def test_S7c_settings_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Settings are read from environment variables and missing keys fail clearly."""
    monkeypatch.setenv("STORE_TODAY", "2026-12-21")
    assert store_today() == "2026-12-21"

    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.setenv("MODEL", "groq:openai/gpt-oss-120b")
    with pytest.raises(ValueError, match="GROQ_API_KEY"):
        get_model()

    monkeypatch.setenv("GROQ_API_KEY", "test-only-placeholder")
    monkeypatch.setenv("MODEL", "")
    with pytest.raises(ValueError, match="MODEL"):
        get_model()

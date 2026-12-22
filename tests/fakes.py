"""Fake chat model for offline unit tests."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.embeddings import DeterministicFakeEmbedding, Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.runnables import Runnable, RunnableLambda
from langchain_core.vectorstores import InMemoryVectorStore
from pydantic import Field, PrivateAttr


def fake_embeddings() -> DeterministicFakeEmbedding:
    """Return deterministic offline embeddings with 64 numbers each."""
    return DeterministicFakeEmbedding(size=64)


def memory_vector_store(
    embeddings: Embeddings | None = None,
) -> InMemoryVectorStore:
    """Return an in-memory cosine vector store for offline tests."""
    return InMemoryVectorStore(embeddings or fake_embeddings())


def tool_reply(
    name: str,
    args: dict[str, Any],
    call_id: str = "call_1",
) -> AIMessage:
    """Create a scripted AIMessage requesting a single tool call."""
    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": name,
                "args": args,
                "id": call_id,
                "type": "tool_call",
            }
        ],
    )


class FakeChatModel(BaseChatModel):
    """Deterministic fake chat model that records messages and never uses the network."""

    replies: list[Any] = Field(default_factory=list)
    recorded_messages: list[list[BaseMessage]] = Field(default_factory=list)
    _index: int = PrivateAttr(default=0)
    _bound_tools: list[Any] = PrivateAttr(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "fake-chat-model"

    @property
    def call_count(self) -> int:
        """Return how many times the model has been called."""
        return len(self.recorded_messages)

    def _next_reply(self) -> Any:
        if self._index >= len(self.replies):
            raise RuntimeError("FakeChatModel ran out of scripted replies.")
        reply = self.replies[self._index]
        self._index += 1
        return reply

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        self.recorded_messages.append(list(messages))
        reply = self._next_reply()
        if isinstance(reply, AIMessage):
            ai_message = reply
        elif isinstance(reply, str):
            ai_message = AIMessage(content=reply)
        else:
            ai_message = AIMessage(content=str(reply))
        return ChatResult(generations=[ChatGeneration(message=ai_message)])

    def bind_tools(
        self,
        tools: Sequence[Any],
        *,
        tool_choice: str | None = None,
        **kwargs: Any,
    ) -> FakeChatModel:
        """Record bound tools and return self so create_agent shares state."""
        self._bound_tools = list(tools)
        return self

    def with_structured_output(
        self,
        schema: Any,
        **kwargs: Any,
    ) -> Runnable[Any, Any]:
        """Return a runnable that records messages and returns scripted structured objects."""

        def _invoke_structured(prompt_input: Any) -> Any:
            if isinstance(prompt_input, str):
                msgs: list[BaseMessage] = [HumanMessage(content=prompt_input)]
            elif isinstance(prompt_input, list):
                msgs = list(prompt_input)
            elif hasattr(prompt_input, "to_messages"):
                msgs = list(prompt_input.to_messages())
            else:
                msgs = [HumanMessage(content=str(prompt_input))]
            self.recorded_messages.append(msgs)
            return self._next_reply()

        return RunnableLambda(_invoke_structured)

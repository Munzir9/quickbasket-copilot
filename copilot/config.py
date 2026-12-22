"""Configuration and chat model factory for QuickBasket Support Copilot."""

from __future__ import annotations

import os
import sys
from typing import Any

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter


def store_today() -> str:
    """Return the configured STORE_TODAY date string (e.g. '2026-12-21')."""
    load_dotenv()
    value = os.getenv("STORE_TODAY", "2026-12-21").strip()
    return value or "2026-12-21"


def get_model() -> BaseChatModel:
    """Build and return the configured chat model with rate limiting and retries."""
    load_dotenv()

    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key:
        raise ValueError(
            "Missing GROQ_API_KEY. Set it in your .env file before running the model."
        )

    model_name = os.getenv("MODEL", "").strip()
    if not model_name:
        raise ValueError(
            "Missing MODEL. Set MODEL in your .env file (e.g. groq:openai/gpt-oss-120b)."
        )
    if ":" not in model_name:
        model_name = f"groq:{model_name}"

    rpm_raw = os.getenv("REQUESTS_PER_MINUTE", "6").strip()
    try:
        rpm = float(rpm_raw) if rpm_raw else 6.0
    except ValueError as exc:
        raise ValueError(
            f"Invalid REQUESTS_PER_MINUTE value: {rpm_raw!r}. Expected a positive number."
        ) from exc
    if rpm <= 0:
        raise ValueError("REQUESTS_PER_MINUTE must be greater than 0.")

    rate_limiter = InMemoryRateLimiter(
        requests_per_second=rpm / 60.0,
        check_every_n_seconds=0.1,
        max_bucket_size=1,
    )

    return init_chat_model(
        model_name,
        rate_limiter=rate_limiter,
        max_retries=3,
    )


def get_embeddings() -> Any:
    """Build Pinecone embeddings (implemented in Task 6)."""
    raise NotImplementedError("Task 6: implement get_embeddings")


def get_vector_client() -> Any:
    """Build the Pinecone client (implemented in Task 6)."""
    raise NotImplementedError("Task 6: implement get_vector_client")


def get_vector_store(embeddings: Any | None = None) -> Any:
    """Build the Pinecone vector store (implemented in Task 6)."""
    raise NotImplementedError("Task 6: implement get_vector_store")


def rag_check() -> Any:
    """Check Pinecone settings offline-safely (implemented in Task 6)."""
    raise NotImplementedError("Task 6: implement rag_check")


def main() -> int:
    """Make one real call to the configured model and print its reply."""
    try:
        model = get_model()
        response = model.invoke("Say hello in one short sentence.")
        print(response.content)
        return 0
    except Exception as exc:  # noqa: BLE001
        short_msg = str(exc).splitlines()[0] if str(exc) else type(exc).__name__
        print(f"Error: {short_msg}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

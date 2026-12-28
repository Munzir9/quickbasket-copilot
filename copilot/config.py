"""Configuration and chat model factory for QuickBasket Support Copilot."""

from __future__ import annotations

import os
from pathlib import Path
import sys
from typing import Any

from dotenv import load_dotenv
from langchain.chat_models import init_chat_model
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.rate_limiters import InMemoryRateLimiter

Pinecone: Any = None
PineconeEmbeddings: Any = None
PineconeVectorStore: Any = None
_DOTENV_LOADED = False


def _load_settings() -> None:
    global _DOTENV_LOADED
    if not _DOTENV_LOADED:
        load_dotenv()
        _DOTENV_LOADED = True


def store_today() -> str:
    """Return the configured STORE_TODAY date string (e.g. '2026-12-21')."""
    load_dotenv()
    value = os.getenv("STORE_TODAY", "2026-12-21").strip()
    return value or "2026-12-21"


def _setting(name: str, default: str = "") -> str:
    _load_settings()
    return os.getenv(name, default).strip()


def _missing_pinecone_key_message() -> str:
    return "Missing PINECONE_API_KEY. Set it in your .env file before using Pinecone."


def _require_pinecone_key() -> str:
    api_key = _setting("PINECONE_API_KEY")
    if not api_key:
        raise ValueError(_missing_pinecone_key_message())
    return api_key


def _pinecone_client_class() -> Any:
    global Pinecone
    if Pinecone is None:
        from pinecone import Pinecone as _Pinecone

        Pinecone = _Pinecone
    return Pinecone


def _pinecone_embeddings_class() -> Any:
    global PineconeEmbeddings
    if PineconeEmbeddings is None:
        from langchain_pinecone import PineconeEmbeddings as _PineconeEmbeddings

        PineconeEmbeddings = _PineconeEmbeddings
    return PineconeEmbeddings


def _pinecone_vector_store_class() -> Any:
    global PineconeVectorStore
    if PineconeVectorStore is None:
        from langchain_pinecone import PineconeVectorStore as _PineconeVectorStore

        PineconeVectorStore = _PineconeVectorStore
    return PineconeVectorStore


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


def get_index_name() -> str:
    """Return the Pinecone index name from settings."""
    return _setting("PINECONE_INDEX", "quickbasket-help")


def get_embedding_model_name() -> str:
    """Return the embedding model name from settings."""
    return _setting("EMBEDDING_MODEL", "multilingual-e5-large")


def get_embedding_dim() -> int:
    """Return the embedding dimension from settings."""
    raw = _setting("EMBEDDING_DIM", "1024")
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(
            f"Invalid EMBEDDING_DIM value: {raw!r}. Expected a whole number."
        ) from exc
    if value <= 0:
        raise ValueError("EMBEDDING_DIM must be greater than 0.")
    return value


def get_min_score() -> float:
    """Return the minimum search score from settings."""
    raw = _setting("MIN_SCORE", "0.8")
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(
            f"Invalid MIN_SCORE value: {raw!r}. Expected a number."
        ) from exc
    return value


def is_vercel() -> bool:
    """Return True when running on Vercel (read-only app filesystem)."""
    return bool(_setting("VERCEL"))


def writable_runtime_path(path: str | Path) -> str:
    """Return a writable path: /tmp on Vercel, unchanged locally."""
    text = str(path)
    if not is_vercel():
        return text
    candidate = Path(text)
    tmp_root = Path("/tmp")
    in_tmp = text == "/tmp" or text.startswith("/tmp/") or (
        candidate.is_absolute() and (candidate == tmp_root or tmp_root in candidate.parents)
    )
    if in_tmp:
        return text
    return str(tmp_root / "quickbasket" / candidate.name)


def get_db_path() -> str:
    """Return the SQLite database path from settings (/tmp on Vercel)."""
    return writable_runtime_path(_setting("DB_PATH", "db/quickbasket.db"))


def get_log_path() -> str:
    """Return the JSON Lines log path from settings (/tmp on Vercel)."""
    return writable_runtime_path(_setting("LOG_PATH", "logs/copilot.jsonl"))


def get_frontend_origin() -> str:
    """Return the allowed frontend origin from settings."""
    return _setting("FRONTEND_ORIGIN", "http://localhost:3000")


def get_max_messages_per_10_min() -> int:
    """Return the per-customer message limit from settings."""
    raw = _setting("MAX_MESSAGES_PER_10_MIN", "20")
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(
            f"Invalid MAX_MESSAGES_PER_10_MIN value: {raw!r}. Expected a whole number."
        ) from exc
    if value <= 0:
        raise ValueError("MAX_MESSAGES_PER_10_MIN must be greater than 0.")
    return value


def get_embeddings() -> Any:
    """Build the Pinecone embedding model from settings."""
    api_key = _require_pinecone_key()
    embeddings_cls = _pinecone_embeddings_class()
    return embeddings_cls(
        model=get_embedding_model_name(),
        dimension=get_embedding_dim(),
        pinecone_api_key=api_key,
    )


def get_vector_client() -> Any:
    """Build the Pinecone control-plane client (no index creation)."""
    api_key = _require_pinecone_key()
    client_cls = _pinecone_client_class()
    return client_cls(api_key=api_key)


def get_vector_store(embeddings: Any | None = None) -> Any:
    """Return a PineconeVectorStore for the configured index."""
    api_key = _require_pinecone_key()
    store_cls = _pinecone_vector_store_class()
    return store_cls(
        index_name=get_index_name(),
        embedding=embeddings or get_embeddings(),
        pinecone_api_key=api_key,
    )


def ensure_index_exists() -> str:
    """Create the configured Pinecone index if missing and wait until ready."""
    import time

    from pinecone import ServerlessSpec

    client = get_vector_client()
    index_name = get_index_name()
    names = [index.name for index in client.list_indexes()]
    if index_name in names:
        return index_name

    client.create_index(
        name=index_name,
        dimension=get_embedding_dim(),
        metric="cosine",
        spec=ServerlessSpec(cloud="aws", region="us-east-1"),
    )

    # Wait until ready before storing chunks (real Pinecone only).
    for _ in range(60):
        desc = client.describe_index(index_name)
        status = getattr(desc, "status", None)
        ready = False
        state = ""
        if isinstance(status, dict):
            ready = bool(status.get("ready"))
            state = str(status.get("state", "")).lower()
        else:
            ready = bool(getattr(status, "ready", False))
            state = str(getattr(status, "state", "")).lower()
        if ready or state == "ready":
            return index_name
        time.sleep(2)

    raise TimeoutError(f"Pinecone index '{index_name}' was created but is not ready yet.")


def rag_check() -> int:
    """List indexes and verify embeddings without creating or changing anything."""
    client = get_vector_client()
    names = [index.name for index in client.list_indexes()]
    print(f"Indexes: {', '.join(names) if names else '(none)'}")

    embeddings = get_embeddings()
    vector = embeddings.embed_query("QuickBasket help check")
    print(f"Embedding length: {len(vector)}")
    print("Pinecone OK")
    return 0


def main() -> int:
    """Run the Phase 1 model check, or `rag` for the Pinecone check."""
    command = sys.argv[1].strip().lower() if len(sys.argv) > 1 else ""
    try:
        if command == "rag":
            return rag_check()
        if command:
            raise ValueError("Unknown command. Use `rag` or run with no command.")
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

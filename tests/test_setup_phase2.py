"""Offline Phase 2 setup tests: no real model, Pinecone, .env or network."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from langchain_core.documents import Document

from copilot import config
from tests.fakes import fake_embeddings, memory_vector_store


def test_PH2_S1_memory_store_finds_exact_chunk_first() -> None:
    """The exact stored chunk is first with score ~1; unrelated text scores lower."""
    embeddings = fake_embeddings()
    store = memory_vector_store(embeddings)
    exact = "Refund policy: items can be returned within 14 days."
    unrelated = "Delivery areas: Karachi only."
    store.add_documents(
        [
            Document(page_content=exact, metadata={"file": "07-refund-policy.md"}),
            Document(page_content=unrelated, metadata={"file": "02-delivery.md"}),
        ]
    )

    results = store.similarity_search_with_score(exact, k=2)

    assert results[0][0].page_content == exact
    assert results[0][1] >= 0.99
    assert results[1][0].page_content == unrelated
    assert results[1][1] < results[0][1]


def test_PH2_S2_settings_read_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """New settings come from env via config; no old Qdrant/Google settings remain."""
    monkeypatch.setenv("PINECONE_INDEX", "test-help")
    monkeypatch.setenv("EMBEDDING_MODEL", "multilingual-e5-large")
    monkeypatch.setenv("EMBEDDING_DIM", "1024")
    monkeypatch.setenv("MIN_SCORE", "0.75")
    monkeypatch.setenv("PINECONE_API_KEY", "test-only-placeholder")
    monkeypatch.setenv("QDRANT_COLLECTION", "must-not-be-used")

    example = Path(".env.example").read_text(encoding="utf-8")
    old_settings = [
        line.strip()
        for line in example.splitlines()
        if line.lstrip().startswith(("QDRANT_", "GOOGLE_API_KEY"))
    ]
    assert old_settings == []

    seen: dict[str, dict[str, Any]] = {}

    class SpyEmbeddings:
        def __init__(self, **kwargs: Any) -> None:
            seen["embeddings"] = kwargs

    class SpyPinecone:
        def __init__(self, **kwargs: Any) -> None:
            seen["client"] = kwargs

    class SpyStore:
        def __init__(self, **kwargs: Any) -> None:
            seen["store"] = kwargs

    monkeypatch.setattr(config, "PineconeEmbeddings", SpyEmbeddings, raising=False)
    monkeypatch.setattr(config, "Pinecone", SpyPinecone, raising=False)
    monkeypatch.setattr(config, "PineconeVectorStore", SpyStore, raising=False)

    # These config calls are the stubs; Task 6 will make the assertions pass.
    embeddings = config.get_embeddings()
    config.get_vector_client()
    config.get_vector_store(embeddings)

    assert seen["embeddings"]["model"] == "multilingual-e5-large"
    assert seen["embeddings"]["dimension"] == 1024
    assert seen["store"]["index_name"] == "test-help"
    assert float(os.environ["MIN_SCORE"]) == 0.75


def test_PH2_S3_missing_key_fails_fast_without_embeddings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Missing key gives one short message and never creates PineconeEmbeddings."""
    monkeypatch.delenv("PINECONE_API_KEY", raising=False)

    def forbidden(*args: object, **kwargs: object) -> object:
        raise AssertionError("Tests must not create embeddings or call Pinecone")

    monkeypatch.setattr(config, "PineconeEmbeddings", forbidden, raising=False)
    monkeypatch.setattr(config, "Pinecone", forbidden, raising=False)

    with pytest.raises((ValueError, SystemExit)) as exc_info:
        config.rag_check()

    exc = exc_info.value
    message = str(exc.code) if isinstance(exc, SystemExit) else str(exc)
    assert "PINECONE_API_KEY" in message
    assert "test-only-placeholder" not in message
    assert "\n" not in message
    assert len(message) < 200

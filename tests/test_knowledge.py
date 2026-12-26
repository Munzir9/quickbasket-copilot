"""Offline tests for Feature 4: help center knowledge base (K1-K8)."""

from __future__ import annotations

from typing import Any

from langchain_core.documents import Document

from copilot.knowledge import HelpSearch, build_index, load_help_pages, split_pages
from tests.fakes import fake_embeddings, memory_vector_store


class _FixedScoreStore:
    """Scripted fake store returning chosen (Document, score) pairs."""

    def __init__(self, results: list[tuple[Document, float]]) -> None:
        self._results = results
        self.queries: list[str] = []

    def similarity_search_with_score(
        self, query: str, k: int = 4, **kwargs: Any
    ) -> list[tuple[Document, float]]:
        self.queries.append(query)
        return self._results[:k]


class _BrokenStore:
    """Fake store that fails on search."""

    def similarity_search_with_score(self, query: str, k: int = 4, **kwargs: Any) -> Any:
        raise RuntimeError("PINECONE_API_KEY=secret should not leak")


def _make_doc(text: str, *, file: str = "01-about-quickbasket.md", title: str = "About", heading: str = "Section") -> Document:
    return Document(
        page_content=text,
        metadata={"file": file, "title": title, "heading": heading, "source": f"{title} › {heading}"},
    )


def test_K1_loads_help_pages_metadata() -> None:
    pages = load_help_pages("data/help")

    assert len(pages) == 20
    by_file = {page.metadata["file"]: page for page in pages}
    assert set(by_file) == {
        "01-about-quickbasket.md",
        "02-delivery-areas.md",
        "03-delivery-times-and-fees.md",
        "04-order-status.md",
        "05-cancel-or-change-an-order.md",
        "06-payment-methods.md",
        "07-refund-policy.md",
        "08-refund-time-limits.md",
        "09-fresh-food-quality.md",
        "10-damaged-or-missing-items.md",
        "11-electronics-warranty.md",
        "12-kettle-care.md",
        "13-substitutions.md",
        "14-account-and-login.md",
        "15-promo-codes.md",
        "16-support-hours-and-contact.md",
        "17-privacy.md",
        "18-office-and-bulk-orders.md",
        "19-aam-sawalat.md",
        "20-customer-reviews.md",
    }
    assert by_file["07-refund-policy.md"].metadata["title"] == "Refund policy"
    assert by_file["01-about-quickbasket.md"].metadata["title"] == "About QuickBasket"
    assert by_file["03-delivery-times-and-fees.md"].metadata["title"] == "Delivery times and fees"
    assert by_file["20-customer-reviews.md"].metadata["title"] == "Customer reviews"
    # K1: reads only the given folder (loaded docs come from data/help only)
    assert all(page.metadata["file"].endswith(".md") for page in pages)


def test_K2_split_pages_headings_and_source() -> None:
    pages = load_help_pages("data/help")
    chunks = split_pages(pages, max_chars=800)

    refund_chunks = [c for c in chunks if c.metadata["file"] == "07-refund-policy.md"]
    headings = [c.metadata["heading"] for c in refund_chunks]
    assert "Who can get a refund" in headings
    assert "Reasons we accept" in headings
    assert "How refunds are approved" in headings
    assert "How refunds are paid" in headings
    for chunk in refund_chunks:
        assert chunk.metadata["title"] == "Refund policy"
        assert chunk.metadata["source"] == f"Refund policy › {chunk.metadata['heading']}"
        assert chunk.metadata["file"] == "07-refund-policy.md"


def test_K2_split_pages_800_799_801_boundaries() -> None:
    base_meta = {"file": "test.md", "title": "Test page"}

    def page_with_body(body: str) -> Document:
        return Document(page_content=f"# Test page\n\n## Section\n{body}", metadata=base_meta.copy())

    chunks_799 = split_pages([page_with_body("a" * 799)], max_chars=800)
    assert len(chunks_799) == 1
    assert len(chunks_799[0].page_content) == 799

    chunks_800 = split_pages([page_with_body("b" * 800)], max_chars=800)
    assert len(chunks_800) == 1
    assert len(chunks_800[0].page_content) == 800

    chunks_801 = split_pages([page_with_body("c" * 801)], max_chars=800)
    assert len(chunks_801) == 2
    assert all(len(c.page_content) <= 800 for c in chunks_801)
    assert all(len(c.page_content) > 0 for c in chunks_801)
    # small overlap: the end of first and start of second should share some chars
    overlap = 0
    for size in range(min(len(chunks_801[0].page_content), len(chunks_801[1].page_content)), 0, -1):
        if chunks_801[0].page_content.endswith(chunks_801[1].page_content[:size]):
            overlap = size
            break
    assert 50 <= overlap <= 200


def test_K3_same_embeddings_and_exact_match_ranks_first() -> None:
    embeddings = fake_embeddings()
    store = memory_vector_store(embeddings)

    pages = load_help_pages("data/help")
    build_index(store, folder="data/help")

    # same embeddings object is used by the store (index/search same model path)
    assert store.embeddings is embeddings

    target = "Only delivered orders can get a refund, one item line at a time. Each item line can be refunded only once."
    search = HelpSearch(store, min_score=0.0)
    result = search.search(target)

    assert result["found"] is True
    assert result["results"]
    assert target in result["results"][0]["text"]
    assert result["results"][0]["file"] == "07-refund-policy.md"


def test_K5_build_index_idempotent_no_duplicates() -> None:
    store = memory_vector_store(fake_embeddings())

    first = build_index(store, folder="data/help")
    assert first["pages"] == 20
    assert isinstance(first["chunks"], int)
    assert first["chunks"] > 0

    second = build_index(store, folder="data/help")
    assert second == first

    # no duplicates: stored vectors/chunks count stays the same as chunk count
    # InMemoryVectorStore keeps items in .store
    stored = len(getattr(store, "store", {}))
    assert stored == first["chunks"]


def test_K6_search_returns_top3_best_first() -> None:
    docs = [
        _make_doc("alpha text", file="a.md", heading="A"),
        _make_doc("bravo text", file="b.md", heading="B"),
        _make_doc("charlie text", file="c.md", heading="C"),
        _make_doc("delta text", file="d.md", heading="D"),
    ]
    # Return 4 results with descending scores; search should keep top 3 best-first.
    store = _FixedScoreStore([
        (docs[0], 0.95),
        (docs[1], 0.90),
        (docs[2], 0.85),
        (docs[3], 0.80),
    ])
    search = HelpSearch(store, min_score=0.6)
    result = search.search("anything")

    assert result["found"] is True
    assert result["error"] is None
    assert len(result["results"]) == 3
    scores = [r["score"] for r in result["results"]]
    assert scores == [0.95, 0.90, 0.85]
    assert scores == sorted(scores, reverse=True)
    for item in result["results"]:
        assert set(item.keys()) == {"text", "source", "file", "score"}
        assert isinstance(item["text"], str)
        assert isinstance(item["source"], str)
        assert isinstance(item["file"], str)
        assert isinstance(item["score"], float)


def test_K7_low_score_is_not_found() -> None:
    doc = _make_doc("weak match", file="01-about-quickbasket.md", title="About QuickBasket", heading="Who we are")

    # exactly at cutoff => FOUND (depends only on best score)
    at_cutoff = HelpSearch(_FixedScoreStore([(doc, 0.6)]), min_score=0.6)
    r_at = at_cutoff.search("q")
    assert r_at["found"] is True
    assert len(r_at["results"]) == 1
    assert r_at["error"] is None

    # just below cutoff => NOT FOUND
    below = HelpSearch(_FixedScoreStore([(doc, 0.599)]), min_score=0.6)
    r_below = below.search("q")
    assert r_below["found"] is False
    assert r_below["results"] == []
    assert r_below["error"] is None

    # just above cutoff => FOUND
    above = HelpSearch(_FixedScoreStore([(doc, 0.601)]), min_score=0.6)
    r_above = above.search("q")
    assert r_above["found"] is True
    assert len(r_above["results"]) == 1
    assert r_above["error"] is None


def test_K8_vector_store_failure_returns_clear_error() -> None:
    search = HelpSearch(_BrokenStore(), min_score=0.6)

    result = search.search("How much is the delivery fee?")

    assert result["found"] is False
    assert result["results"] == []
    assert isinstance(result["error"], str)
    assert result["error"].strip() != ""
    # no key / no traceback leaked
    assert "secret" not in result["error"].lower()
    assert "pinecone_api_key" not in result["error"].lower()
    assert "traceback" not in result["error"].lower()
    assert "RuntimeError" not in result["error"]

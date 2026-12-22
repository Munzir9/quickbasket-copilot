"""Help center knowledge base (Feature 4)."""

from __future__ import annotations

from typing import Any


def load_help_pages(folder: str = "data/help") -> list[Any]:
    """Load help markdown pages as Documents with file/title metadata."""
    raise NotImplementedError


def split_pages(pages: list[Any], max_chars: int = 800) -> list[Any]:
    """Split help pages into chunks with file/title/heading/source metadata."""
    raise NotImplementedError


def build_index(store: Any, folder: str = "data/help", *, namespace: str | None = None) -> dict[str, int]:
    """Build/rebuild the help index and return page/chunk counts."""
    raise NotImplementedError


class HelpSearch:
    """Search the help index with a MIN_SCORE cutoff."""

    def __init__(self, store: Any, min_score: float = 0.6) -> None:
        self.store = store
        self.min_score = min_score

    def search(self, query: str) -> dict[str, Any]:
        """Return top matching chunks or a clear not-found/error result."""
        raise NotImplementedError

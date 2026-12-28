"""Help center knowledge base (Feature 4)."""

from __future__ import annotations

from hashlib import sha1
from pathlib import Path
import re
from typing import Any

from langchain_core.documents import Document

_ROMAN_URDU_TERMS: dict[str, str] = {
    "doodh": "milk",
    "dahi": "yogurt",
    "anda": "eggs",
    "anday": "eggs",
    "sabzi": "vegetables",
    "sabziyan": "vegetables",
    "phal": "fruit",
    "kharab": "spoiled expired",
    "kharaab": "spoiled expired",
    "baasi": "expired",
    "toota": "damaged",
    "tooti": "damaged",
    "ghalat": "wrong",
    "wapas": "refund return",
    "waapas": "refund return",
    "wapsi": "refund return",
    "paise": "refund",
    "paisay": "refund",
    "taza": "fresh",
    "taaza": "fresh",
    "ketli": "kettle",
}


def _expand_roman_urdu_query(query: str) -> str | None:
    """Return an English-expanded search query when Roman-Urdu domain terms appear."""
    tokens = re.findall(r"[a-zA-Z]+", query.lower())
    added: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        mapped = _ROMAN_URDU_TERMS.get(token)
        if not mapped:
            continue
        for word in mapped.split():
            if word not in seen:
                seen.add(word)
                added.append(word)
    if not added:
        return None
    return " ".join(added)


def _extract_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback


def load_help_pages(folder: str = "data/help") -> list[Document]:
    """Load help markdown pages as Documents with file/title metadata."""
    root = Path(folder)
    pages: list[Document] = []
    for path in sorted(root.glob("*.md")):
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        title = _extract_title(text, fallback=path.stem)
        pages.append(
            Document(
                page_content=text,
                metadata={"file": path.name, "title": title},
            )
        )
    return pages


def _split_text(text: str, max_chars: int, overlap: int = 100) -> list[str]:
    """Split text into chunks of at most max_chars with overlap."""
    if max_chars <= 0:
        return [text] if text else []
    if len(text) <= max_chars:
        return [text]
    if overlap >= max_chars:
        overlap = max(0, max_chars - 1)

    chunks: list[str] = []
    start = 0
    while start < len(text):
        end = min(start + max_chars, len(text))
        chunk = text[start:end]
        if chunk:
            chunks.append(chunk)
        if end >= len(text):
            break
        start = end - overlap
        if start <= (end - max_chars):
            # safety: ensure progress
            start = end
    return chunks


def _iter_sections(page_content: str) -> list[tuple[str, str]]:
    """Return (heading, body) sections from markdown content.

    A page with no '## ' headings returns a single section with heading ''
    and the body after the '# ' title (or full content if no title).
    """
    lines = page_content.splitlines()
    sections: list[tuple[str, list[str]]] = []
    current_heading: str | None = None
    current_lines: list[str] = []
    saw_h2 = False

    for line in lines:
        if line.startswith("## "):
            if saw_h2:
                sections.append((current_heading or "", current_lines))
            saw_h2 = True
            current_heading = line[3:].strip()
            current_lines = []
            continue

        if saw_h2:
            current_lines.append(line)
        else:
            # before first ## heading: keep as preamble; title line handled later
            current_lines.append(line)

    if saw_h2:
        sections.append((current_heading or "", current_lines))
        return [(heading, "\n".join(body_lines).strip()) for heading, body_lines in sections]

    # No ## headings: body is content minus the leading # title line.
    body_lines: list[str] = []
    title_seen = False
    for line in lines:
        if not title_seen and line.startswith("# "):
            title_seen = True
            continue
        body_lines.append(line)
    body = "\n".join(body_lines).strip()
    return [("", body)]


def split_pages(pages: list[Any], max_chars: int = 800) -> list[Document]:
    """Split help pages into chunks with file/title/heading/source metadata."""
    chunks: list[Document] = []
    for page in pages:
        metadata = page.metadata if isinstance(page.metadata, dict) else {}
        file_name = str(metadata.get("file", ""))
        title = str(metadata.get("title", ""))
        sections = _iter_sections(page.page_content or "")

        for heading, body in sections:
            if not body:
                continue
            source = f"{title} › {heading}" if heading else title
            for part in _split_text(body, max_chars=max_chars, overlap=100):
                if not part:
                    continue
                if len(part) > max_chars:
                    # Hard guard: never emit a chunk larger than max_chars.
                    for i in range(0, len(part), max_chars):
                        piece = part[i:i + max_chars]
                        if not piece:
                            continue
                        chunks.append(
                            Document(
                                page_content=piece,
                                metadata={
                                    "file": file_name,
                                    "title": title,
                                    "heading": heading,
                                    "source": source,
                                },
                            )
                        )
                    continue
                chunks.append(
                    Document(
                        page_content=part,
                        metadata={
                            "file": file_name,
                            "title": title,
                            "heading": heading,
                            "source": source,
                        },
                    )
                )
    return chunks


def _chunk_id(file_name: str, heading: str, chunk_index: int) -> str:
    raw = f"{file_name}|{heading}|{chunk_index}".encode("utf-8")
    return sha1(raw).hexdigest()


def _clear_store(store: Any, *, namespace: str | None = None) -> None:
    """Clear old chunks; tolerate empty/nonexistent namespace/store."""
    # Prefer explicit full delete when supported (Pinecone/InMemoryVectorStore).
    delete = getattr(store, "delete", None)
    if callable(delete):
        attempts: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        if namespace is None:
            attempts.extend([(([],), {"delete_all": True}), ((), {"delete_all": True})])
        else:
            attempts.extend(
                [
                    (([],), {"delete_all": True, "namespace": namespace}),
                    ((), {"delete_all": True, "namespace": namespace}),
                    (([],), {"delete_all": True}),
                    ((), {"delete_all": True}),
                ]
            )
        for args, kwargs in attempts:
            try:
                delete(*args, **kwargs)
                return
            except TypeError:
                continue
            except Exception:
                # Tolerate empty/nonexistent namespace or backend-specific not-found.
                return

    # Fallback for in-memory-like stores: clear internal dict if present.
    internal = getattr(store, "store", None)
    if isinstance(internal, dict):
        internal.clear()


def build_index(store: Any, folder: str = "data/help", *, namespace: str | None = None) -> dict[str, int]:
    """Build/rebuild the help index and return page/chunk counts."""
    pages = load_help_pages(folder)
    chunks = split_pages(pages, max_chars=800)

    _clear_store(store, namespace=namespace)

    ids = [
        _chunk_id(
            str(chunk.metadata.get("file", "")),
            str(chunk.metadata.get("heading", "")),
            index,
        )
        for index, chunk in enumerate(chunks)
    ]

    if chunks:
        add_documents = getattr(store, "add_documents", None)
        if not callable(add_documents):
            raise TypeError("Vector store does not support add_documents")
        try:
            if namespace is None:
                add_documents(documents=chunks, ids=ids)
            else:
                add_documents(documents=chunks, ids=ids, namespace=namespace)
        except TypeError:
            # Some stores don't accept namespace.
            add_documents(documents=chunks, ids=ids)

    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    """Search the help index with a MIN_SCORE cutoff."""

    def __init__(self, store: Any, min_score: float = 0.6) -> None:
        self.store = store
        self.min_score = min_score

    def search(self, query: str) -> dict[str, Any]:
        """Return top matching chunks or a clear not-found/error result."""
        try:
            results = list(self.store.similarity_search_with_score(query, k=3) or [])
            expanded = _expand_roman_urdu_query(query)
            if expanded:
                results.extend(self.store.similarity_search_with_score(expanded, k=3) or [])
        except Exception as exc:
            message = str(exc).strip() or "Help center search failed."
            lowered = message.lower()
            if "traceback" in lowered or "pinecone_api_key" in lowered or "secret" in lowered:
                message = "Help center is not available right now."
            # Keep error short and safe (no traceback/key).
            message = message.splitlines()[0].strip()
            if len(message) > 160:
                message = "Help center is not available right now."
            return {"found": False, "results": [], "error": message}

        by_key: dict[tuple[str, str, str], dict[str, Any]] = {}
        for item in results:
            if not isinstance(item, (tuple, list)) or len(item) != 2:
                continue
            doc, score = item
            if not isinstance(doc, Document):
                continue
            try:
                score_value = float(score)
            except Exception:
                continue
            metadata = doc.metadata if isinstance(doc.metadata, dict) else {}
            file_name = str(metadata.get("file", ""))
            source = str(metadata.get("source", ""))
            key = (file_name, source, doc.page_content)
            existing = by_key.get(key)
            if existing is None or score_value > existing["score"]:
                by_key[key] = {
                    "text": doc.page_content,
                    "source": source,
                    "file": file_name,
                    "score": score_value,
                }

        normalized = list(by_key.values())

        normalized.sort(key=lambda row: row["score"], reverse=True)
        top = normalized[:3]
        if not top:
            return {"found": False, "results": [], "error": None}

        best_score = top[0]["score"]
        if best_score < self.min_score:
            return {"found": False, "results": [], "error": None}

        return {"found": True, "results": top, "error": None}

"""Offline tests for Feature 7: Customer web chat (W1-W10)."""

from __future__ import annotations

import re
from pathlib import Path

from fastapi.testclient import TestClient

from copilot.api import create_app
from copilot.knowledge import HelpSearch
from copilot.store import Store
from copilot.tickets import TicketDesk
from tests.fakes import FakeChatModel, fake_embeddings, memory_vector_store

WEB_DIR = Path(__file__).resolve().parent.parent / "web"


def _make_client(tmp_path: Path, replies: list[str] | None = None) -> TestClient:
    log_path = str(tmp_path / "copilot.jsonl")
    store = Store(data_dir="data", today="2026-12-21")
    desk = TicketDesk(db_path=tmp_path / "quickbasket.db", log_path=log_path)
    search = HelpSearch(memory_vector_store(fake_embeddings()), min_score=0.6)
    app = create_app(
        model=FakeChatModel(replies=replies or ["Hello from QuickBasket."]),
        store=store,
        desk=desk,
        search=search,
        log_path=log_path,
        frontend_origin="http://localhost:3000",
    )
    return TestClient(app)


def test_W8_web_root_and_assets_served_with_no_secrets(tmp_path: Path) -> None:
    """GET / and /web/* serve the plain HTML/CSS/JS page with zero keys or secrets (W8-a, PH2-4)."""
    client = _make_client(tmp_path)

    root = client.get("/")
    assert root.status_code == 200
    assert "text/html" in root.headers.get("content-type", "")
    assert "QuickBasket" in root.text

    css = client.get("/web/styles.css")
    assert css.status_code == 200

    js = client.get("/web/app.js")
    assert js.status_code == 200

    assert WEB_DIR.is_dir(), "web/ folder must exist"
    files = [p for p in WEB_DIR.rglob("*") if p.is_file()]
    assert files, "web/ must contain frontend files"
    forbidden_patterns = (
        "AIza",
        "GROQ_API_KEY",
        "PINECONE_API_KEY",
        "gsk_",
        "pcsk_",
    )
    for path in files:
        content = path.read_text(encoding="utf-8")
        for forbidden in forbidden_patterns:
            assert forbidden not in content, f"Forbidden secret pattern {forbidden!r} in {path.name}"


def test_W8_web_uses_safe_text_rendering_and_relative_api(tmp_path: Path) -> None:
    """Frontend uses textContent (never innerHTML) and calls only /api/* endpoints (W8-a, W9-a)."""
    client = _make_client(tmp_path)
    assert client.get("/").status_code == 200

    js = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    assert "innerHTML" not in js
    assert "outerHTML" not in js
    assert "insertAdjacentHTML" not in js
    assert "textContent" in js
    assert "/api/login" in js
    assert "/api/chat" in js
    assert "/api/tickets" in js
    assert "/api/logout" in js
    assert not re.search(r"https?://(?!localhost)", js)

    html = (WEB_DIR / "index.html").read_text(encoding="utf-8")
    assert 'name="viewport"' in html
    assert "Talk to a person" in html
    assert "My tickets" in html
    assert "New chat" in html
    assert "Log out" in html
    assert "typing" in html.lower() or "typing" in js.lower()


def test_W6_talk_to_a_person_uses_chat_endpoint(tmp_path: Path) -> None:
    """Clicking 'Talk to a person' sends a handover message to POST /api/chat (W6-a, W4-a)."""
    client = _make_client(tmp_path)
    login = client.post("/api/login", json={"customer_id": "C-101", "last4": "4567"})
    assert login.status_code == 200
    token = login.json()["token"]

    res = client.post(
        "/api/chat",
        headers={"Authorization": f"Bearer {token}"},
        json={"chat_id": "web-chat-1", "message": "Talk to a person"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ticket"] == {"ticket_id": "T-0001", "status": "open"}
    assert "T-0001" in body["reply"]
    assert "Our team replies within 24 hours." in body["reply"]

"""FastAPI backend for the QuickBasket customer assistant (Feature 5)."""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from copilot.config import (
    get_db_path,
    get_frontend_origin,
    get_log_path,
    get_max_messages_per_10_min,
)
from copilot.customer_agent import (
    build_customer_agent,
    chat_once,
    check_login,
    load_customers,
    ticket_closing,
)
from copilot.logs import log_event
from copilot.safety import mask_pii
from copilot.store import Store
from copilot.tickets import TicketDesk, detect_handover

_LOGIN_ERROR = "Wrong customer ID or digits."
_SUPPORT_CONTACT = "QuickBasket support (9:00 AM–11:00 PM daily)."
_HANDOVER_ERROR_REPLY = (
    "Sorry, I could not open a support ticket right now. No ticket was created. "
    "Please contact " + _SUPPORT_CONTACT
)
_CHAT_ERROR_REPLY = (
    "Sorry, something went wrong while answering that. "
    "Please try again or contact " + _SUPPORT_CONTACT
)
_CHAT_RATE_LIMIT_ERROR = (
    "You have sent too many messages. Please wait a few minutes before sending another."
)
_LOGIN_LOCK_ERROR = (
    "Too many wrong login attempts. Please wait 10 minutes and try again."
)
_WINDOW_SECONDS = 600.0


class LoginRequest(BaseModel):
    customer_id: str
    last4: str


class ChatRequest(BaseModel):
    chat_id: str
    message: str


def _normalize_origin(origin: str | None) -> str | None:
    if origin is None:
        return None
    cleaned = origin.strip()
    return cleaned or None


def _bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer":
        return None
    token = token.strip()
    return token or None


def _safe_error_text(exc: Exception) -> str:
    text = str(exc).splitlines()[0].strip()
    lowered = text.lower()
    if any(needle in lowered for needle in ("traceback", "api_key", "secret", "password", "token")):
        return "Internal operation failed."
    return mask_pii(text)[:500]


def create_app(
    model: Any = None,
    store: Any = None,
    desk: Any = None,
    search: Any = None,
    customers: dict[str, dict[str, Any]] | None = None,
    log_path: str | None = None,
    frontend_origin: str | None = None,
    max_messages: int | None = None,
    clock: Callable[[], float] | None = None,
) -> Any:
    """Create the FastAPI app. Injected deps are used as-is; defaults come from settings."""
    if log_path is None:
        log_path = get_log_path()

    resolved_origin = _normalize_origin(frontend_origin)
    if resolved_origin is None:
        resolved_origin = _normalize_origin(get_frontend_origin())

    resolved_max_messages = (
        max_messages if max_messages is not None else get_max_messages_per_10_min()
    )
    resolved_clock = clock if clock is not None else time.monotonic

    resolved_customers = customers if customers is not None else load_customers()
    resolved_store = store if store is not None else Store()
    if desk is not None:
        resolved_desk = desk
    else:
        resolved_desk = TicketDesk(db_path=get_db_path(), log_path=log_path)
        resolved_desk.triage_model = model

    if search is None:
        from copilot.config import get_embeddings, get_min_score, get_vector_store
        from copilot.knowledge import HelpSearch

        search = HelpSearch(get_vector_store(get_embeddings()), min_score=get_min_score())
    resolved_search = search

    if model is None:
        from copilot.config import get_model

        model = get_model()

    agent = build_customer_agent(
        model=model,
        store=resolved_store,
        desk=resolved_desk,
        search=resolved_search,
        customers=resolved_customers,
        log_path=log_path,
    )

    app = FastAPI(title="QuickBasket Customer Assistant")
    if resolved_origin is not None:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[resolved_origin],
            allow_credentials=False,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )

    sessions: dict[str, str] = {}
    chat_windows: dict[str, list[float]] = {}
    login_failures: dict[str, list[float]] = {}
    login_locks: dict[str, float] = {}

    def require_customer(authorization: str | None = Header(default=None)) -> str:
        token = _bearer_token(authorization)
        if token is None or token not in sessions:
            raise HTTPException(status_code=401, detail="Not authenticated")
        return sessions[token]

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/login")
    def login(body: LoginRequest) -> dict[str, str]:
        customer_id = str(body.customer_id)
        last4 = str(body.last4)
        now = resolved_clock()

        unlock_at = login_locks.get(customer_id)
        if unlock_at is not None:
            if now < unlock_at:
                log_event(
                    log_path,
                    "rate_limited",
                    level="WARNING",
                    customer_id=customer_id,
                )
                raise HTTPException(status_code=429, detail=_LOGIN_LOCK_ERROR)
            login_locks.pop(customer_id, None)

        if not check_login(resolved_customers, customer_id, last4):
            log_event(
                log_path,
                "login",
                level="WARNING",
                customer_id=customer_id,
                ok=False,
            )
            failures = [
                ts for ts in login_failures.get(customer_id, []) if now - ts < _WINDOW_SECONDS
            ]
            failures.append(now)
            if len(failures) >= 5:
                login_failures.pop(customer_id, None)
                login_locks[customer_id] = now + _WINDOW_SECONDS
                log_event(
                    log_path,
                    "rate_limited",
                    level="WARNING",
                    customer_id=customer_id,
                )
                raise HTTPException(status_code=429, detail=_LOGIN_LOCK_ERROR)
            login_failures[customer_id] = failures
            raise HTTPException(status_code=401, detail=_LOGIN_ERROR)

        login_failures.pop(customer_id, None)
        login_locks.pop(customer_id, None)
        token = secrets.token_urlsafe(32)
        sessions[token] = customer_id
        customer = resolved_customers[customer_id]
        log_event(
            log_path,
            "login",
            level="INFO",
            customer_id=customer_id,
            ok=True,
        )
        return {
            "token": token,
            "customer_id": customer_id,
            "name": str(customer["name"]),
        }

    @app.post("/api/logout")
    def logout(customer_id: str = Depends(require_customer), authorization: str | None = Header(default=None)) -> dict[str, bool]:
        token = _bearer_token(authorization)
        if token is not None:
            sessions.pop(token, None)
        return {"ok": True}

    @app.post("/api/chat")
    def chat(body: ChatRequest, customer_id: str = Depends(require_customer)) -> dict[str, Any]:
        now = resolved_clock()
        recent = [ts for ts in chat_windows.get(customer_id, []) if now - ts < _WINDOW_SECONDS]
        if len(recent) >= resolved_max_messages:
            chat_windows[customer_id] = recent
            log_event(
                log_path,
                "rate_limited",
                level="WARNING",
                customer_id=customer_id,
                thread_id=f"{customer_id}:{body.chat_id}",
            )
            raise HTTPException(status_code=429, detail=_CHAT_RATE_LIMIT_ERROR)
        recent.append(now)
        chat_windows[customer_id] = recent

        reason = detect_handover(body.message)
        if reason is not None:
            try:
                created = resolved_desk.create(
                    customer_id,
                    reason,
                    body.message.strip()[:200],
                    chat_summary=body.message,
                )
                if not created.get("ok"):
                    raise RuntimeError(str(created.get("error", "ticket creation refused")))
                ticket = {"ticket_id": created["ticket_id"], "status": created["status"]}
                return {
                    "chat_id": body.chat_id,
                    "reply": f"I have opened a support ticket for you.\n{ticket_closing(ticket)}",
                    "sources": [],
                    "ticket": ticket,
                }
            except Exception as exc:
                log_event(
                    log_path,
                    "error",
                    level="ERROR",
                    where="handover",
                    reason=reason,
                    customer_id=customer_id,
                    thread_id=f"{customer_id}:{body.chat_id}",
                    error=_safe_error_text(exc),
                )
                return {
                    "chat_id": body.chat_id,
                    "reply": _HANDOVER_ERROR_REPLY,
                    "sources": [],
                    "ticket": None,
                }

        try:
            result = chat_once(agent, customer_id, body.chat_id, body.message)
        except Exception as exc:
            log_event(
                log_path,
                "error",
                level="ERROR",
                where="chat_once",
                customer_id=customer_id,
                thread_id=f"{customer_id}:{body.chat_id}",
                error=_safe_error_text(exc),
            )
            return {
                "chat_id": body.chat_id,
                "reply": _CHAT_ERROR_REPLY,
                "sources": [],
                "ticket": None,
            }

        reply = result.get("reply") if isinstance(result, dict) else None
        sources = result.get("sources") if isinstance(result, dict) else None
        ticket = result.get("ticket") if isinstance(result, dict) else None
        return {
            "chat_id": body.chat_id,
            "reply": reply if isinstance(reply, str) else "",
            "sources": [s for s in sources if isinstance(s, str)] if isinstance(sources, list) else [],
            "ticket": ticket if isinstance(ticket, dict) or ticket is None else None,
        }

    @app.get("/api/tickets")
    def tickets(customer_id: str = Depends(require_customer)) -> dict[str, Any]:
        return {"tickets": resolved_desk.for_customer(customer_id)}

    web_dir = Path(__file__).resolve().parent.parent / "web"
    if web_dir.is_dir():
        app.mount("/web", StaticFiles(directory=str(web_dir)), name="web")

        @app.get("/")
        def web_index() -> FileResponse:
            return FileResponse(web_dir / "index.html")

    return app

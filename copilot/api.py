"""FastAPI backend for the QuickBasket customer assistant (Feature 5)."""

from __future__ import annotations

import secrets
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from copilot.config import get_frontend_origin
from copilot.customer_agent import (
    build_customer_agent,
    chat_once,
    check_login,
    load_customers,
)
from copilot.logs import log_event
from copilot.safety import mask_pii
from copilot.store import Store

_LOGIN_ERROR = "Wrong customer ID or digits."
_TICKET_UNAVAILABLE = "Ticket desk is not available yet."
_SUPPORT_CONTACT = "QuickBasket support (9:00 AM–11:00 PM daily)."
_HANDOVER_REPLY = (
    "I can't create a support ticket right now because the ticket desk is not available yet. "
    "No ticket was created. Please contact " + _SUPPORT_CONTACT
)
_CHAT_ERROR_REPLY = (
    "Sorry, something went wrong while answering that. "
    "Please try again or contact " + _SUPPORT_CONTACT
)

_ASKED_FOR_HUMAN = (
    "talk to a person",
    "talk to human",
    "real person",
    "real human",
    "human agent",
    "customer support",
    "support agent",
    "speak to someone",
    "speak to a person",
    "talk to someone",
    "agent se baat",
    "insan se baat",
    "banday se baat",
    "bande se baat",
)
_SAFETY_HANDOVER = (
    "electric shock",
    "gave me a shock",
    "sparks",
    "spark",
    "smoke",
    "smoking",
    "fire",
    "burning",
    "injury",
    "injured",
    "hurt me",
    "unsafe",
    "dangerous",
)
_LEGAL_HANDOVER = (
    "lawyer",
    "legal action",
    "sue",
    "court",
    "police report",
    "consumer court",
)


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


def _handover_reason(message: str) -> str | None:
    """Return D1 handover reason for safety/legal/asked_for_human, else None."""
    lowered = (message or "").lower()
    if any(phrase in lowered for phrase in _SAFETY_HANDOVER):
        return "safety"
    if any(phrase in lowered for phrase in _LEGAL_HANDOVER):
        return "legal"
    if any(phrase in lowered for phrase in _ASKED_FOR_HUMAN):
        return "asked_for_human"
    return None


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
    log_path: str = "logs/copilot.jsonl",
    frontend_origin: str | None = None,
    max_messages: int | None = None,
) -> Any:
    """Create the FastAPI app. Injected deps are used as-is; defaults come from settings."""
    resolved_origin = _normalize_origin(frontend_origin)
    if resolved_origin is None:
        resolved_origin = _normalize_origin(get_frontend_origin())

    resolved_customers = customers if customers is not None else load_customers()
    resolved_store = store if store is not None else Store()
    resolved_desk = desk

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
        if not check_login(resolved_customers, customer_id, last4):
            log_event(
                log_path,
                "login",
                level="WARNING",
                customer_id=customer_id,
                ok=False,
            )
            raise HTTPException(status_code=401, detail=_LOGIN_ERROR)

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
        reason = _handover_reason(body.message)
        if reason is not None:
            log_event(
                log_path,
                "error",
                level="ERROR",
                where="handover_unavailable",
                reason=reason,
                customer_id=customer_id,
                thread_id=f"{customer_id}:{body.chat_id}",
            )
            return {
                "chat_id": body.chat_id,
                "reply": _HANDOVER_REPLY,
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
        # D1 interim: Feature 6 desk not built; never return fake empty history.
        raise HTTPException(status_code=503, detail=_TICKET_UNAVAILABLE)

    return app

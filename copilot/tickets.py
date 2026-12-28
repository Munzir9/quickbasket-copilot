"""Ticket desk, handover detection and staff refund approval (Feature 6)."""

from __future__ import annotations

from datetime import datetime
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from copilot.logs import log_event
from copilot.safety import mask_pii
from copilot.store import normalize_order_id
from copilot.triage import TicketTriage, triage_message

REASONS: dict[str, str] = {
    "not_found": "normal",
    "asked_for_human": "normal",
    "refund_review": "high",
    "safety": "urgent",
    "legal": "high",
    "chat_flagged": "high",
    "tool_error": "normal",
}

STATUSES: tuple[str, ...] = (
    "open",
    "in_progress",
    "waiting_on_customer",
    "resolved",
    "closed",
)

MOVES: dict[str, tuple[str, ...]] = {
    "open": ("in_progress", "waiting_on_customer", "resolved"),
    "in_progress": ("waiting_on_customer", "resolved"),
    "waiting_on_customer": ("in_progress", "resolved"),
    "resolved": ("closed", "in_progress"),
    "closed": (),
}

_PRIORITY_RANK = {"low": 0, "normal": 1, "high": 2, "urgent": 3}
_CATEGORIES = {
    "order_status",
    "refund",
    "delivery_problem",
    "product_question",
    "complaint",
    "other",
}

_SAFETY_WORDS = (
    "fire",
    "smoke",
    "spark",
    "sparks",
    "shock",
    "burn",
    "burnt",
    "poison",
    "poisoning",
    "vomit",
    "vomiting",
    "sick",
    "hospital",
    "aag",
    "dhuan",
    "dhuaan",
    "bimar",
    "bimaar",
    "ulti",
)
_SAFETY_PHRASES = (
    "electric shock",
    "gave me a shock",
    "burning",
    "injury",
    "injured",
    "hurt me",
    "unsafe",
    "dangerous",
)
_LEGAL_WORDS = (
    "lawyer",
    "wakeel",
    "court",
    "police",
    "legal",
    "viral",
    "social media",
    "facebook",
    "tiktok",
)
_LEGAL_PHRASES = (
    "legal action",
    "police report",
    "consumer court",
    "sue",
)
_ASKED_FOR_HUMAN = (
    "human",
    "real person",
    "talk to someone",
    "talk to a person",
    "customer care",
    "manager",
    "agent se baat",
    "insaan se baat",
    "kisi se baat",
    "banday se baat",
)

_COLUMNS = (
    "ticket_id",
    "customer_id",
    "order_id",
    "category",
    "priority",
    "status",
    "reason",
    "summary",
    "chat_summary",
    "created_at",
    "updated_at",
    "staff_reply",
    "internal_note",
    "sku",
    "amount",
    "refund_reason",
    "language",
    "needs_human",
)


def _normalized_text(text: Any) -> str:
    return " ".join(str(text or "").lower().split())


def _has_phrase(text: str, phrase: str) -> bool:
    """Match a phrase with word boundaries (extra spaces and capitals allowed)."""
    pattern = r"(?<!\w)" + r"\s+".join(re.escape(word) for word in phrase.split()) + r"(?!\w)"
    return re.search(pattern, text, re.IGNORECASE) is not None


def _matches_any(text: str, phrases: tuple[str, ...]) -> bool:
    return any(_has_phrase(text, phrase) for phrase in phrases)


def detect_handover(text: str) -> str | None:
    """Return safety, legal, asked_for_human or None, checked in that order (T4, T5, R21, R22)."""
    lowered = _normalized_text(text)
    if _matches_any(lowered, _SAFETY_WORDS) or _matches_any(lowered, _SAFETY_PHRASES):
        return "safety"
    if _matches_any(lowered, _LEGAL_WORDS) or _matches_any(lowered, _LEGAL_PHRASES):
        return "legal"
    if _matches_any(lowered, _ASKED_FOR_HUMAN):
        return "asked_for_human"
    return None


def _higher_priority(*values: str | None) -> str:
    """Return the highest priority of the given values (low < normal < high < urgent)."""
    valid = [str(v).strip().lower() for v in values if isinstance(v, str) and str(v).strip().lower() in _PRIORITY_RANK]
    return max(valid, key=lambda value: _PRIORITY_RANK[value]) if valid else "normal"


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class TicketDesk:
    """SQLite-backed ticket desk (T1, T2)."""

    def __init__(
        self,
        db_path: str | Path = ":memory:",
        *,
        triage_model: Any = None,
        log_path: str | Path | None = "logs/copilot.jsonl",
        data_dir: str | Path = "data",
    ) -> None:
        self.db_path = str(db_path)
        self.triage_model = triage_model
        self.log_path = str(log_path) if log_path is not None else None
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_db()
        self._known_orders: set[str] = set()
        orders_file = Path(data_dir) / "orders.json"
        if orders_file.exists():
            try:
                rows: Any = json.loads(orders_file.read_text(encoding="utf-8"))
                self._known_orders = {
                    str(row["order_id"]) for row in rows if isinstance(row, dict) and "order_id" in row
                }
            except (ValueError, OSError):
                self._known_orders = set()

    def _init_db(self) -> None:
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL,
                order_id TEXT,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                status TEXT NOT NULL,
                reason TEXT NOT NULL,
                summary TEXT NOT NULL,
                chat_summary TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                staff_reply TEXT NOT NULL,
                internal_note TEXT NOT NULL,
                sku TEXT,
                amount INTEGER,
                refund_reason TEXT,
                language TEXT NOT NULL,
                needs_human INTEGER NOT NULL
            )
            """
        )
        self._conn.commit()

    def _log(self, event: str, customer_id: str, level: str = "INFO", **fields: Any) -> None:
        if self.log_path is None:
            return
        log_event(self.log_path, event, level=level, customer_id=customer_id, **fields)

    def _row_to_dict(self, row: sqlite3.Row | None) -> dict[str, Any] | None:
        if row is None:
            return None
        result = {column: row[column] for column in _COLUMNS}
        result["needs_human"] = bool(result["needs_human"])
        return result

    def _next_ticket_id(self) -> str:
        row = self._conn.execute("SELECT MAX(ticket_id) FROM tickets").fetchone()
        highest = row[0] if row is not None else None
        number = 1
        if isinstance(highest, str) and highest.startswith("T-"):
            try:
                number = int(highest[2:]) + 1
            except ValueError:
                number = 1
        return f"T-{number:04d}"

    def _find_open(self, customer_id: str, order_id: str | None, reason: str) -> dict[str, Any] | None:
        rows = self._conn.execute(
            "SELECT * FROM tickets WHERE customer_id = ? AND status NOT IN ('resolved', 'closed') ORDER BY created_at, ticket_id",
            (customer_id,),
        ).fetchall()
        for row in rows:
            item = self._row_to_dict(row)
            if item is None:
                continue
            if order_id is not None and item["order_id"] == order_id:
                return item
            if order_id is None and item["order_id"] is None and item["reason"] == reason:
                return item
        return None

    def create(
        self,
        customer_id: str,
        reason: str,
        summary: str,
        category: str = "other",
        priority: str | None = None,
        order_id: str | None = None,
        chat_summary: str = "",
        refund: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        clean_summary = summary.strip() if isinstance(summary, str) else ""
        if not clean_summary or len(clean_summary) > 200:
            return {"ok": False, "error": "Ticket summary must be between 1 and 200 characters."}
        if reason not in REASONS:
            return {"ok": False, "error": f"Invalid ticket reason '{reason}'."}
        clean_category = category.strip().lower() if isinstance(category, str) else ""
        if clean_category not in _CATEGORIES:
            return {"ok": False, "error": f"Invalid ticket category '{category}'."}
        clean_priority = priority.strip().lower() if isinstance(priority, str) and priority.strip() else None
        if clean_priority is not None and clean_priority not in _PRIORITY_RANK:
            return {"ok": False, "error": f"Invalid ticket priority '{priority}'."}

        normalized_order_id: str | None = None
        if order_id is not None:
            normalized_order_id = normalize_order_id(str(order_id))
            if normalized_order_id is None or normalized_order_id not in self._known_orders:
                return {"ok": False, "error": f"Order '{order_id}' was not found."}

        masked_chat = mask_pii(chat_summary if isinstance(chat_summary, str) else "")[:500]
        reason_priority = REASONS[reason]
        base_priority = _higher_priority(reason_priority, clean_priority)
        now = _now()
        triage_text = chat_summary if isinstance(chat_summary, str) and chat_summary.strip() else clean_summary

        existing = self._find_open(str(customer_id), normalized_order_id, reason)
        if existing is not None:
            note = mask_pii(clean_summary)[:500]
            previous = existing["internal_note"]
            updated_note = f"{previous}\n{note}".strip() if previous else note
            new_priority = _higher_priority(existing["priority"], base_priority)
            self._conn.execute(
                "UPDATE tickets SET internal_note = ?, priority = ?, updated_at = ? WHERE ticket_id = ?",
                (updated_note, new_priority, now, existing["ticket_id"]),
            )
            self._conn.commit()
            self._log(
                "escalated",
                str(customer_id),
                reason=reason,
                ticket_id=existing["ticket_id"],
            )
            return {
                "ok": True,
                "ticket_id": existing["ticket_id"],
                "status": existing["status"],
                "existing": True,
            }

        triage = self._run_triage(triage_text, str(customer_id))
        if triage is None:
            final_category = "other"
            final_priority = base_priority
            language = "english"
            final_order_id = normalized_order_id
            final_summary = clean_summary
            internal_note = ""
            needs_human = reason in {"safety", "legal"}
        else:
            final_category = triage.category
            final_priority = _higher_priority(base_priority, triage.priority)
            language = triage.language
            final_order_id = triage.order_id or normalized_order_id
            final_summary = triage.summary[:120] if triage.summary.strip() else clean_summary[:120]
            internal_note = mask_pii(clean_summary)[:500] if final_summary != clean_summary else ""
            needs_human = triage.needs_human

        ticket_id = self._next_ticket_id()
        sku = None
        amount = None
        refund_reason = None
        if isinstance(refund, dict):
            sku = str(refund.get("sku") or "") or None
            amount = int(refund["amount"]) if isinstance(refund.get("amount"), (int, float)) else None
            refund_reason = str(refund.get("refund_reason") or "") or None

        self._conn.execute(
            """
            INSERT INTO tickets (
                ticket_id, customer_id, order_id, category, priority, status, reason,
                summary, chat_summary, created_at, updated_at, staff_reply, internal_note,
                sku, amount, refund_reason, language, needs_human
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                str(customer_id),
                final_order_id,
                final_category,
                final_priority,
                "open",
                reason,
                final_summary,
                masked_chat,
                now,
                now,
                "",
                internal_note,
                sku,
                amount,
                refund_reason,
                language,
                int(bool(needs_human)),
            ),
        )
        self._conn.commit()
        self._log(
            "ticket_created",
            str(customer_id),
            ticket_id=ticket_id,
            reason=reason,
            priority=final_priority,
        )
        self._log("escalated", str(customer_id), reason=reason, ticket_id=ticket_id)
        return {"ok": True, "ticket_id": ticket_id, "status": "open", "existing": False}

    def _run_triage(self, text: str, customer_id: str) -> TicketTriage | None:
        if self.triage_model is None:
            return None
        try:
            result = triage_message(text, self.triage_model)
            if not isinstance(result, TicketTriage):
                raise ValueError("triage result is not TicketTriage")
            if result.category not in _CATEGORIES or result.priority not in _PRIORITY_RANK:
                raise ValueError("invalid triage category or priority")
            if result.language not in {"english", "urdu", "roman_urdu", "mixed"}:
                raise ValueError("invalid triage language")
            return result
        except Exception as exc:
            self._log(
                "error",
                customer_id,
                level="ERROR",
                where="triage",
                error=str(exc).splitlines()[0][:200],
            )
            return None

    def get(self, ticket_id: str) -> dict[str, Any] | None:
        row = self._conn.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
        return self._row_to_dict(row)

    def for_customer(self, customer_id: str) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            "SELECT ticket_id, status, summary, order_id, staff_reply FROM tickets WHERE customer_id = ? ORDER BY created_at, ticket_id",
            (customer_id,),
        ).fetchall()
        return [dict(row) for row in rows]

    def open_tickets(self) -> list[dict[str, Any]]:
        rows = self._conn.execute(
            """
            SELECT * FROM tickets
            WHERE status NOT IN ('resolved', 'closed')
            ORDER BY CASE priority
                WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'normal' THEN 2 ELSE 3 END,
                created_at, ticket_id
            """
        ).fetchall()
        return [self._row_to_dict(row) or {} for row in rows]

    def set_status(self, ticket_id: str, status: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": f"Ticket '{ticket_id}' was not found."}
        if status == ticket["status"]:
            return {"ok": True}
        if status not in STATUSES or status not in MOVES[ticket["status"]]:
            return {
                "ok": False,
                "error": f"Move from '{ticket['status']}' to '{status}' is not allowed.",
            }
        now = _now()
        self._conn.execute(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE ticket_id = ?",
            (status, now, ticket_id),
        )
        self._conn.commit()
        self._log("ticket_updated", ticket["customer_id"], ticket_id=ticket_id, status=status)
        return {"ok": True}

    def reply(self, ticket_id: str, text: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": f"Ticket '{ticket_id}' was not found."}
        reply_text = mask_pii(text if isinstance(text, str) else "")[:500]
        if "waiting_on_customer" in MOVES[ticket["status"]]:
            self._conn.execute(
                "UPDATE tickets SET staff_reply = ?, status = 'waiting_on_customer', updated_at = ? WHERE ticket_id = ?",
                (reply_text, _now(), ticket_id),
            )
            self._conn.commit()
            self._log(
                "ticket_updated",
                ticket["customer_id"],
                ticket_id=ticket_id,
                status="waiting_on_customer",
            )
            return {"ok": True}
        return {"ok": False, "error": f"Cannot reply to a '{ticket['status']}' ticket."}

    def add_note(self, ticket_id: str, text: str) -> dict[str, Any]:
        ticket = self.get(ticket_id)
        if ticket is None:
            return {"ok": False, "error": f"Ticket '{ticket_id}' was not found."}
        note = mask_pii(text if isinstance(text, str) else "")[:500]
        previous = ticket["internal_note"]
        updated = f"{previous}\n{note}".strip() if previous else note
        self._conn.execute(
            "UPDATE tickets SET internal_note = ?, updated_at = ? WHERE ticket_id = ?",
            (updated, _now(), ticket_id),
        )
        self._conn.commit()
        return {"ok": True}


def approve_refund_ticket(desk: TicketDesk, store: Any, ticket_id: str) -> dict[str, Any]:
    """Recheck refund rules and pay a refund ticket (T11, R14)."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": f"Ticket '{ticket_id}' was not found."}
    if ticket["status"] in {"resolved", "closed"}:
        return {"ok": False, "error": f"Ticket '{ticket_id}' is already {ticket['status']}."}
    if ticket["reason"] != "refund_review" or not ticket["sku"] or not ticket["order_id"]:
        return {"ok": False, "error": f"Ticket '{ticket_id}' is not a refund ticket."}
    result = store.issue_refund(
        ticket["order_id"], ticket["sku"], ticket["refund_reason"] or "damaged"
    )
    if not result.get("ok"):
        desk._log("approval", ticket["customer_id"], ticket_id=ticket_id, ok=False)
        return {"ok": False, "error": result.get("error", "Refund is not eligible.")}
    desk.set_status(ticket_id, "resolved")
    desk._log("approval", ticket["customer_id"], ticket_id=ticket_id, ok=True)
    desk._log(
        "refund_paid",
        ticket["customer_id"],
        refund_id=result["refund_id"],
        amount=result["amount"],
    )
    return {"ok": True, "refund_id": result["refund_id"], "amount": result["amount"]}


def reject_refund_ticket(desk: TicketDesk, ticket_id: str, reason: str) -> dict[str, Any]:
    """Save the staff reason and resolve the ticket (T11)."""
    ticket = desk.get(ticket_id)
    if ticket is None:
        return {"ok": False, "error": f"Ticket '{ticket_id}' was not found."}
    if "resolved" not in MOVES[ticket["status"]]:
        return {"ok": False, "error": f"Cannot resolve a '{ticket['status']}' ticket."}
    desk.reply(ticket_id, reason)
    desk.set_status(ticket_id, "resolved")
    desk._log("approval", ticket["customer_id"], ticket_id=ticket_id, ok=False)
    return {"ok": True}

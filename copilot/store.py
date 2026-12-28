"""Store operations for orders, products, refunds, and tickets."""

from __future__ import annotations

from datetime import date
import json
import re
import sqlite3
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.safety import mask_pii

_ORDER_ID_RE = re.compile(r"#?\s*qb[-\s]?(\d{4})", re.IGNORECASE)

_ALLOWED_REFUND_REASONS = {
    "damaged",
    "wrong_item",
    "missing",
    "expired",
    "not_working",
    "changed_mind",
}

_ALLOWED_REASONS_BY_CATEGORY: dict[str, set[str]] = {
    "fresh": {"damaged", "wrong_item", "missing", "expired"},
    "grocery": {"damaged", "wrong_item", "missing", "expired", "changed_mind"},
    "household": {"damaged", "wrong_item", "missing", "changed_mind"},
    "electronics": {"damaged", "wrong_item", "missing", "not_working"},
}

_ALLOWED_TICKET_CATEGORIES = {
    "order_status",
    "refund",
    "delivery_problem",
    "product_question",
    "complaint",
    "other",
}

_ALLOWED_TICKET_PRIORITIES = {"low", "normal", "high", "urgent"}


def normalize_order_id(text: str) -> str | None:
    """Normalize an order ID to QB-1001 format, or return None."""
    if not isinstance(text, str):
        return None
    match = _ORDER_ID_RE.fullmatch(text.strip())
    if not match:
        return None
    return f"QB-{match.group(1)}"


def _mask_phone(phone: str) -> str:
    """Keep only the first 4 and last 2 digits of a phone number."""
    digit_count = sum(1 for ch in phone if ch.isdigit())
    if digit_count <= 6:
        return "".join("*" if ch.isdigit() else ch for ch in phone)

    seen = 0
    chars: list[str] = []
    for ch in phone:
        if ch.isdigit():
            seen += 1
            if seen <= 4 or seen > digit_count - 2:
                chars.append(ch)
            else:
                chars.append("*")
        else:
            chars.append(ch)
    return "".join(chars)


class Store:
    """Store backed by data/ JSON files, optionally persisted in SQLite."""

    def __init__(
        self,
        data_dir: str = "data",
        today: str | None = None,
        db_path: str | Path | None = None,
    ) -> None:
        base = Path(data_dir)
        orders_raw: list[dict[str, Any]] = json.loads(
            (base / "orders.json").read_text(encoding="utf-8")
        )
        products_raw: list[dict[str, Any]] = json.loads(
            (base / "products.json").read_text(encoding="utf-8")
        )

        self.today: str = today if today is not None else store_today()
        self._orders: dict[str, dict[str, Any]] = {
            order["order_id"]: order for order in orders_raw
        }
        self._products: list[dict[str, Any]] = list(products_raw)
        self._products_by_sku: dict[str, dict[str, Any]] = {
            product["sku"].upper(): product for product in products_raw
        }
        self._tickets: list[dict[str, Any]] = []
        self._refunds: list[dict[str, Any]] = []
        self._conn: sqlite3.Connection | None = None

        if db_path is not None:
            path = Path(db_path)
            if str(path) != ":memory:":
                path.parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(str(path), check_same_thread=False)
            self._init_db()
            self._load_db()

    def _init_db(self) -> None:
        """Create the Phase 1 store tables when SQLite persistence is enabled."""
        assert self._conn is not None
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS refunds (
                row_id INTEGER PRIMARY KEY AUTOINCREMENT,
                refund_id TEXT NOT NULL UNIQUE,
                order_id TEXT NOT NULL,
                sku TEXT NOT NULL,
                reason TEXT NOT NULL,
                amount INTEGER NOT NULL,
                UNIQUE (order_id, sku)
            )
            """
        )
        self._conn.execute(
            """
            CREATE TABLE IF NOT EXISTS phase1_tickets (
                row_id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_id TEXT NOT NULL UNIQUE,
                summary TEXT NOT NULL,
                category TEXT NOT NULL,
                priority TEXT NOT NULL,
                order_id TEXT
            )
            """
        )
        self._conn.commit()

    def _load_db(self) -> None:
        """Load persisted refunds and Phase 1 tickets on construction."""
        assert self._conn is not None
        for row in self._conn.execute(
            "SELECT refund_id, order_id, sku, reason, amount FROM refunds ORDER BY row_id"
        ):
            self._refunds.append(
                {
                    "refund_id": row[0],
                    "order_id": row[1],
                    "sku": row[2],
                    "reason": row[3],
                    "amount": row[4],
                }
            )
        for row in self._conn.execute(
            "SELECT ticket_id, summary, category, priority, order_id FROM phase1_tickets ORDER BY row_id"
        ):
            self._tickets.append(
                {
                    "ticket_id": row[0],
                    "summary": row[1],
                    "category": row[2],
                    "priority": row[3],
                    "order_id": row[4],
                }
            )

    def _next_id(self, table: str, column: str, prefix: str) -> str:
        """Return the next sequential RF-XXXX / T-XXXX number."""
        assert self._conn is not None
        row = self._conn.execute(f"SELECT MAX({column}) FROM {table}").fetchone()
        highest = row[0] if row is not None else None
        number = 1
        if isinstance(highest, str) and highest.startswith(prefix + "-"):
            try:
                number = int(highest[len(prefix) + 1 :]) + 1
            except ValueError:
                number = 1
        elif table == "refunds" and self._refunds:
            number = len(self._refunds) + 1
        elif table == "phase1_tickets" and self._tickets:
            number = len(self._tickets) + 1
        return f"{prefix}-{number:04d}"

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Look up an order by ID."""
        normalized = normalize_order_id(order_id)
        if normalized is None:
            return None
        raw = self._orders.get(normalized)
        if raw is None:
            return None

        items: list[dict[str, Any]] = []
        for item in raw.get("items", []):
            product = self._products_by_sku.get(item["sku"].upper(), {})
            qty = item["qty"]
            price = item["price"]
            items.append(
                {
                    "sku": item["sku"],
                    "name": product.get("name", ""),
                    "category": product.get("category", ""),
                    "qty": qty,
                    "price": price,
                    "line_total": qty * price,
                }
            )

        return {
            "order_id": raw["order_id"],
            "customer_name": raw["customer_name"],
            "phone": _mask_phone(raw.get("phone", "")),
            "area": raw["area"],
            "note": mask_pii(raw.get("note", "")),
            "status": raw["status"],
            "placed_on": raw["placed_on"],
            "delivered_on": raw.get("delivered_on"),
            "items": items,
            "delivery_fee": raw["delivery_fee"],
            "total": raw["total"],
        }

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Search products by partial name or SKU."""
        if not isinstance(query, str):
            return []
        needle = query.strip().lower()
        if not needle:
            return []

        matches: list[dict[str, Any]] = []
        for product in self._products:
            if needle in product["name"].lower() or needle in product["sku"].lower():
                matches.append(
                    {
                        "sku": product["sku"],
                        "name": product["name"],
                        "category": product["category"],
                        "price": product["price"],
                        "in_stock": product["in_stock"],
                    }
                )
                if len(matches) == 5:
                    break
        return matches

    def _evaluate_refund(
        self, order_id: str, sku: str, reason: str
    ) -> tuple[dict[str, Any], str | None, str | None, str | None]:
        """Evaluate all refund rules (R7-R13) and return result with normalized keys."""
        normalized_id = normalize_order_id(order_id)
        if normalized_id is None or normalized_id not in self._orders:
            return (
                {"eligible": False, "amount": 0, "message": "Order not found."},
                None,
                None,
                None,
            )

        raw = self._orders[normalized_id]
        if raw.get("status") != "delivered":
            return (
                {
                    "eligible": False,
                    "amount": 0,
                    "message": f"Order {normalized_id} has status '{raw.get('status')}' and is not delivered.",
                },
                normalized_id,
                None,
                None,
            )

        sku_clean = sku.strip().upper() if isinstance(sku, str) else ""
        matched_item = next(
            (item for item in raw.get("items", []) if item["sku"].upper() == sku_clean),
            None,
        )
        if matched_item is None:
            return (
                {
                    "eligible": False,
                    "amount": 0,
                    "message": f"SKU '{sku}' was not found in order {normalized_id}.",
                },
                normalized_id,
                None,
                None,
            )

        norm_reason = (
            re.sub(r"[\s-]+", "_", reason.strip().lower())
            if isinstance(reason, str)
            else ""
        )
        if norm_reason not in _ALLOWED_REFUND_REASONS:
            return (
                {
                    "eligible": False,
                    "amount": 0,
                    "message": f"Refund reason '{reason}' is not allowed.",
                },
                normalized_id,
                matched_item["sku"],
                None,
            )

        product = self._products_by_sku.get(matched_item["sku"].upper(), {})
        category = product.get("category", "")
        if norm_reason not in _ALLOWED_REASONS_BY_CATEGORY.get(category, set()):
            return (
                {
                    "eligible": False,
                    "amount": 0,
                    "message": f"Reason '{norm_reason}' is not allowed for '{category}' items.",
                },
                normalized_id,
                matched_item["sku"],
                norm_reason,
            )

        delivered_on = raw.get("delivered_on")
        if not delivered_on:
            return (
                {
                    "eligible": False,
                    "amount": 0,
                    "message": f"Order {normalized_id} has no delivery date.",
                },
                normalized_id,
                matched_item["sku"],
                norm_reason,
            )

        days_since_delivery = (
            date.fromisoformat(self.today) - date.fromisoformat(delivered_on)
        ).days
        day_limit = 1 if category == "fresh" else 7
        if days_since_delivery < 0 or days_since_delivery > day_limit:
            return (
                {
                    "eligible": False,
                    "amount": 0,
                    "message": (
                        f"Refund window expired ({days_since_delivery} days since delivery; "
                        f"limit is {day_limit} days for {category})."
                    ),
                },
                normalized_id,
                matched_item["sku"],
                norm_reason,
            )

        already_refunded = any(
            r["order_id"] == normalized_id
            and r["sku"].upper() == matched_item["sku"].upper()
            for r in self._refunds
        )
        if already_refunded:
            return (
                {
                    "eligible": False,
                    "amount": 0,
                    "message": f"Item {matched_item['sku']} in order {normalized_id} was already refunded.",
                },
                normalized_id,
                matched_item["sku"],
                norm_reason,
            )

        amount = int(matched_item["qty"]) * int(matched_item["price"])
        return (
            {
                "eligible": True,
                "amount": amount,
                "message": f"Eligible for refund of {amount}.",
            },
            normalized_id,
            matched_item["sku"],
            norm_reason,
        )

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check refund eligibility and amount."""
        result, _, _, _ = self._evaluate_refund(order_id, sku, reason)
        return result

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Issue a refund if all rules pass."""
        result, norm_order_id, canonical_sku, norm_reason = self._evaluate_refund(
            order_id, sku, reason
        )
        if not result["eligible"] or norm_order_id is None or canonical_sku is None or norm_reason is None:
            return {"ok": False, "error": result["message"]}

        refund_id = self._next_id("refunds", "refund_id", "RF") if self._conn is not None else f"RF-{len(self._refunds) + 1:04d}"
        amount = result["amount"]
        record = {
            "refund_id": refund_id,
            "order_id": norm_order_id,
            "sku": canonical_sku,
            "reason": norm_reason,
            "amount": amount,
        }
        if self._conn is not None:
            try:
                self._conn.execute(
                    "INSERT INTO refunds (refund_id, order_id, sku, reason, amount) VALUES (?, ?, ?, ?, ?)",
                    (refund_id, norm_order_id, canonical_sku, norm_reason, amount),
                )
                self._conn.commit()
            except sqlite3.IntegrityError:
                return {"ok": False, "error": f"Item {canonical_sku} in order {norm_order_id} was already refunded."}
        self._refunds.append(record)
        return {"ok": True, "refund_id": refund_id, "amount": amount}

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a support ticket."""
        clean_summary = summary.strip() if isinstance(summary, str) else ""
        if not clean_summary or len(clean_summary) > 200:
            return {
                "ok": False,
                "error": "Ticket summary must be between 1 and 200 characters.",
            }

        clean_category = category.strip().lower() if isinstance(category, str) else ""
        if clean_category not in _ALLOWED_TICKET_CATEGORIES:
            return {
                "ok": False,
                "error": f"Invalid ticket category '{category}'.",
            }

        clean_priority = priority.strip().lower() if isinstance(priority, str) else ""
        if clean_priority not in _ALLOWED_TICKET_PRIORITIES:
            return {
                "ok": False,
                "error": f"Invalid ticket priority '{priority}'.",
            }

        normalized_order_id: str | None = None
        if order_id is not None:
            normalized_order_id = normalize_order_id(order_id)
            if normalized_order_id is None or normalized_order_id not in self._orders:
                return {
                    "ok": False,
                    "error": f"Order '{order_id}' was not found.",
                }

        ticket_id = self._next_id("phase1_tickets", "ticket_id", "T") if self._conn is not None else f"T-{len(self._tickets) + 1:04d}"
        record = {
            "ticket_id": ticket_id,
            "summary": clean_summary,
            "category": clean_category,
            "priority": clean_priority,
            "order_id": normalized_order_id,
        }
        if self._conn is not None:
            self._conn.execute(
                "INSERT INTO phase1_tickets (ticket_id, summary, category, priority, order_id) VALUES (?, ?, ?, ?, ?)",
                (ticket_id, clean_summary, clean_category, clean_priority, normalized_order_id),
            )
            self._conn.commit()
        self._tickets.append(record)
        return {"ok": True, "ticket_id": ticket_id}

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return all created tickets."""
        return [dict(ticket) for ticket in self._tickets]

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return all issued refunds."""
        return [dict(refund) for refund in self._refunds]

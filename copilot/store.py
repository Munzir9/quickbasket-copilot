"""Store operations for orders, products, refunds, and tickets."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from copilot.config import store_today
from copilot.safety import mask_pii

_ORDER_ID_RE = re.compile(r"#?\s*qb[-\s]?(\d{4})", re.IGNORECASE)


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
    """In-memory store backed by data/ JSON files."""

    def __init__(self, data_dir: str = "data", today: str | None = None) -> None:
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

    def check_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Check refund eligibility and amount."""
        raise NotImplementedError

    def issue_refund(self, order_id: str, sku: str, reason: str) -> dict[str, Any]:
        """Issue a refund if all rules pass."""
        raise NotImplementedError

    def create_ticket(
        self,
        summary: str,
        category: str,
        priority: str,
        order_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a support ticket."""
        raise NotImplementedError

    def list_tickets(self) -> list[dict[str, Any]]:
        """Return all created tickets."""
        raise NotImplementedError

    def list_refunds(self) -> list[dict[str, Any]]:
        """Return all issued refunds."""
        raise NotImplementedError

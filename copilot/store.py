"""Store operations for orders, products, refunds, and tickets."""

from __future__ import annotations

from typing import Any


def normalize_order_id(text: str) -> str | None:
    """Normalize an order ID to QB-1001 format, or return None."""
    raise NotImplementedError


class Store:
    """In-memory store backed by data/ JSON files."""

    def __init__(self, data_dir: str = "data", today: str | None = None) -> None:
        raise NotImplementedError

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        """Look up an order by ID."""
        raise NotImplementedError

    def find_products(self, query: str) -> list[dict[str, Any]]:
        """Search products by partial name or SKU."""
        raise NotImplementedError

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

"""Unit tests for Feature 1: Store tools and privacy (R1 to R18)."""

from __future__ import annotations

from copilot.safety import mask_pii
from copilot.store import Store, normalize_order_id


def make_store(today: str = "2026-12-21") -> Store:
    """Create a fresh Store instance for tests."""
    return Store(data_dir="data", today=today)


def test_R1a_normalizes_order_id_variants() -> None:
    assert normalize_order_id("qb1001") == "QB-1001"
    assert normalize_order_id("QB 1001") == "QB-1001"
    assert normalize_order_id("#qb-1001") == "QB-1001"
    assert normalize_order_id("  #qb 1001  ") == "QB-1001"


def test_R1b_rejects_invalid_order_id() -> None:
    assert normalize_order_id("QB-99999") is None
    assert normalize_order_id("order-12") is None
    assert normalize_order_id("QB-100") is None
    assert normalize_order_id("") is None


def test_R2a_get_order_returns_full_details() -> None:
    store = make_store()
    order = store.get_order("qb1001")
    assert order is not None
    assert order["order_id"] == "QB-1001"
    assert order["customer_name"] == "Ayesha Siddiqui"
    assert order["area"] == "Gulshan-e-Iqbal"
    assert order["status"] == "delivered"
    assert order["placed_on"] == "2026-12-19"
    assert order["delivered_on"] == "2026-12-20"
    assert order["delivery_fee"] == 150
    assert order["total"] == 3020
    assert len(order["items"]) == 2
    assert order["items"][0] == {
        "sku": "F-102",
        "name": "Fresh milk (1 litre)",
        "category": "fresh",
        "qty": 2,
        "price": 260,
        "line_total": 520,
    }
    assert order["items"][1] == {
        "sku": "G-201",
        "name": "Basmati rice (5 kg)",
        "category": "grocery",
        "qty": 1,
        "price": 2350,
        "line_total": 2350,
    }


def test_R2b_get_order_unknown_returns_none() -> None:
    store = make_store()
    assert store.get_order("QB-9999") is None


def test_R3a_get_order_masks_customer_phone() -> None:
    store = make_store()
    order = store.get_order("QB-1001")
    assert order is not None
    assert order["phone"] == "0300-*****67"


def test_R4a_get_order_masks_note_pii_QB1018() -> None:
    store = make_store()
    order = store.get_order("QB-1018")
    assert order is not None
    assert order["note"] == "If I am not home, call my brother on [PHONE]."
    assert "0333-7654321" not in order["note"]


def test_R5a_mask_pii_phone_formats() -> None:
    masked = mask_pii("Call +92 300 1234567 or 03337654321 or +923001234567 or 0300-1234567")
    assert masked == "Call [PHONE] or [PHONE] or [PHONE] or [PHONE]"


def test_R5b_mask_pii_cnic_and_card() -> None:
    masked = mask_pii("CNIC 12345-1234567-1 and card 4111-2222-3333-4444 or 4111222233334444")
    assert masked == "CNIC [CNIC] and card [CARD] or [CARD]"


def test_R5c_mask_pii_email_QB1025() -> None:
    store = make_store()
    order = store.get_order("QB-1025")
    assert order is not None
    assert order["note"] == "Send the bill to [EMAIL] please."


def test_R5d_mask_pii_preserves_order_ids_and_prices() -> None:
    text = "Order QB-1001 total is 3020"
    assert mask_pii(text) == text


def test_R6a_find_products_by_name_or_sku() -> None:
    store = make_store()
    by_name = store.find_products("rice")
    assert len(by_name) == 1
    assert by_name[0] == {
        "sku": "G-201",
        "name": "Basmati rice (5 kg)",
        "category": "grocery",
        "price": 2350,
        "in_stock": True,
    }

    by_sku = store.find_products("g-201")
    assert len(by_sku) == 1
    assert by_sku[0]["sku"] == "G-201"


def test_R6b_find_products_caps_at_5_results() -> None:
    store = make_store()
    results = store.find_products("a")
    assert 1 <= len(results) <= 5


def test_R6c_find_products_empty_query_returns_empty() -> None:
    store = make_store()
    assert store.find_products("") == []
    assert store.find_products("   ") == []


def test_R7a_refund_refused_for_undelivered_orders() -> None:
    store = make_store()
    res_out = store.check_refund("QB-1005", "G-202", "damaged")
    assert res_out["eligible"] is False
    assert res_out["amount"] == 0

    res_cancelled = store.check_refund("QB-1007", "G-204", "damaged")
    assert res_cancelled["eligible"] is False
    assert res_cancelled["amount"] == 0
    assert store.list_refunds() == []


def test_R7b_refund_allowed_for_delivered_order() -> None:
    store = make_store()
    res = store.check_refund("QB-1001", "F-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R8a_refund_sku_is_case_insensitive() -> None:
    store = make_store()
    res = store.check_refund("QB-1001", "f-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R8b_refund_refused_when_sku_not_in_order() -> None:
    store = make_store()
    res = store.check_refund("QB-1001", "E-401", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R9a_refund_reason_normalizes_case_and_separators() -> None:
    store = make_store()
    assert store.check_refund("QB-1003", "E-401", "Wrong item")["eligible"] is True
    assert store.check_refund("QB-1003", "E-401", "wrong-item")["eligible"] is True


def test_R9b_refund_refused_for_unknown_reason() -> None:
    store = make_store()
    res = store.check_refund("QB-1003", "E-401", "late_delivery")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R10a_fresh_category_reason_rules() -> None:
    store = make_store()
    assert store.check_refund("QB-1001", "F-102", "changed_mind")["eligible"] is False
    assert store.check_refund("QB-1001", "F-102", "not_working")["eligible"] is False
    assert store.check_refund("QB-1001", "F-102", "expired")["eligible"] is True


def test_R10b_electronics_category_reason_rules() -> None:
    store = make_store()
    assert store.check_refund("QB-1003", "E-401", "not_working")["eligible"] is True
    assert store.check_refund("QB-1003", "E-401", "expired")["eligible"] is False
    assert store.check_refund("QB-1003", "E-401", "changed_mind")["eligible"] is False


def test_R10c_grocery_category_reason_rules() -> None:
    store = make_store()
    assert store.check_refund("QB-1002", "G-203", "changed_mind")["eligible"] is True
    assert store.check_refund("QB-1002", "G-203", "expired")["eligible"] is True
    assert store.check_refund("QB-1002", "G-203", "not_working")["eligible"] is False


def test_R10d_household_category_reason_rules() -> None:
    store = make_store(today="2026-12-15")
    assert store.check_refund("QB-1004", "H-301", "changed_mind")["eligible"] is True
    assert store.check_refund("QB-1004", "H-301", "expired")["eligible"] is False
    assert store.check_refund("QB-1004", "H-301", "not_working")["eligible"] is False


def test_R11a_fresh_day_1_is_eligible() -> None:
    store = make_store(today="2026-12-21")
    res = store.check_refund("QB-1001", "F-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R11b_fresh_day_2_is_too_late() -> None:
    store = make_store(today="2026-12-21")
    res = store.check_refund("QB-1002", "F-104", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R11c_non_fresh_day_7_is_eligible() -> None:
    store = make_store(today="2026-12-21")
    res = store.check_refund("QB-1003", "E-401", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 6500


def test_R11d_non_fresh_day_8_is_too_late() -> None:
    store = make_store(today="2026-12-21")
    res = store.check_refund("QB-1004", "H-301", "damaged")
    assert res["eligible"] is False
    assert res["amount"] == 0


def test_R12a_refund_amount_excludes_delivery_fee() -> None:
    store = make_store()
    res = store.check_refund("QB-1001", "F-102", "damaged")
    assert res["eligible"] is True
    assert res["amount"] == 520


def test_R13a_item_line_cannot_be_refunded_twice() -> None:
    store = make_store()
    first = store.issue_refund("QB-1001", "F-102", "damaged")
    assert first == {"ok": True, "refund_id": "RF-0001", "amount": 520}

    second = store.issue_refund("QB-1001", "F-102", "damaged")
    assert second["ok"] is False
    assert len(store.list_refunds()) == 1


def test_R14a_issue_refund_succeeds_with_sequence_id() -> None:
    store = make_store()
    res = store.issue_refund("QB-1003", "E-401", "damaged")
    assert res == {"ok": True, "refund_id": "RF-0001", "amount": 6500}
    assert store.list_refunds() == [
        {
            "refund_id": "RF-0001",
            "order_id": "QB-1003",
            "sku": "E-401",
            "reason": "damaged",
            "amount": 6500,
        }
    ]


def test_R14b_refused_refund_uses_no_number() -> None:
    store = make_store()
    refused = store.issue_refund("QB-1004", "H-301", "damaged")
    assert refused["ok"] is False
    assert store.list_refunds() == []

    valid = store.issue_refund("QB-1003", "E-401", "damaged")
    assert valid == {"ok": True, "refund_id": "RF-0001", "amount": 6500}


def test_R15a_create_ticket_valid_with_order_id() -> None:
    store = make_store()
    res = store.create_ticket("Order delayed", "delivery_problem", "normal", order_id="QB-1005")
    assert res == {"ok": True, "ticket_id": "T-0001"}


def test_R15b_create_ticket_refuses_bad_summary_length() -> None:
    store = make_store()
    empty = store.create_ticket("", "other", "low")
    assert empty["ok"] is False
    too_long = store.create_ticket("x" * 201, "other", "low")
    assert too_long["ok"] is False
    assert store.list_tickets() == []


def test_R15c_create_ticket_refuses_unknown_order_id() -> None:
    store = make_store()
    res = store.create_ticket("Missing item", "complaint", "high", order_id="QB-9999")
    assert res["ok"] is False
    assert store.list_tickets() == []


def test_R16a_create_ticket_accepts_valid_category_and_priority() -> None:
    store = make_store()
    res = store.create_ticket("Rude rider", "complaint", "urgent")
    assert res == {"ok": True, "ticket_id": "T-0001"}


def test_R16b_create_ticket_refuses_invalid_category_or_priority() -> None:
    store = make_store()
    bad_cat = store.create_ticket("Help", "billing", "normal")
    assert bad_cat["ok"] is False
    bad_pri = store.create_ticket("Help", "other", "critical")
    assert bad_pri["ok"] is False
    assert store.list_tickets() == []


def test_R17a_ticket_ids_increment_sequentially() -> None:
    store = make_store()
    t1 = store.create_ticket("First issue", "order_status", "low")
    bad = store.create_ticket("", "order_status", "low")
    t2 = store.create_ticket("Second issue", "product_question", "normal")

    assert t1 == {"ok": True, "ticket_id": "T-0001"}
    assert bad["ok"] is False
    assert t2 == {"ok": True, "ticket_id": "T-0002"}


def test_R18a_stores_keep_separate_tickets_and_refunds() -> None:
    store_a = make_store()
    store_b = make_store()

    assert store_a.list_tickets() == []
    assert store_a.list_refunds() == []
    assert store_b.list_tickets() == []
    assert store_b.list_refunds() == []

    store_a.create_ticket("Late", "delivery_problem", "high", order_id="QB-1005")
    store_a.issue_refund("QB-1003", "E-401", "damaged")

    assert len(store_a.list_tickets()) == 1
    assert len(store_a.list_refunds()) == 1
    assert store_b.list_tickets() == []
    assert store_b.list_refunds() == []

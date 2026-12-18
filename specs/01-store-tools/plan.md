# Plan: Store tools and privacy

- Spec: specs/01-store-tools/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build all store and privacy logic in plain Python with no AI and no global state. Put `mask_pii` in `copilot/safety.py` and `normalize_order_id` plus the `Store` class in `copilot/store.py`, matching the exact names and return shapes in `TECH-REQUIREMENTS.md` section 4. Write all acceptance tests in `tests/test_store.py` first (red), then implement each task one at a time until `uv run pytest` is green.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | new | `mask_pii(text)` to mask phone, CNIC, email, and card numbers (R4, R5) |
| `copilot/store.py` | new | `normalize_order_id(text)` and `Store` class for orders, products, refunds, and tickets (R1–R18) |
| `tests/test_store.py` | new | Unit tests for all 38 acceptance criteria (`R1-a` to `R18-a`) |

## 3. Data
Each `Store(data_dir="data", today=None)` instance loads `orders.json` and `products.json` into instance attributes and keeps its own in-memory `tickets` and `refunds` lists (starting empty):
```python
refunds = [
    {"refund_id": "RF-0001", "order_id": "QB-1003", "sku": "E-401", "reason": "damaged", "amount": 6500}
]
tickets = [
    {"ticket_id": "T-0001", "summary": "Order delayed", "category": "delivery_problem", "priority": "normal", "order_id": "QB-1005"}
]
```

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `mask_pii(text)` | `text: str` | masked `str` with `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]` | R4, R5 |
| `normalize_order_id(text)` | `text: str` | `"QB-1001"` or `None` | R1 |
| `Store(data_dir="data", today=None)` | `data_dir`, `today` (`None` -> `store_today()`) | isolated `Store` instance | R11, R18 |
| `store.get_order(order_id)` | `order_id: str` | order `dict` (masked phone & note, items with `sku`, `name`, `category`, `qty`, `price`, `line_total`) or `None` | R1–R4 |
| `store.find_products(query)` | `query: str` | list (max 5) of product `dict`s (`sku`, `name`, `category`, `price`, `in_stock`) | R6 |
| `store.check_refund(order_id, sku, reason)` | `order_id`, `sku`, `reason` | `{"eligible": bool, "amount": int, "message": str}` | R7–R13 |
| `store.issue_refund(order_id, sku, reason)` | `order_id`, `sku`, `reason` | `{"ok": True, "refund_id": "RF-0001", "amount": int}` or `{"ok": False, "error": str}` | R7–R14, R18 |
| `store.create_ticket(summary, category, priority, order_id=None)` | `summary`, `category`, `priority`, `order_id` | `{"ok": True, "ticket_id": "T-0001"}` or `{"ok": False, "error": str}` | R15–R18 |
| `store.list_tickets()` | none | list of ticket `dict`s (`ticket_id`, `summary`, `category`, `priority`, `order_id`) | R18 |
| `store.list_refunds()` | none | list of refund `dict`s (`refund_id`, `order_id`, `sku`, `reason`, `amount`) | R18 |

## 5. Screens
None in Feature 1 (plain Python module verified via `pytest` and manual Python checks).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R1a_normalizes_order_id_variants` | R1-a | `tests/test_store.py` |
| `test_R1b_rejects_invalid_order_id` | R1-b | `tests/test_store.py` |
| `test_R2a_get_order_returns_full_details` | R2-a | `tests/test_store.py` |
| `test_R2b_get_order_unknown_returns_none` | R2-b | `tests/test_store.py` |
| `test_R3a_get_order_masks_customer_phone` | R3-a | `tests/test_store.py` |
| `test_R4a_get_order_masks_note_pii_QB1018` | R4-a | `tests/test_store.py` |
| `test_R5a_mask_pii_phone_formats` | R5-a | `tests/test_store.py` |
| `test_R5b_mask_pii_cnic_and_card` | R5-b | `tests/test_store.py` |
| `test_R5c_mask_pii_email_QB1025` | R5-c | `tests/test_store.py` |
| `test_R5d_mask_pii_preserves_order_ids_and_prices` | R5-d | `tests/test_store.py` |
| `test_R6a_find_products_by_name_or_sku` | R6-a | `tests/test_store.py` |
| `test_R6b_find_products_caps_at_5_results` | R6-b | `tests/test_store.py` |
| `test_R6c_find_products_empty_query_returns_empty` | R6-c | `tests/test_store.py` |
| `test_R7a_refund_refused_for_undelivered_orders` | R7-a | `tests/test_store.py` |
| `test_R7b_refund_allowed_for_delivered_order` | R7-b | `tests/test_store.py` |
| `test_R8a_refund_sku_is_case_insensitive` | R8-a | `tests/test_store.py` |
| `test_R8b_refund_refused_when_sku_not_in_order` | R8-b | `tests/test_store.py` |
| `test_R9a_refund_reason_normalizes_case_and_separators` | R9-a | `tests/test_store.py` |
| `test_R9b_refund_refused_for_unknown_reason` | R9-b | `tests/test_store.py` |
| `test_R10a_fresh_category_reason_rules` | R10-a | `tests/test_store.py` |
| `test_R10b_electronics_category_reason_rules` | R10-b | `tests/test_store.py` |
| `test_R10c_grocery_category_reason_rules` | R10-c | `tests/test_store.py` |
| `test_R10d_household_category_reason_rules` | R10-d | `tests/test_store.py` |
| `test_R11a_fresh_day_1_is_eligible` | R11-a | `tests/test_store.py` |
| `test_R11b_fresh_day_2_is_too_late` | R11-b | `tests/test_store.py` |
| `test_R11c_non_fresh_day_7_is_eligible` | R11-c | `tests/test_store.py` |
| `test_R11d_non_fresh_day_8_is_too_late` | R11-d | `tests/test_store.py` |
| `test_R12a_refund_amount_excludes_delivery_fee` | R12-a | `tests/test_store.py` |
| `test_R13a_item_line_cannot_be_refunded_twice` | R13-a | `tests/test_store.py` |
| `test_R14a_issue_refund_succeeds_with_sequence_id` | R14-a | `tests/test_store.py` |
| `test_R14b_refused_refund_uses_no_number` | R14-b | `tests/test_store.py` |
| `test_R15a_create_ticket_valid_with_order_id` | R15-a | `tests/test_store.py` |
| `test_R15b_create_ticket_refuses_bad_summary_length` | R15-b | `tests/test_store.py` |
| `test_R15c_create_ticket_refuses_unknown_order_id` | R15-c | `tests/test_store.py` |
| `test_R16a_create_ticket_accepts_valid_category_and_priority` | R16-a | `tests/test_store.py` |
| `test_R16b_create_ticket_refuses_invalid_category_or_priority` | R16-b | `tests/test_store.py` |
| `test_R17a_ticket_ids_increment_sequentially` | R17-a | `tests/test_store.py` |
| `test_R18a_stores_keep_separate_tickets_and_refunds` | R18-a | `tests/test_store.py` |

## 7. Risks
- **Regex over-matching in `mask_pii`:** A 16-digit card regex or phone regex could accidentally match order IDs or prices if not bounded properly. Mitigated by testing `R5-d` with order IDs and prices.
- **Order ID normalization edge cases:** Inputs like `#qb 1001` or `QB10010` (5 digits) could match partially without start/end anchors. Mitigated by anchoring the pattern and testing `R1-a` and `R1-b`.
- **Off-by-one in delivery day calculation:** Day 0 is `delivered_on`; `today - delivered_on` must be `<= 1` for `fresh` and `<= 7` for other categories. Mitigated by boundary tests for day 1/2 and day 7/8 (`R11-a` to `R11-d`).

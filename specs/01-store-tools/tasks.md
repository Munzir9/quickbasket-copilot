# Tasks: Store tools and privacy

- Plan: specs/01-store-tools/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (R1–R18): Write unit tests for all 38 acceptance criteria (`R1-a` to `R18-a`) | Files: `tests/test_store.py` | Done when: `uv run pytest` runs the 38 tests and they fail (no feature code yet)
- [ ] 2 (R4, R5): Implement `mask_pii(text)` for phone, CNIC, email, and card masking | Files: `copilot/safety.py` | Done when: `test_R5*` tests pass
- [ ] 3 (R1–R6, R18): Implement `normalize_order_id(text)` and `Store` data loading, `get_order(order_id)`, and `find_products(query)` | Files: `copilot/store.py` | Done when: `test_R1*` to `test_R6*` tests pass
- [ ] 4 (R7–R14, R18): Implement `check_refund(order_id, sku, reason)`, `issue_refund(order_id, sku, reason)`, and `list_refunds()` | Files: `copilot/store.py` | Done when: `test_R7*` to `test_R14*` tests pass
- [ ] 5 (R15–R18): Implement `create_ticket(summary, category, priority, order_id=None)` and `list_tickets()` | Files: `copilot/store.py` | Done when: all tests in `tests/test_store.py` pass
- [ ] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green

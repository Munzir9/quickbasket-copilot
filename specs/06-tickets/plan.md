# Plan: Tickets, handover and staff desk

- Spec: specs/06-tickets/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
- Replace Feature 5's honest D1 degraded responses with the real SQLite ticket desk and automatic ≤ Rs 1,000 refunds in the customer assistant; leave the Phase 1 staff copilot and its approval flow untouched (X1, X2, X3, X4, PH2-1).
- Add the exact section-4 names: `copilot/tickets.py` (`REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk`, `approve_refund_ticket`, `reject_refund_ticket`) and `copilot/triage.py` (`TicketTriage`, `apply_priority_rules`, `triage_message`); extend `Store(data_dir="data", today=None, db_path=None)` with SQLite at `DB_PATH`, then wire `make_customer_tools`, `chat_once`, `create_app` and the `staff` commands of `copilot/cli.py`.
- All money rules stay in plain Python in `copilot/store.py` (AGENTS §5); `approve_refund_ticket` calls `store.issue_refund` again so R7–R13 and R13's one-refund-per-line rule are rechecked at approval (T11, R14, X3).
- Triage runs once per new ticket via `triage_message(text, model)` using the passed-in model (`model.with_structured_output(TicketTriage)`); `TicketDesk` takes an optional triage model while keeping the exact `TicketDesk(db_path=":memory:")` signature, and triage failure falls back to `REASONS[reason]` without losing the ticket (T6, X4).
- Follow TDD one task at a time (AGENTS §4/§9, PH2-8): failing tests named after spec §4 criteria first, then minimal code; tests use `TicketDesk(":memory:")`, `Store(db_path=...)`, `TestClient`, `FakeChatModel`, `fake_embeddings()` and `memory_vector_store()`, never a real model, Pinecone or network (PH2-7).

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `specs/06-tickets/spec.md` | unchanged (Checked) | Rules X2–X4, T1–T13, R19–R23 and acceptance criteria. |
| `specs/06-tickets/plan.md` | new | This plan (HOW). |
| `specs/06-tickets/tasks.md` | new | Ordered 30-minute tasks with rule numbers, files and "Done when". |
| `copilot/store.py` | changed | `Store(data_dir="data", today=None, db_path=None)`: persists `refunds` and Phase 1 `tickets` in SQLite when `db_path` is set; without `db_path`, Phase 1 in-memory behaviour is unchanged (X3, R13). |
| `copilot/tickets.py` | new | `REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk(db_path=":memory:")` and all desk methods, `approve_refund_ticket`, `reject_refund_ticket` (T1–T4, T7, T10–T13). |
| `copilot/triage.py` | new | `TicketTriage`, `apply_priority_rules`, `triage_message` (X4, T6, R19–R23); never creates a model. |
| `copilot/customer_agent.py` | changed | Replace D1 `request_refund`, `create_ticket`, `check_my_tickets`; `chat_once` returns real `ticket`; `CustomerGuardrailMiddleware` creates one `chat_flagged` ticket on the 3rd block; `tool_error` handover on tool failure (T4, T7–T10, T13). |
| `copilot/api.py` | changed | `create_app(...)` defaults `desk=TicketDesk(db_path=get_db_path())`; `/api/chat` uses `detect_handover` + `desk.create` + T9 sentence + `ticket`; `/api/tickets` returns 200 `{"tickets": [...]}` instead of D1 503 (T4, T9, T10, T13). |
| `copilot/cli.py` | changed | Adds `staff tickets`, `staff ticket`, `staff reply`, `staff status`, `staff approve`, `staff reject` and `triage "message"` (T11, T13). |
| `copilot/logs.py` | unchanged (small fix only if needed) | Generic `log_event(path, event, level="INFO", **fields)` and `summarize_logs` already mask PII and cap text; new events use them (T12, section 6). |
| `copilot/config.py` | unchanged | `get_db_path()` already returns `DB_PATH` (default `db/quickbasket.db`). |
| `tests/test_tickets.py` | new | ≥12 offline tests named after spec §4 criteria (`test_T*`, `test_X*`, `test_R*`). |
| `tests/test_customer_agent.py` | D1 assertions need lead OK | Four tests assert Feature 5's interim D1 behaviour and conflict with real Feature 6; `_app` helper passes `desk=None`. Do not edit without lead approval. |
| `tests/fakes.py` | unchanged | `FakeChatModel.with_structured_output` already returns scripted `TicketTriage` objects; `fake_embeddings()` and `memory_vector_store()` unchanged. |
| `.gitignore` | unchanged | `db/` is already ignored. |

## 3. Data
- **SQLite file (`DB_PATH`, default `db/quickbasket.db`)** with three tables so Phase 1 and Feature 6 never collide:
  - `refunds`: `{"refund_id": "RF-0001", "order_id": "QB-1001", "sku": "F-102", "reason": "damaged", "amount": 520}` — unique `(order_id, sku)` enforces R13 across restarts.
  - `phase1_tickets`: `{"ticket_id": "T-0001", "summary": "...", "category": "refund", "priority": "high", "order_id": "QB-1001"}` — Phase 1 `store.create_ticket` / `list_tickets`.
  - `tickets` (`TicketDesk`): all T2 fields, e.g.
    `{"ticket_id": "T-0001", "customer_id": "C-103", "order_id": "QB-1003", "category": "refund", "priority": "high", "status": "open", "reason": "refund_review", "summary": "Damaged E-401 in QB-1003", "chat_summary": "[PHONE] ...", "created_at": "2026-12-21T10:00:00", "updated_at": "2026-12-21T10:00:00", "staff_reply": "", "internal_note": "", "sku": "E-401", "amount": 6500, "refund_reason": "damaged", "language": "english", "needs_human": false}`
    `chat_summary` is masked with `mask_pii` (R5 labels `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]`) **before** cutting to 500 characters; `summary` must be 1–200 characters (T2, L4).
- **Session and context (unchanged from Feature 5):** in-memory token map `{"<random-token>": "C-101"}`, `CustomerContext(customer_id="C-101")` from `runtime.context.customer_id`, thread `"C-101:chat-1"`.
- **TicketTriage (`copilot/triage.py`):** `{"category": "order_status", "priority": "normal", "language": "roman_urdu", "order_id": "QB-1001", "summary": "Order status and manager request", "needs_human": true}`; `order_id` normalized to `QB-1001` or `None`, summary ≤ 120 chars (R19–R23).
- **Customer ticket view (T10, exact keys):** `{"ticket_id": "T-0001", "status": "open", "summary": "...", "order_id": "QB-1001", "staff_reply": ""}` — no `internal_note`, `chat_summary`, `reason` or `priority`.
- **Log line (T12, section 6):** `{"time": "2026-12-21T10:00:00", "level": "INFO", "event": "ticket_created", "customer_id": "C-103", "ticket_id": "T-0001", "reason": "refund_review", "priority": "high"}` — never a token or API key.
- **Verified refund boundaries (`STORE_TODAY=2026-12-21`):** `C-101`/`QB-1001`/`F-102` = Rs 520 paid; `C-109`/`QB-1009`/`G-206` = **Rs 1,000** paid; `C-102`/`QB-1002`/`G-203` = **Rs 1,020** ticket; `C-103`/`QB-1003`/`E-401` = Rs 6,500 ticket; `C-105`/`QB-1005` refused; exact Rs 999 and Rs 1,001 via offline fixture.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `Store(data_dir="data", today=None, db_path=None)` | optional SQLite path | With `db_path`, loads and saves `refunds` and Phase 1 tickets in that SQLite file; without it, Phase 1 in-memory behaviour | T1, X3, R13 |
| `REASONS` | — | `{"not_found": "normal", "asked_for_human": "normal", "refund_review": "high", "safety": "urgent", "legal": "high", "chat_flagged": "high", "tool_error": "normal"}` | T4 |
| `STATUSES`, `MOVES` | — | 5 statuses and the 9 allowed T3 changes (`open → in_progress, waiting_on_customer, resolved`; `in_progress → waiting_on_customer, resolved`; `waiting_on_customer → in_progress, resolved`; `resolved → closed, in_progress`; `closed → nothing`) | T3 |
| `detect_handover(text)` | message | `"safety"`, `"legal"`, `"asked_for_human"` or `None`, checked in that order (R21/R22 words and exact T5 phrases) | T4, T5, R21, R22 |
| `TicketDesk(db_path=":memory:")` | SQLite path (optional triage model/log path) | SQLite-backed ticket desk; no global state | T1, T2, X3 |
| `desk.create(customer_id, reason, summary, category="other", priority=None, order_id=None, chat_summary="", refund=None)` | `refund={"sku","amount","refund_reason"}` | `{"ok": True, "ticket_id", "status", "existing": bool}` or `{"ok": False, "error"}`; higher of `REASONS[reason]` and given priority; T7 dedupe by `(customer_id, order_id)` or `(customer_id, reason)` when no order; runs `triage_message` once when a triage model is set | T2, T4, T6, T7, X4 |
| `desk.get(ticket_id)` | ticket ID | Every T2 field as a dict, or `None` | T2 |
| `desk.for_customer(customer_id)` | customer ID | List of dicts with only `ticket_id`, `status`, `summary`, `order_id`, `staff_reply` | T10 |
| `desk.open_tickets()` | — | Tickets not `resolved`/`closed`, `urgent` first, then oldest first | T11 |
| `desk.set_status(ticket_id, status)` | ticket ID, new status | `{"ok": True}` or `{"ok": False, "error"}` when `MOVES` forbids it; logs `ticket_updated` | T3, T12 |
| `desk.reply(ticket_id, text)` | ticket ID, reply | Saves `staff_reply`, status becomes `waiting_on_customer` if `MOVES` allows | T11 |
| `desk.add_note(ticket_id, text)` | ticket ID, note | Appends masked note to `internal_note` | T7, T2 |
| `approve_refund_ticket(desk, store, ticket_id)` | desk, store, ticket ID | Calls `store.issue_refund` (R7–R13 rechecked); `{"ok": True, "refund_id", "amount"}` and ticket `resolved`, or `{"ok": False, "error"}` and nothing paid | T11, T13, R14 |
| `reject_refund_ticket(desk, ticket_id, reason)` | desk, ticket ID, reason | Saves reason as `staff_reply`, ticket `resolved`; no refund | T11 |
| `TicketTriage` | — | Pydantic model with exactly `category`, `priority`, `language`, `order_id`, `summary`, `needs_human` | R19 |
| `apply_priority_rules(triage, text)` | `TicketTriage`, message | New `TicketTriage` after R20–R23 in plain Python | R20–R23 |
| `triage_message(text, model)` | message, supplied model | Calls `model.with_structured_output(TicketTriage)` once, then `apply_priority_rules`; returns `TicketTriage` | X4, T6, R19–R23 |
| `make_customer_tools(store, desk, search, ...)` | deps | 8 JSON-string tools of `CUSTOMER_TOOL_NAMES`; real `request_refund`, `create_ticket`, `check_my_tickets`; `customer_id` only from `runtime.context.customer_id` | A3, A4, A7, T7, T8, T10, T13 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | deps | LangChain 1.x agent with 8 tools, `context_schema=CustomerContext`, guardrails (G1–G7, G9, no G8), `chat_flagged` on 3rd block and `tool_error` handover | T4, G13, G14 |
| `chat_once(agent, customer_id, chat_id, message)` | agent, IDs, message | `{"reply", "sources", "ticket": {"ticket_id","status"} or None}` from this turn only | A6, A9, T9 |
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | optional fakes/defaults | FastAPI app; defaults `desk` from `get_db_path()` | A8, T1 |
| `GET /api/health`, `POST /api/login`, `POST /api/logout` | as in Feature 5 | Unchanged (health 200, login token/name or 401, logout invalidates token) | A1, A2, A8, A10 |
| `POST /api/chat` | bearer token + `{"chat_id","message"}` | Pre-agent `detect_handover` + `desk.create`, 200 `{"chat_id","reply","sources","ticket"}`; reply ends with number, status and `"Our team replies within 24 hours."` when a ticket exists; 401 bad token | T4, T5, T9, T13 |
| `GET /api/tickets` | bearer token | 200 `{"tickets": [...]}` from `desk.for_customer(customer_id)`; 401 without token | T10, A10 |

## 5. Screens
- No web UI in Feature 6 (Feature 7). The "screens" are the staff terminal desk and the HTTP contract.
- Staff terminal commands (`uv run python -m copilot.cli ...`):
  - `staff tickets` — open tickets, urgent first then oldest first (T11).
  - `staff ticket T-0001` — all T2 fields, PII masked with R5 labels (T2, T11).
  - `staff reply T-0001 "Your rider is on the way"` — saves `staff_reply`, status → `waiting_on_customer` (T11).
  - `staff status T-0001 resolved` — changes status through `MOVES` (T3).
  - `staff approve T-0001` — `approve_refund_ticket`, rechecks R7–R13, pays or prints the refusal (T11, R14).
  - `staff reject T-0001 "reason"` — `reject_refund_ticket`, saves reason and resolves (T11).
  - `triage "message"` — offline check of `TicketTriage` from a scripted model (X4).
- "By hand, no AI" checks (Task 11): with a temporary `DB_PATH`, run the six `staff` commands, restart the process and confirm `T-0001`/`RF-0001` reload, confirm a second approve is refused, and inspect `logs/copilot.jsonl` for `customer_id` with no token or key.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_X2_small_refund_paid_without_staff_approval` | X2-a | `tests/test_tickets.py` |
| `test_X2_over_limit_needs_staff_review` | X2-b | `tests/test_tickets.py` |
| `test_X3_restart_reloads_tickets_and_refunds` | X3-a, T1-a | `tests/test_tickets.py` |
| `test_X3_b_store_without_db_path_stays_in_memory` | X3-b | `tests/test_tickets.py` |
| `test_X4_triage_message_called_once_with_passed_model` | X4-a, R19-a | `tests/test_tickets.py` |
| `test_X4_triage_failure_still_creates_ticket` | X4-b, T6-c | `tests/test_tickets.py` |
| `test_T2_summary_boundaries_1_and_200_refuses_0_and_201` | T2-a/b/c | `tests/test_tickets.py` |
| `test_T2_chat_summary_masked_then_capped_at_500` | T2-d, T12-b | `tests/test_tickets.py` |
| `test_T2_refund_ticket_stores_sku_and_amount` | T2-e | `tests/test_tickets.py` |
| `test_T3_all_nine_allowed_status_moves` | T3-a..i | `tests/test_tickets.py` |
| `test_T3_refuses_closed_to_open_and_open_to_closed` | T3-j/k | `tests/test_tickets.py` |
| `test_T4_reasons_and_detect_handover_order` | T4-a..e/h | `tests/test_tickets.py` |
| `test_T4_chat_flagged_and_tool_error_tickets` | T4-f/g | `tests/test_tickets.py` |
| `test_T5_exact_ten_phrases_and_no_false_positive` | T5-a/b | `tests/test_tickets.py` |
| `test_T6_triage_priority_higher_wins_and_fallback` | T6-a/b/c | `tests/test_tickets.py` |
| `test_R19_R20_R21_R22_R23_triage_rules` | R19-a, R20-a, R21-a, R22-a, R23-a | `tests/test_tickets.py` |
| `test_T7_one_open_ticket_per_order_or_reason_and_dedupe_note` | T7-a/b/c | `tests/test_tickets.py` |
| `test_T8_refused_ineligible_refund_creates_nothing` | T8-a, T8-f | `tests/test_tickets.py` |
| `test_T8_boundaries_999_1000_paid_1001_ticket` | T8-b/c/d/e | `tests/test_tickets.py` |
| `test_T9_chat_reply_and_body_have_number_status_and_24h_promise` | T9-a/b | `tests/test_tickets.py` |
| `test_T10_customer_sees_only_own_five_keys` | T10-a/b | `tests/test_tickets.py` |
| `test_T11_staff_cli_list_show_reply_status_approve_reject` | T11-a..g | `tests/test_tickets.py` |
| `test_T11_approve_twice_and_ineligible_at_approval_refused` | T11-f, edge cases | `tests/test_tickets.py` |
| `test_T12_new_log_events_customer_id_and_pii_masked` | T12-a/b | `tests/test_tickets.py` |
| `test_T13_customer_cannot_approve_or_change_status` | T13-a | `tests/test_tickets.py` |

All tests are offline: `TicketDesk(":memory:")`, `Store(db_path=tmp_path / "qb.db")`, `TestClient(create_app(...fakes...))`, `FakeChatModel` for structured triage, `fake_embeddings()` and `memory_vector_store()`. No test may write to the real `db/quickbasket.db`.

## 7. Risks
- **Feature 5 D1 test conflicts:** `test_A4f_degraded_ticket_and_refund_tools_fail_honestly`, `test_A8d_tickets_endpoint_d1_503`, `test_A9c_d1_handover_creates_no_ticket_and_no_promise` and `test_A12c_all_events_have_customer_id_no_tokens_or_fake_success` explicitly assert D1 interim behaviour; `_app` also passes `desk=None`. Ask the lead's approval before editing those tests (never weaken a guardrail).
- **Spec §7 open decisions:** dedupe priority escalation on a higher-priority reason, `ticket_created` on `existing: true`, triage defaults and failure handling need lead confirmation before Tasks 3 and 6 are coded; the spec's proposed defaults are followed unless the lead decides otherwise.
- **Double payment / stale approval:** ticket creation checks R7–R13 once, but approval may happen days later. Mitigation: `approve_refund_ticket` always calls `store.issue_refund` (R7–R13 + unique `(order_id, sku)`), refuses a resolved ticket and logs `refund_paid` only on success.
- **Privacy leaks:** `desk.for_customer` must return exactly the 5 T10 keys; `chat_summary` and notes are masked before truncation and never returned to customers; `staff ticket` masks PII on display.
- **Phase 1 regression (PH2-1):** `Store()` without `db_path` must stay in-memory, and Phase 1's `build_agent`, tools and G8 approval are unchanged. Mitigation: run full `uv run pytest` at Task 12.
- **Accidental DB writes in tests:** always inject `db_path` into `tmp_path`; never call `get_db_path()` inside a test. `.gitignore` already ignores `db/`.
- **Triage failure must not lose a ticket:** catch model/validation errors inside `desk.create`, log `error` with `customer_id`, and fall back to `category="other"` plus `REASONS[reason]`.

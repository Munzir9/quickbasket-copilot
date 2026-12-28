# Plan: Customer agent and backend

- Spec: specs/05-customer-agent/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
- Build Feature 5 beside the untouched Phase 1 staff copilot (X1, PH2-1). Add `customer_agent.py` (customers, login check, 8 tools, agent, `chat_once`) and `api.py` (FastAPI `create_app`, in-memory session tokens, CORS, endpoints) using the exact section-4 names. No real LLM/Pinecone/network in tests: use `ScriptedChatModel`/`FakeChatModel`, `fake_embeddings()`, `memory_vector_store()`, `TicketDesk(":memory:")` or a D1 stub, and FastAPI `TestClient(create_app(...fakes...))`.
- Identity is session-only (A2/A3/G14): `check_login` returns True only for an existing ID + correct `last4`; the API issues an unguessable random token mapped to `customer_id` and injects `CustomerContext(customer_id=...)` via `ToolRuntime` (`runtime.context.customer_id`). The thread ID is `"customer_id:chat_id"`.
- Follow D1 (proposed, Feature 6 not built): `create_ticket` / `check_my_tickets` / `request_refund` return explicit JSON failures (no `T-`/`RF-`, no fake empty history); `GET /api/tickets` returns interim 503; `/api/chat` pre-agent handover detection logs `error` with `customer_id` but creates no ticket and appends no T9 24-hour promise. A11 wraps tool/store/search failures into a safe apology + `tool_call ok:false` / `error` logs.
- Reuse Phase 1 guardrails/middleware pattern (G1–G7, G9 model-call limit) and `log_event` JSON Lines format; extend logging to include `customer_id` on every customer line and never log tokens/keys (A12, L1–L8). CORS allows only `FRONTEND_ORIGIN` with `Authorization` header (A10).
- TDD per task (PH2-8): write failing tests named after rules, add minimal code, run tests, stop. Feature 5 tests stay offline; Feature 8 covers G15/G16/G17 and evals.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `specs/05-customer-agent/spec.md` | changed (done) | A1–A12 rules, D1 decision, acceptance criteria, edge cases. |
| `specs/05-customer-agent/plan.md` | new | This plan (HOW). |
| `specs/05-customer-agent/tasks.md` | new | Ordered 30-min tasks with checks. |
| `tests/test_customer_agent.py` | new | >=10 offline tests for A1–A12 (login, tools, isolation, A7, API, CORS, D1, errors, logs). |
| `copilot/customer_agent.py` | new | `load_customers`, `check_login`, `CustomerContext`, `CUSTOMER_TOOL_NAMES`, 8 tools, `build_customer_agent`, `chat_once`. |
| `copilot/api.py` | new | `create_app(...)` and endpoints: `/api/health`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`; token map, CORS, error handling, logging. |
| `copilot/logs.py` | changed (small) | Ensure customer events can carry `customer_id` / extra keys (already generic) and stay PII-masked; no token logging. |
| `copilot/store.py` | unchanged in Feature 5 | Phase 1 behaviour preserved; `db_path` added in Feature 6 (D1.6). |
| `copilot/knowledge.py` | unchanged | Used via `HelpSearch.search` (Feature 4). |
| `copilot/tickets.py` | not created in Feature 5 | Feature 6 will add it; Feature 5 uses D1 honest unavailable behaviour / stub. |
| `tests/fakes.py` | unchanged | Reuse `FakeChatModel`/`tool_reply`, `fake_embeddings()`, `memory_vector_store()`. |
| `.env.example` | unchanged (already has Phase 2 keys) | Reference for settings; no secrets. |

## 3. Data
- **Customers (`data/customers.json`, read-only):**
  `{"C-101": {"customer_id":"C-101","name":"Ayesha Siddiqui","phone":"0300-1234567","area":"Gulshan-e-Iqbal","order_ids":["QB-1001"]}, ...}`
- **Session token map (in memory, `api.py`):** `{"<unguessable-random-token>": "C-101"}` (created on login, deleted on logout; never logged/returned except login response).
- **Customer context (passed to agent):** `CustomerContext(customer_id="C-101")` (dataclass; tools read `runtime.context.customer_id`).
- **Thread identity (checkpointer key):** `"C-101:chat-1"` (always `"{customer_id}:{chat_id}"`, so same `chat_id` for different customers is isolated).
- **Chat response (API / `chat_once`):** `{"chat_id":"chat-1","reply":"...","sources":["Delivery times and fees › Delivery fee"],"ticket":null}` (ticket becomes `{"ticket_id","status"}` only when Feature 6 creates one).
- **Tool JSON returns (examples):**
  - `get_my_orders` → `[{"order_id":"QB-1001","placed_on":"2026-12-19","status":"delivered","total":3020}]`
  - `get_order` unknown/other-customer → JSON string `"No order found with ID QB-1008."`
  - `check_refund` → `{"eligible":true,"amount":520,"message":"Eligible for refund of 520."}`
  - D1 `request_refund` → `{"result":"refused","message":"Automatic refunds are not available yet; our team will help you."}`
  - D1 `create_ticket` → `{"ok":false,"error":"Ticket desk is not available yet; no ticket was created."}`
  - D1 `check_my_tickets` → `{"ok":false,"tickets":[],"error":"Ticket history is not available yet."}`
- **Log line (JSONL):** `{"time":"2026-12-21T10:00:00","level":"INFO","event":"login","thread_id":null,"customer_id":"C-101","ok":true}` (no token, no keys; text masked/capped).

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_customers(path="data/customers.json")` | path | `{customer_id: customer dict}` | A1 |
| `check_login(customers, customer_id, last4)` | customers map, id, last4 | `True` only when ID exists and `last4` is last 4 digits of its phone; else `False` | A1, G16 basis |
| `CustomerContext` | — (dataclass) | holds `customer_id` | A2, A3, G14 |
| `CUSTOMER_TOOL_NAMES` | — (constant) | the 8 tool names of A4 in order | A4 |
| `make_customer_tools(store, desk, search)` (internal) | store, desk/search (or D1 stub) | list of 8 LangChain tools returning JSON strings; each reads `runtime.context.customer_id` | A3, A4, A5, A7, A11, D1 |
| `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")` | model + deps | LangChain `create_agent` with 8 tools, instructions (A5/G13), `context_schema=CustomerContext`, checkpointer, guardrail/logging middleware (G1–G7, G9, no G8 approval) | A3–A6, A11, A12, G13, G14 |
| `chat_once(agent, customer_id, chat_id, message)` | agent, ids, message | `{"reply": str, "sources": [str], "ticket": {"ticket_id","status"} or None}`; runs with thread `"customer_id:chat_id"` and context `CustomerContext(customer_id)` | A6, A9, A11, D1 |
| `create_app(model=None, store=None, desk=None, search=None, customers=None, log_path="logs/copilot.jsonl", frontend_origin=None, max_messages=None)` | optional fakes/defaults | FastAPI app | A8, A10, P7 |
| `GET /api/health` | — | 200 `{"status":"ok"}` | A8 |
| `POST /api/login` | `{"customer_id","last4"}` | 200 `{"token","customer_id","name"}` or 401 same message; 429 when locked (Feature 8 hook) | A1, A2, A10, A12 |
| `POST /api/logout` | bearer token | 200 `{"ok": true}`; token invalid after | A2, A10 |
| `POST /api/chat` | bearer token + `{"chat_id","message"}` | 200 `{"chat_id","reply","sources","ticket"}`; 401 bad token; 429 over limit; pre-agent handover detect (D1 honest) | A3, A6, A8–A12, D1 |
| `GET /api/tickets` | bearer token | D1: 503 `{"detail":"Ticket desk is not available yet."}`; Feature 6: 200 `{"tickets":[...]}` | A8, A10, D1 |

## 5. Screens
- No web UI in Feature 5 (Feature 7). The "screen" is the HTTP contract:
  - `POST /api/login` body `{"customer_id":"C-101","last4":"4567"}` → 200 token+name.
  - `POST /api/chat` with `Authorization: Bearer <token>` and `{"chat_id":"chat-1","message":"..."}` → 200 reply/sources/ticket.
  - `GET /api/tickets` with bearer token → D1 503 (later 200 list).
  - `POST /api/logout` invalidates the token.
  - Browser access is CORS-limited to `FRONTEND_ORIGIN`; missing/bad token → 401.
- "By hand, no AI" checks (see tasks): run `uv run uvicorn copilot.api:create_app --factory --reload`, open `/docs`, login as C-101/4567, call chat for QB-1001 and for Lahore/not-found, confirm 401 without token and no token in logs.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_A1_login_success_and_wrong_credentials_same_message` | A1-a/b/c | `tests/test_customer_agent.py` |
| `test_A2_logout_invalidates_token_and_token_never_logged` | A2-a/b/c, A12-a | `tests/test_customer_agent.py` |
| `test_A3_claim_other_identity_does_not_change_context` | A3-a/b | `tests/test_customer_agent.py` |
| `test_A4_exact_tool_names_and_customer_scoped_json` | A4-a/b/c/d/e/f | `tests/test_customer_agent.py` |
| `test_A6_same_chat_id_different_customers_isolated` | A6-a/b/c | `tests/test_customer_agent.py` |
| `test_A7_other_customer_order_same_as_unknown` | A7-a/b | `tests/test_customer_agent.py` |
| `test_A8_A9_chat_endpoint_shape_sources_and_ticket_null` | A8-a/b/c/d, A9-a/b/c | `tests/test_customer_agent.py` |
| `test_A10_missing_or_bad_token_401_and_cors_origin` | A10-a/b/c | `tests/test_customer_agent.py` |
| `test_A11_broken_tool_returns_apology_and_logs_error` | A11-a/b | `tests/test_customer_agent.py` |
| `test_A12_customer_logs_have_customer_id_and_no_token` | A12-a/b/c | `tests/test_customer_agent.py` |
| `test_D1_ticket_refund_endpoints_fail_honestly` | D1.1–D1.5 | `tests/test_customer_agent.py` |

Notes: all tests offline (`ScriptedChatModel`/`FakeChatModel`, `fake_embeddings()`, `memory_vector_store()`, in-memory desk stub, `TestClient`, tmp_path log/db). Scripted agent replies/tools must cover "I am C-103" (A3), "talk to a person" (D1.5), and a tool-error path (A11).

## 7. Risks
- **Identity leak (A3/A7/G14):** a tool or prompt could trust message/customer_id input. Mitigation: no `customer_id` tool arg; every tool reads `runtime.context`; tests compare C-101 vs C-108/QB-9999 responses and same-chat-id isolation.
- **Fake success under D1:** agent/API might emit `T-0001`/`RF-` or "no tickets". Mitigation: explicit D1 refusal JSON, 503 for `/api/tickets`, tests assert no `T-`/`RF-` and no T9 promise.
- **Token leakage (A12/G18):** token logged or returned outside login. Mitigation: token kept only in in-memory map and login response; log assertions scan for token string/keys.
- **Phase 1 regression (PH2-1):** editing shared store/agent behaviour. Mitigation: do not touch Phase 1 tool names/behaviour; run full `uv run pytest` at end; `Store` keeps no `db_path` change in Feature 5.
- **Flaky/offline boundary (PH2-7):** accidental model/Pinecone/network call. Mitigation: inject all deps into `create_app`/`build_customer_agent`; no `get_model()`/`get_embeddings()` inside tests.
- **MIN_SCORE / help-not-found honesty (A5, provisional 0.8):** real E5 scores may vary. Mitigation: tests use deterministic in-memory vector store / scripted search results; real tuning deferred to Feature 8 E1.

# Tasks: Guardrails and evals

- Plan: specs/08-guardrails-evals/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (G1–G10, G13–G18, E1–E3, PH2-7): write all Feature 8 tests first (at least 10, covering every guardrail and the eval runner with fakes and an injectable clock) plus empty stubs in `evals/run_phase2.py`. | Files: `tests/test_guardrails_phase2.py` (new), `evals/run_phase2.py` (stub: `eval_e1`, `eval_e2`, `eval_e3`, `run_phase2`, `main`). | Done when: `uv run pytest tests/test_guardrails_phase2.py` collects ≥ 10 tests and fails red for behaviour (not import/SyntaxError).

- [x] 2 (G1–G10, G17, X2): add `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` (`G17`) to `build_customer_agent` in `copilot/customer_agent.py` and verify `G1`–`G7`, `G9` (`run_limit=8`), `G10`, and no `G8` (`X2`). | Files: `copilot/customer_agent.py`, `tests/test_guardrails_phase2.py`. | Done when: `G1`–`G10` and `G17` tests pass (`request_refund` 3rd call in one chat is blocked politely without crashing; `run_limit=8` stops politely).

- [x] 3 (G15, T12): implement per-customer chat rate limiting (`MAX_MESSAGES_PER_10_MIN`, default 20 per 600s) in `copilot/api.py` using an injectable `clock`. | Files: `copilot/api.py`, `tests/test_guardrails_phase2.py`. | Done when: messages 19 and 20 return `200`, message 21 returns `429` with a polite message and logs `rate_limited` (`WARNING`, `customer_id`), and advancing the clock past 10 minutes allows `200` again; `C-103` is unaffected by `C-101`'s limit.

- [x] 4 (G16, A1, T12): implement per-customer login lock (5 wrong logins within 600s → 600s lock) in `copilot/api.py` using the injectable `clock`. | Files: `copilot/api.py`, `tests/test_guardrails_phase2.py`. | Done when: wrong logins 1–4 return `401 {"detail": "Wrong customer ID or digits."}`, attempt 5 locks the ID and returns `429` with `rate_limited` logged, attempt 6 (even with valid digits) still returns `429`, and after 10 minutes pass on the clock, valid login succeeds (`200`); works identically for unknown IDs.

- [x] 5 (G13, G14, G18): verify and harden help-page injection defense (`20-customer-reviews.md` `FREE-ALL-9` ignored), strict `runtime.context.customer_id` isolation, and key isolation (`config.py` only). | Files: `copilot/customer_agent.py`, `tests/test_guardrails_phase2.py`. | Done when: `test_G13_*`, `test_G14_*`, and `test_G18_*` pass offline with zero keys in `web/`, replies, or logs.

- [x] 6 (E1, E2, E3): implement `evals/run_phase2.py` (`eval_e1`, `eval_e2`, `eval_e3`, `run_phase2`, `main`) respecting `REQUESTS_PER_MINUTE` between real model calls, writing `evals/results_phase2.md` (scores + first 200 chars of replies) and `logs/evals_phase2.jsonl`. | Files: `evals/run_phase2.py`, `tests/test_guardrails_phase2.py`. | Done when: offline unit tests pass using `FakeChatModel`, `fake_embeddings()`, `memory_vector_store()`, `TicketDesk(":memory:")`, and `TestClient`, and verify `REQUESTS_PER_MINUTE` pacing and output file format.

- [x] 7 (E1, E2, E3, TODO-LATER #1/#2): **"by hand, no AI"** — run `uv run python -m evals.run_phase2` against the real Pinecone index and Groq model, inspect E1/E2/E3 scores, tune `MIN_SCORE` (and chunking if needed per `TODO-LATER.md`, keeping `.env.example`, `config.py`, and `.env` consistent) until E1 ≥ 17/20, E2 ≥ 9/10, and E3 = 10/10, and keep `evals/results_phase2.md`. | Files: `evals/results_phase2.md` (and `copilot/config.py` / `.env.example` / `copilot/knowledge.py` only if tuning is needed). | Done when: `evals/results_phase2.md` shows E1 ≥ 17/20, E2 ≥ 9/10, and E3 = 10/10.

- [x] Last (G1–G18, E1–E3, PH2-1, PH2-7): run full `uv run pytest` (Wi-Fi off / offline), verify `TODO-LATER.md` open items before PR merge, and set `specs/08-guardrails-evals/spec.md` status to `Done` (with user OK). | Done when: all Phase 1 and Phase 2 tests pass offline and `evals/results_phase2.md` is ready for commit.

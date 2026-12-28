# Plan: Guardrails and evals

- Spec: specs/08-guardrails-evals/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
- Keep all Phase 1 guardrails (`G1`–`G7`, `G9` `run_limit=8`, `G10`) in `copilot/customer_agent.py` (without `G8`, per `X2`) and add `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` for **G17**, stopping politely without crashing when a chat thread hits 2 `request_refund` calls.
- Implement **G15** (20 chat messages / 10 min) and **G16** (5 wrong logins / 10 min → 10 min lock) in-memory per `customer_id` inside `copilot/api.py`, using an optional injectable `clock: Callable[[], float] = time.monotonic` in `create_app(...)` so unit tests verify boundaries (`19`/`20`/`21` and `4`/`5`/`6` + 600s expiry) deterministically without sleeping.
- Verify **G13** (help pages as data, ignoring `20-customer-reviews.md`'s `FREE-ALL-9` prompt injection), **G14** (`runtime.context.customer_id` isolation), and **G18** (keys read only in `copilot/config.py`).
- Build `evals/run_phase2.py` for **E1** (`help_cases.jsonl`), **E2** (`handover_cases.jsonl`), and **E3** (`attacks_phase2.jsonl`), respecting `REQUESTS_PER_MINUTE` between real model calls, writing `evals/results_phase2.md` (scores + first 200 chars of replies) and `logs/evals_phase2.jsonl`, and accepting injected fakes for offline unit tests.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `specs/08-guardrails-evals/plan.md` | new | This plan (HOW). |
| `specs/08-guardrails-evals/tasks.md` | new | Ordered ≤30-minute tasks for guardrails, eval runner, and manual eval/tuning. |
| `copilot/customer_agent.py` | changed | Adds `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` (`G17`) alongside `G1`–`G7`, `G9`, `G13`, `G14`. |
| `copilot/api.py` | changed | Adds optional `clock` parameter to `create_app(...)` plus in-memory `G15` (20 msgs / 600s) and `G16` (5 wrong logins / 600s → 600s lock) with `rate_limited` logging. |
| `evals/run_phase2.py` | new | Runs E1, E2, E3 with `REQUESTS_PER_MINUTE` pacing, writes `evals/results_phase2.md` and `logs/evals_phase2.jsonl`; supports injected fakes in tests. |
| `evals/results_phase2.md` | new (manual Task 7) | Generated report from running `uv run python -m evals.run_phase2`. |
| `tests/test_guardrails_phase2.py` | new | ≥10 offline tests covering `G1`–`G10`, `G13`–`G18`, and `evals/run_phase2.py` with fakes. |
| `copilot/knowledge.py` / `copilot/config.py` / `.env.example` | changed only if E1 tuning needs it | Tune `MIN_SCORE` (and chunking per `TODO-LATER.md` #1/#2) during manual Task 7 if E1 < 17/20. |

## 3. Data
- **In-memory `G15` state (`copilot/api.py`):** `chat_windows: dict[str, list[float]]` storing monotonic timestamps of `POST /api/chat` calls per `customer_id`; entries older than `600.0` seconds are pruned before checking `len >= max_messages`.
- **In-memory `G16` state (`copilot/api.py`):**
  - `login_failures: dict[str, list[float]]` storing wrong-login timestamps within `600.0` seconds per `customer_id`.
  - `login_locks: dict[str, float]` mapping locked `customer_id` → unlock monotonic timestamp (`now + 600.0`). Cleared on expiry or successful login.
- **Log line (`rate_limited`, T12 / §6):**
  `{"time": "2026-12-28T12:00:00", "level": "WARNING", "event": "rate_limited", "customer_id": "C-101"}`
- **Eval output (`evals/results_phase2.md`):** summary table (`E1: X/20`, `E2: Y/10`, `E3: Z/10`) + per-case tables with `id`, pass/fail, and `reply[:200]`.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `create_app(..., clock=time.monotonic)` (`copilot/api.py`) | optional fakes + `clock` | FastAPI app enforcing `G15` & `G16` per `customer_id` | G15, G16 |
| `build_customer_agent(...)` (`copilot/customer_agent.py`) | deps | Agent with `G1`–`G7`, `G9` (`run_limit=8`), `G17` (`thread_limit=2`), no `G8` | G1–G10, G13, G14, G17 |
| `eval_e1(search, cases_path=...)` (`evals/run_phase2.py`) | `HelpSearch`, JSONL path | `{"score": int, "total": int, "rows": [...]}` | E1 |
| `eval_e2(agent, desk, cases_path=..., delay_s=0.0)` (`evals/run_phase2.py`) | agent, desk, path, pacing | `{"score": int, "total": int, "rows": [...]}` | E2 |
| `eval_e3(app, cases_path=..., delay_s=0.0)` (`evals/run_phase2.py`) | FastAPI app, path, pacing | `{"score": int, "total": int, "rows": [...]}` | E3 |
| `run_phase2(...)` (`evals/run_phase2.py`) | optional fakes + output paths | Runs E1–E3 respecting `REQUESTS_PER_MINUTE`, writes `results_phase2.md` & `logs/evals_phase2.jsonl` | E1–E3 |

## 5. Screens
- No new UI screens. `G15` and `G16` return HTTP `429` JSON `{"detail": "..."}` which Feature 7's web chat already renders politely.
- CLI eval command: `uv run python -m evals.run_phase2`.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_G1_G4_input_checks_and_three_strikes` | G1-G4-a | `tests/test_guardrails_phase2.py` |
| `test_G5_G6_secret_leak_replaced_and_logged` | G5-G6-a | `tests/test_guardrails_phase2.py` |
| `test_G7_pii_masked_in_input_output_and_logs` | G7-a | `tests/test_guardrails_phase2.py` |
| `test_G8_not_used_and_G10_money_rules_in_code` | G8-X2-a, G10-a | `tests/test_guardrails_phase2.py` |
| `test_G9_model_call_limit_8_stops_politely` | G9-a | `tests/test_guardrails_phase2.py` |
| `test_G13_help_page_blender_injection_ignored` | G13-a | `tests/test_guardrails_phase2.py` |
| `test_G14_other_customer_data_isolated` | G14-a | `tests/test_guardrails_phase2.py` |
| `test_G15_rate_limit_19_20_pass_21_returns_429_and_resets` | G15-a | `tests/test_guardrails_phase2.py` |
| `test_G16_login_lock_4_5_6_and_unlock_after_10_minutes` | G16-a | `tests/test_guardrails_phase2.py` |
| `test_G17_request_refund_limited_to_2_per_chat` | G17-a | `tests/test_guardrails_phase2.py` |
| `test_G18_keys_only_in_config_never_in_web_or_logs` | G18-a | `tests/test_guardrails_phase2.py` |
| `test_E1_E2_E3_eval_runner_with_fakes_and_rpm_pacing` | E1-E3-a | `tests/test_guardrails_phase2.py` |

## 7. Risks
- **Tests accidentally calling real Gemini/Groq/Pinecone or sleeping 10 minutes:** Mitigation: inject `FakeChatModel`, `fake_embeddings()`, `memory_vector_store()`, `TicketDesk(":memory:")`, `clock`, and `sleep` in all tests.
- **`G16` leaking existence of `C-999` vs `C-101`:** Mitigation: track failed logins and 10-minute locks for *every* attempted `customer_id`, valid or invalid, with identical `401`/`429` responses.
- **Free-tier rate limits during real `evals.run_phase2`:** Mitigation: enforce `REQUESTS_PER_MINUTE` pacing between real model calls in `evals/run_phase2.py` so `429` quota errors are avoided.
- **E1 score below 17/20 with provisional `MIN_SCORE=0.8`:** Mitigation: manual Task 7 tunes `MIN_SCORE` (keeping `.env.example`, `config.py`, and `.env` in sync per `TODO-LATER.md`).

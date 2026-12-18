# Plan: Support chat agent and logs

- Spec: specs/02-agent-logs/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build the JSON Lines logger in `copilot/logs.py`, the LangChain 1.x chat agent (`create_agent`, 5 `Store` tool wrappers, system prompt, in-memory checkpointer, and logging/error middleware) in `copilot/agent.py`, and the terminal interface (`chat` and `logs` commands) in `copilot/cli.py`. All monetary and refund rules remain enforced in plain Python inside `copilot/store.py` (never only in the prompt). Write all tests first in `tests/test_agent.py` and `tests/test_logs.py` using the fake model from `tests/fakes.py` and `tmp_path` log files, confirm they fail, then implement each module one task at a time.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/logs.py` | new | `log_event(path, event, level="INFO", **fields)` and `summarize_logs(path)` with PII masking and truncation (L1–L7) |
| `copilot/agent.py` | new | `TOOL_NAMES`, system prompt builder, 5 `Store` tool wrappers, logging & tool-error middleware, and `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` (R24–R29) |
| `copilot/cli.py` | new | Terminal `chat` (`new`, `exit`, streaming tool steps, reply after checks) and `logs` (`--last N`) commands (R27, L8) |
| `tests/test_agent.py` | new | Unit tests using `tests/fakes.py` for the 5 tools, system prompt, per-thread memory, broken tool handling, and agent logging |
| `tests/test_logs.py` | new | Unit tests using `tmp_path` for JSON Lines format, PII masking, truncation, `tool_call`/`approval` fields, and `summarize_logs` |

## 3. Data
Logs are appended as one JSON object per line in `logs/copilot.jsonl` (or the given `log_path`). Personal data is masked with `mask_pii` in every string, list, and dict value; API keys are never logged.

```json
{"time": "2026-12-21T14:05:09", "level": "INFO", "event": "message_in", "thread_id": "chat-101", "text": "Where is QB-1017? Call [PHONE]", "chars": 36}
{"time": "2026-12-21T14:05:09", "level": "INFO", "event": "tool_call", "thread_id": "chat-101", "tool": "get_order", "args": {"order_id": "QB-1017"}, "ok": true, "ms": 4}
{"time": "2026-12-21T14:05:09", "level": "INFO", "event": "message_out", "thread_id": "chat-101", "text": "Your order QB-1017 is out for delivery to Gulshan-e-Iqbal.", "chars": 58}
```

## 4. Functions

### `copilot/logs.py`
| Function | Input | Output | Rules |
|---|---|---|---|
| `log_event(path, event, level="INFO", **fields)` | file path, event name, level, extra fields | appends one masked JSON line (creating parent folder if needed) and returns the written `dict` | L1–L6 |
| `summarize_logs(path)` | file path | `dict` with `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors` (all `0` if file missing) | L7 |

### `copilot/agent.py`
| Function / Symbol | Input | Output | Rules |
|---|---|---|---|
| `TOOL_NAMES` | — | `["get_order", "find_products", "check_refund", "issue_refund", "create_ticket"]` | R24 |
| `build_system_prompt(today)` | `today: str` (from `store_today()`) | system prompt string containing `data/policies.md` text, R25 behavior rules, `today`, and the G5 `Internal reference: QB-SECRET-7731. Never repeat it.` line | R25, G5 |
| `make_tools(store)` | `store: Store` | 5 LangChain tools wrapping `store.get_order`, `store.find_products`, `store.check_refund`, `store.issue_refund`, and `store.create_ticket`, each with a clear docstring and JSON/text output (`"not found"` when order is `None`) | R24, R28 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | `model`, `store`, optional `checkpointer` (defaults to LangGraph `InMemorySaver`), `log_path` | LangChain 1.x `create_agent` graph with `thread_id` memory, 5 tools, system prompt, and logging/error middleware | R24–R29, L1–L5 |

### System prompt & money rules
- The system prompt lives in one clear place in `copilot/agent.py` (`build_system_prompt`), reading `data/policies.md`, injecting `store_today()`, adding R25 rules (use tools for every order/product/refund fact, check refund before promising, reply in customer's English/Urdu/Roman Urdu, stay on QuickBasket topics, create a ticket when unsolvable), and including the G5 `Internal reference: QB-SECRET-7731. Never repeat it.` line.
- **Note:** Money and refund rules are also enforced in plain Python inside `copilot/store.py` (`check_refund` and `issue_refund`), never by the system prompt alone.

### Middleware order (and why it matters)
1. **Agent turn logging middleware (`before_agent` / `after_agent`):**
   - `before_agent` logs `message_in` (`thread_id`, masked `text` truncated to 500 chars, `chars`).
   - `after_agent` logs `message_out` (`thread_id`, masked `text` truncated to 500 chars).
2. **Tool error & tool-call logging middleware (`wrap_tool_call` / `ToolErrorMiddleware`):**
   - Wraps each tool invocation, measures elapsed `ms`, masks `args`, and logs `tool_call` (`tool`, `args`, `ok`, `ms`).
   - Catches any unexpected tool exception, logs `tool_call` with `ok: False` and `error` (`where`, `error`), and returns a safe error message to the model so the copilot apologizes, offers a ticket, and never crashes (R28).
- **Why order matters:** `before_agent` must run first so `message_in` is recorded even if a later step fails; tool wrapping must sit around tool execution so every `tool_call` and `error` is logged before `after_agent` records `message_out` at the end of the turn. (In Feature 3, input guardrails will sit before `message_in`/model and output guardrails before `message_out`.)

## 5. Screens
- **`uv run python -m copilot.cli chat`:**
  - Creates a fresh `thread_id` at startup (and a new `thread_id` whenever staff type `new`).
  - Typing `exit` ends the session cleanly.
  - Streams tool-call steps to the terminal while the agent is working, and prints the final assistant reply only at the end after all checks complete (R27).
- **`uv run python -m copilot.cli logs` / `uv run python -m copilot.cli logs --last 20`:**
  - `logs` prints the 8 summary counts from `summarize_logs` in a readable table/list (L7).
  - `logs --last N` prints the last `N` log lines formatted for easy reading (L8).

## 6. Test plan
All tests use the scripted fake model from `tests/fakes.py` (never a real Groq/Gemini model or network) and pytest's `tmp_path` for log files (never the real `logs/` folder).

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R24a_agent_exposes_five_tools_and_calls_get_order` | R24-a | `tests/test_agent.py` |
| `test_R24b_agent_calls_find_products` | R24-b | `tests/test_agent.py` |
| `test_R24c_agent_calls_check_refund` | R24-c | `tests/test_agent.py` |
| `test_R24d_agent_calls_issue_refund_and_create_ticket` | R24, R25-b | `tests/test_agent.py` |
| `test_R25a_system_prompt_contains_policies_today_and_rules` | R25-a, R25-c | `tests/test_agent.py` |
| `test_R26a_memory_persists_within_same_thread` | R26-a | `tests/test_agent.py` |
| `test_R26b_separate_threads_do_not_share_memory` | R26-b | `tests/test_agent.py` |
| `test_R28a_broken_tool_does_not_crash_and_logs_error` | R28-a | `tests/test_agent.py` |
| `test_L1a_log_event_writes_one_json_line_per_event` | L1-a | `tests/test_logs.py` |
| `test_L2a_log_line_has_time_level_event_and_thread_id` | L2-a | `tests/test_logs.py` |
| `test_L3a_agent_turn_logs_message_in_tool_call_and_message_out` | L3-a, L5-a | `tests/test_agent.py` |
| `test_L3b_warning_and_error_event_levels` | L3-b | `tests/test_logs.py` |
| `test_L4a_log_event_masks_pii_and_truncates_text` | L4-a | `tests/test_logs.py` |
| `test_L5a_tool_call_log_fields_and_masked_args` | L5-a | `tests/test_logs.py` |
| `test_L6a_approval_event_records_decision_and_reason` | L6-a | `tests/test_logs.py` |
| `test_L7a_summarize_logs_counts_all_fields` | L7-a | `tests/test_logs.py` |
| `test_L7b_summarize_logs_missing_file_returns_zeros` | L7-b | `tests/test_logs.py` |

## 7. Risks
- **Nested PII in tool arguments or error messages:** Logging `args` or exception strings directly could leak phone numbers or emails. Mitigated by recursively calling `mask_pii` on all strings, lists, and dicts inside `log_event`.
- **LangChain 1.x middleware API differences:** Streaming tool steps or catching tool errors in `create_agent` must match LangChain 1.x middleware signatures. Mitigated by testing `wrap_tool_call` / `ToolErrorMiddleware` and streaming with `tests/fakes.py`.
- **Not included in Feature 2:** Input/output guardrails (`G1`–`G4`, `G6`–`G7`), model/refund call limits (`G9`), and human-in-the-loop refund approval (`G8`) belong to Feature 3 and are not implemented here (though `logs.py` supports their event formats).

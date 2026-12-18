# Tasks: Support chat agent and logs

- Plan: specs/02-agent-logs/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (R24–R29, L1–L7): Write unit tests for agent tools, memory, system prompt, broken-tool handling, and JSONL logging/summary (at least 8 tests using `tests/fakes.py` and `tmp_path`) | Files: `tests/test_agent.py`, `tests/test_logs.py` | Done when: `uv run pytest tests/test_agent.py tests/test_logs.py` runs all tests and they fail (no feature code yet)
- [ ] 2 (L1–L7): Implement `log_event(path, event, level="INFO", **fields)` and `summarize_logs(path)` with recursive PII masking and text truncation | Files: `copilot/logs.py` | Done when: all tests in `tests/test_logs.py` pass
- [ ] 3 (R24, R25, R29): Implement `TOOL_NAMES`, `build_system_prompt(today)` (with `data/policies.md`, R25 rules, `store_today()`, and G5 reference line), and the 5 `Store` tool wrappers with clear docstrings | Files: `copilot/agent.py` | Done when: tool wrapper and system-prompt tests in `tests/test_agent.py` pass
- [ ] 4 (R26, R28, L2, L3, L5): Implement `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` using `create_agent`, `InMemorySaver`, logging middleware (`message_in`, `tool_call`, `message_out`), and broken-tool error handling | Files: `copilot/agent.py` | Done when: all tests in `tests/test_agent.py` pass
- [ ] 5 (R27, L8): Implement the terminal CLI `chat` (`new`, `exit`, streaming tool steps, printing reply at the end) and `logs` (`--last N`) commands | Files: `copilot/cli.py` | Done when: `uv run python -m copilot.cli --help` and `uv run python -m copilot.cli logs` run without errors
- [ ] 6 (R27, L8): Hand try (do by hand, no AI) — run `uv run python -m copilot.cli chat` for the 5-step chat (`QB-1005`, `QB-1017`, follow-up memory, `new`, `exit`), then run `uv run python -m copilot.cli logs` and `uv run python -m copilot.cli logs --last 20` | Files: `copilot/cli.py` | Done when: tool steps stream, replies print at the end, `new` resets memory, and logs show masked entries and summary
- [ ] Last: run `uv run pytest`, set the spec status to Done | Done when: all tests are green

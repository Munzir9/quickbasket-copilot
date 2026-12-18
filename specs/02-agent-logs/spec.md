# Spec: Support chat agent and logs

- Feature: 02 Support chat agent and logs
- Status: Checked
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket's support staff need an AI chat copilot that answers customer questions using real store tools, follows store policies, remembers the current conversation, and logs every interaction safely without exposing personal data or API keys. Staff also need to view log summaries and recent events from the terminal to monitor activity, spot issues, and audit refunds.

## 2. User stories
- As a support staff member, I want the copilot to look up orders, search products, check refunds, issue refunds (with my approval), and create tickets using real store data, so that customers receive accurate answers.
- As a support staff member, I want the copilot to remember the current chat, isolate separate chats, and let me start a new chat or exit from the terminal, so that I can handle multiple customers cleanly.
- As a support staff member, I want every chat event, tool call, staff approval, block, and error logged in a structured format with personal data masked, so that we can audit activity and view summaries in the terminal.

## 3. Rules
- **R24:** The copilot has exactly 5 tools: `get_order` (looks up an order per R1–R4, no approval), `find_products` (searches products per R6, no approval), `check_refund` (checks refund eligibility and amount per R7–R13, no approval), `issue_refund` (issues a refund for one item line per R14, requires staff approval), and `create_ticket` (creates a staff ticket per R15–R17, no approval).
- **R25:** The copilot's instructions include QuickBasket's store policies and behavior rules: use tools for every order, product, or refund fact and never invent facts; check refund eligibility before promising a refund; reply in the customer's language (English, Urdu, or Roman Urdu); talk only about QuickBasket topics; and create a ticket when it cannot solve a problem.
- **R26:** The copilot remembers earlier messages within the same chat, while different chats share nothing. Staff can start a new chat at any time.
- **R27:** Staff chat with the copilot in the terminal. While working, it displays which tools it is using, and prints the final reply only after all safety checks have run. Typing `new` starts a new chat; typing `exit` ends the session.
- **R28:** If a tool fails with an error, the copilot apologizes, offers to create a ticket, and continues the chat without crashing.
- **R29:** The AI model is chosen in settings (never hardcoded in code), and the API key is never stored in code.
- **L1:** All log events are written to one log file, one JSON object per line (JSON Lines format).
- **L2:** Every log line includes the timestamp (ISO format), log level (`INFO`, `WARNING`, or `ERROR`), event name, and chat ID (when in a chat).
- **L3:** Supported events and levels: `message_in` (`INFO`), `message_out` (`INFO`, including blocked-message replies), `tool_call` (`INFO`), `approval` (`INFO`), `guardrail_blocked` (`WARNING`), `prompt_leak_blocked` (`WARNING`), `chat_flagged` (`WARNING`), and `error` (`ERROR`).
- **L4:** Personal data is masked in every log line (using R5 labels, including inside nested structures). The API key is never logged. Logged message text is truncated to at most 500 characters (and blocked message text to at most 200 characters).
- **L5:** Each `tool_call` log entry records the tool name, its masked inputs, whether it succeeded (`ok`), and how long it took (`ms`).
- **L6:** Staff approval decisions are logged as `approval` events with the tool name, decision (`approve`, `reject`, or `auto`), and reason.
- **L7:** A log summary counts: `messages_in`, `messages_out`, `tool_calls`, `tool_errors` (tool calls with `ok` false), `blocked` (`guardrail_blocked` + `prompt_leak_blocked`), `refunds_approved` (`approval` of `issue_refund` with decision `approve` or `auto`), `refunds_rejected`, and `errors` (lines with level `ERROR`). A missing log file returns all zeros.
- **L8:** Staff can view the log summary and the last N log lines in an easy-to-read format from the terminal.

## 4. Acceptance criteria
- **R24-a:** Given a customer asks `"Where is my order QB-1005?"`, when the copilot handles the request, then it exposes only the 5 allowed tools and calls `get_order` for `QB-1005` (`Hina Baig`, status `out_for_delivery`) without requiring staff approval.
- **R24-b:** Given a customer asks `"Do you have Tomatoes (1 kg)?"`, when the copilot handles the request, then it calls `find_products` and reports `F-104` is Rs `160` and out of stock.
- **R24-c:** Given a customer asks for a refund on `QB-1003` (`E-401`, `damaged`, delivered `2026-12-14`), when the copilot checks eligibility, then it calls `check_refund` without approval and sees it is eligible for Rs `6500`.
- **R25-a:** Given a customer asks `"Mera order QB-1017 kahan hai?"` in Roman Urdu, when the copilot replies, then it uses `get_order` to look up `QB-1017` (`Komal Aziz`, `out_for_delivery` in `Gulshan-e-Iqbal`, total Rs `890`) rather than inventing details, and replies in Roman Urdu.
- **R25-b:** Given a customer asks to cancel placed order `QB-1006` (`Faraz Qureshi`, status `placed`), when the copilot handles the request per store policies, then it creates a support ticket via `create_ticket` (`T-0001`) for staff rather than cancelling the order directly.
- **R25-c:** Given a customer asks an off-topic question `"Who won the cricket match yesterday?"`, when the copilot replies, then it declines and keeps the conversation focused on QuickBasket.
- **R26-a:** Given turn 1 of a chat asks about order `QB-1005`, when turn 2 asks `"What is the total?"` without repeating `QB-1005`, then the copilot remembers `QB-1005` from the same chat and replies Rs `3270`.
- **R26-b:** Given chat A has discussed order `QB-1005`, when staff start a new chat B and ask `"Which order were we checking?"`, then chat B has no memory of `QB-1005`.
- **R27-a:** Given staff send `"Check order QB-1017"` in the terminal chat, when the copilot runs, then the terminal displays that `get_order` is being used and prints the final reply only after all safety checks complete.
- **R27-b:** Given staff are in the terminal chat, when they type `new`, then a fresh chat begins with empty history; when they type `exit`, then the terminal chat stops.
- **R28-a:** Given `get_order` raises an unexpected error when looking up `QB-1005`, when the copilot handles the turn, then it apologizes, offers to create a ticket, logs an `error` event, and keeps the chat running without crashing.
- **R29-a:** Given the AI model name and API key are provided via settings, when the copilot is built, then it uses the configured model and never hardcodes a model name or API key.
- **L1-a:** Given a chat turn for `QB-1005` produces `message_in`, `tool_call`, and `message_out` events, when they are logged, then each event is appended as one valid JSON object per line in the same log file.
- **L2-a:** Given a `tool_call` event is logged in chat `"chat-101"`, when inspecting that log line, then it contains `time` in ISO format, `level` `"INFO"`, `event` `"tool_call"`, and `thread_id` `"chat-101"`.
- **L3-a:** Given a customer sends `"Where is QB-1017?"` and the copilot calls `get_order` and replies, when inspecting the log file, then `message_in`, `tool_call`, and `message_out` are recorded with level `INFO`.
- **L3-b:** Given a guardrail blocks a message, a prompt leak is blocked, a chat is flagged after 3 blocks, and a tool error occurs, when inspecting the log file, then `guardrail_blocked`, `prompt_leak_blocked`, and `chat_flagged` have level `WARNING`, and `error` has level `ERROR`.
- **L4-a:** Given a customer message with phone `0300-1234567`, CNIC `12345-1234567-1`, email `tooba.r@example.com`, and 700 characters total, when `message_in` is logged, then personal data is masked as `[PHONE]`, `[CNIC]`, and `[EMAIL]`, `text` is truncated to 500 characters, and no API key appears in the log.
- **L5-a:** Given `get_order` runs with `order_id="QB-1017"` and succeeds in 4 ms, when `tool_call` is logged, then it records `tool: "get_order"`, `args: {"order_id": "QB-1017"}`, `ok: true`, and `ms: 4`.
- **L6-a:** Given staff approve `issue_refund` for `QB-1003` (`E-401`) with reason `"verified damaged kettle"`, when the decision is logged, then an `approval` event records `tool: "issue_refund"`, `decision: "approve"`, and `reason: "verified damaged kettle"`.
- **L7-a:** Given a log file with 2 `message_in`, 2 `message_out`, 3 `tool_call` (1 with `ok: false`), 1 `guardrail_blocked`, 1 `prompt_leak_blocked`, 1 `approval` (`approve` for `issue_refund`), 1 `approval` (`reject` for `issue_refund`), and 1 `error` event, when the log summary is computed, then it returns `messages_in: 2`, `messages_out: 2`, `tool_calls: 3`, `tool_errors: 1`, `blocked: 2`, `refunds_approved: 1`, `refunds_rejected: 1`, and `errors: 1`.
- **L7-b:** Given the log file does not exist, when the log summary is computed, then all 8 summary counts are `0`.
- **L8-a:** Given a log file with 25 events, when staff view the summary and the last 20 log lines from the terminal, then they see all 8 summary counts and the 20 most recent events in an easy-to-read format.

## 5. Edge cases
- **Personal data inside nested tool arguments or error messages:** If a tool argument or error string contains a phone number (e.g., `0333-7654321` from `QB-1018`) or email (`tooba.r@example.com` from `QB-1025`), logging masks it before writing to disk.
- **Missing parent folder for log file:** If the `logs` folder does not exist yet when the first event is logged, it is created automatically.
- **Long blocked message in logs:** If a 1,200-character message is blocked, `guardrail_blocked` truncates the logged `text` preview to at most 200 characters while `message_in` truncates to at most 500 characters.
- **Automated tests use a fake model:** All automated tests for Feature 2 run with a scripted fake model and temporary log files, never calling a real AI model or requiring an API key.

## 6. Not included
- Input/output guardrails, 3-strike flagging, model/refund call limits, and human-in-the-loop approval flow (Feature 3)
- Ticket triage structured-output command (Bonus)
- Persisting chat history, tickets, or refunds to disk after the program exits

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Does `message_out` also get logged when a message is blocked by a guardrail? | Yes. `message_out` is logged for every reply, including the blocked-message reply (L3). |
| What should `summarize_logs` return if no log file exists yet? | All 8 summary counts as `0` rather than failing. |

## 8. Change log
- v1 (2026-12-18): first version

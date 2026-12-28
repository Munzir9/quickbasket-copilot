# Plan: Customer web chat

- Spec: specs/07-web-chat/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
- Keep all existing FastAPI endpoints (`/api/health`, `/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`) and `create_app(...)` signature in `copilot/api.py` unchanged; add `GET /` (serving `web/index.html`) and static file serving for `web/` (e.g., `/web/styles.css`, `/web/app.js`).
- Build one plain HTML/CSS/JS single-page frontend in `web/` (`web/index.html`, `web/styles.css`, `web/app.js`) using `fetch` only against relative `/api/*` endpoints, with zero API keys or secrets (W8, PH2-4, PH2-13).
- Render every dynamic string (customer messages, assistant replies, sources, ticket summaries, staff replies, errors) via `textContent` / DOM text nodes — never `innerHTML` (W9).
- Handle `401` on any authenticated call by clearing the session token and returning to the login screen with a clear message; handle `429` with a polite wait message and re-enabled controls (W10).
- Implement `"Talk to a person"` by calling the existing `POST /api/chat` endpoint with `"Talk to a person"` and the active `chat_id` so `detect_handover` creates/dedupes the ticket cleanly (W6).

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `specs/07-web-chat/plan.md` | new | This plan (HOW). |
| `specs/07-web-chat/tasks.md` | new | Ordered ≤30-minute tasks + manual W1–W8 checklist. |
| `copilot/api.py` | changed | Serves `web/index.html` at `GET /` and static files under `/web` using FastAPI `FileResponse` / `StaticFiles`. |
| `web/index.html` | new | Single HTML page containing the login view, chat view, `"My tickets"` panel, and action buttons (`Send`, `Talk to a person`, `New chat`, `Log out`). |
| `web/styles.css` | new | Responsive mobile-first CSS (`375px` phone screen up to desktop, clean wrapping, no horizontal scroll). |
| `web/app.js` | new | Plain JS state + `fetch` calls for login, chat, `"typing…"` lock, sources/ticket rendering via `textContent`, `"My tickets"`, `"Talk to a person"`, `"New chat"`, `"Log out"`, `401` reset, and `429` handling. |
| `tests/test_web_chat.py` | new | Offline `TestClient` tests verifying `GET /`, static asset serving, no keys/secrets in `web/`, and `"Talk to a person"` via `POST /api/chat`. |

## 3. Data
- **Browser in-memory / `sessionStorage` state (no keys or secrets):**
  - `token`: `str | null` (bearer token from `POST /api/login`, cleared on `"Log out"` or `401`)
  - `customerName`: `str` (from `POST /api/login`)
  - `customerId`: `str` (from `POST /api/login`)
  - `chatId`: `str` (e.g. `"chat-<timestamp>-<rand>"`, regenerated on `"New chat"`)
  - `inFlight`: `boolean` (disables Send / `"Talk to a person"` and shows `"typing…"`)
- **API payloads (existing contract, unchanged):**
  - `POST /api/login`: `{"customer_id": "C-101", "last4": "4567"}` → `{"token", "customer_id", "name"}`
  - `POST /api/chat`: `{"chat_id": "...", "message": "..."}` → `{"chat_id", "reply", "sources": [...], "ticket": {"ticket_id", "status"} | null}`
  - `GET /api/tickets`: `{"tickets": [{"ticket_id", "status", "summary", "order_id", "staff_reply"}, ...]}`
  - `POST /api/logout`: `{"ok": true}`

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `create_app(...)` (`copilot/api.py`) | unchanged optional deps | FastAPI app also serving `GET /` and `/web/*` | W8, A8 |
| `loginCustomer(customerId, last4)` (`web/app.js`) | ID & 4 digits | Stores token + opens chat, or shows `401`/`429` message | W1, W10 |
| `sendChatMessage(text)` (`web/app.js`) | message string | Sets `"typing…"`, calls `POST /api/chat`, appends text-only reply/sources/ticket, handles `401`/`429` | W2, W3, W4, W9, W10 |
| `talkToPerson()` (`web/app.js`) | active `chatId` | Calls `sendChatMessage("Talk to a person")` via `POST /api/chat` | W6 |
| `loadMyTickets()` (`web/app.js`) | bearer token | Calls `GET /api/tickets`, renders 5 fields via `textContent` or empty state, handles `401` | W5, W9, W10 |
| `startNewChat()` (`web/app.js`) | — | Generates new `chatId`, clears chat message list | W7 |
| `logoutCustomer()` (`web/app.js`) | bearer token | Calls `POST /api/logout`, clears token & UI state, shows login screen | W7, W10 |

## 5. Screens
- **Login screen:** Customer ID input, Last 4 digits input, Login button, inline error banner (`401` `"Wrong customer ID or digits."` or `429` polite wait message).
- **Chat screen:** Header with customer name, `"My tickets"` toggle, `"New chat"` button, `"Log out"` button; scrollable conversation area (user bubbles + assistant bubbles with optional sources list and ticket badge `T-0001 · open`); `"typing…"` indicator; footer with `"Talk to a person"` button, message input, and `Send` button.
- **"My tickets" view:** Panel/drawer showing the customer's tickets (`ticket_id`, `status`, `order_id`, `summary`, `staff_reply`) or `"You have no tickets yet."`, plus a Refresh / Back to chat button.

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_W8_web_root_and_assets_served_with_no_secrets` | W8-a, PH2-4 | `tests/test_web_chat.py` |
| `test_W8_web_uses_safe_text_rendering_and_relative_api` | W8-a, W9-a | `tests/test_web_chat.py` |
| `test_W6_talk_to_a_person_uses_chat_endpoint` | W6-a, W4-a | `tests/test_web_chat.py` |
| Manual checklist (`W1` to `W8`, `W9`, `W10`) | W1–W10 | `specs/07-web-chat/tasks.md` |

## 7. Risks
- **XSS via `innerHTML`:** Assistant replies, help chunks, or staff replies could contain `<` / `>`. Mitigation: use `textContent` / `document.createTextNode` everywhere in `web/app.js` and verify in `test_W8_web_uses_safe_text_rendering_and_relative_api` plus manual check.
- **Accidental key exposure in `web/`:** Any provider key or `.env` reference in `web/` violates W8/G18/PH2-4. Mitigation: `web/` calls only `/api/*` and automated test scans all files in `web/` for `"AIza"`, `GROQ_API_KEY`, `PINECONE_API_KEY`.
- **Stuck `"typing…"` on error:** Network drop, `401`, or `429` could leave `Send` disabled. Mitigation: wrap `fetch` in `try/finally` so controls always re-enable and `401` resets cleanly to login.
- **Phone viewport overflow:** Long order IDs, URLs, or ticket summaries could overflow `375px`. Mitigation: `box-sizing: border-box`, `overflow-wrap: anywhere`, and manual DevTools `375px` check.

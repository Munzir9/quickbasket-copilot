# Tasks: Customer web chat

- Plan: specs/07-web-chat/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [x] 1 (W6, W8, W9, PH2-4, PH2-7): write offline `TestClient` tests first in `tests/test_web_chat.py` (red) for serving `GET /` and `/web/*`, scanning `web/` for zero API keys/secrets and zero `innerHTML` usage, and verifying `"Talk to a person"` via `POST /api/chat`. | Files: `tests/test_web_chat.py` (new). | Done when: `uv run pytest tests/test_web_chat.py` collects the tests and fails red because `web/` and the static routes do not exist yet.

- [x] 2 (W8, A8): serve `web/` from FastAPI in `copilot/api.py` (`GET /` returns `web/index.html`, static files mounted under `/web`) while keeping `create_app(...)` signature and all `/api/*` routes intact. | Files: `copilot/api.py`, `web/index.html` (minimal shell), `tests/test_web_chat.py`. | Done when: `GET /` returns `200` HTML, `/web/styles.css` and `/web/app.js` resolve, and all existing `test_customer_agent.py` and `test_tickets.py` tests stay green.

- [x] 3 (W1, W10): build the login screen in `web/index.html` and `web/app.js` calling `POST /api/login`, keeping the bearer token in session memory, showing `"Wrong customer ID or digits."` on `401`, and showing a polite wait message on `429`. | Files: `web/index.html`, `web/app.js`. | Done when: logging in with `C-101` + `4567` opens the chat screen with the customer's name; wrong digits (`0000`) or unknown ID (`C-999`) show the exact same `401` error; `429` shows a polite message.

- [x] 4 (W2, W9, W10): build the chat screen in `web/index.html` and `web/app.js` with conversation list, message box, Send button, disabled controls + `"typing…"` while `POST /api/chat` runs, plain-text (`textContent`) rendering only, `401` redirect to login, and `429`/network error recovery. | Files: `web/index.html`, `web/app.js`. | Done when: empty/whitespace messages do not send, controls disable and `"typing…"` shows during requests, HTML/script strings render as literal text, `401` returns to login, and `429` shows a polite wait message.

- [x] 5 (W3, W4): display `sources` and `ticket` (`ticket_id` and `status`) under each assistant message in `web/app.js` and `web/styles.css`. | Files: `web/app.js`, `web/styles.css`. | Done when: replies with non-empty `sources` show each source under the answer, replies with `ticket` show its number and status badge, and empty `sources` / `null` ticket render cleanly without empty boxes.

- [x] 6 (W5, W9, W10): build the `"My tickets"` view in `web/index.html` and `web/app.js` calling `GET /api/tickets` with the bearer token, rendering `ticket_id`, `status`, `order_id`, `summary`, and `staff_reply` via `textContent` (plus empty state `"You have no tickets yet."` and `401` back to login). | Files: `web/index.html`, `web/app.js`, `web/styles.css`. | Done when: `"My tickets"` lists only the logged-in customer's 5 fields with no internal notes, and handles empty list and `401` cleanly.

- [x] 7 (W6, W7, W10): wire `"Talk to a person"` (sends `"Talk to a person"` to `POST /api/chat` with the active `chat_id`), `"New chat"` (creates a new `chat_id` and clears visible messages), and `"Log out"` (calls `POST /api/logout`, clears token/state, returns to login). | Files: `web/index.html`, `web/app.js`. | Done when: clicking `"Talk to a person"` creates/dedupes an `asked_for_human` ticket via `POST /api/chat` and shows its number/status; `"New chat"` starts a fresh `chat_id`; `"Log out"` invalidates the token and returns to login.

- [x] 8 (W8): style `web/styles.css` for a phone-sized screen (`375px` width) up to desktop with responsive layout, readable tap targets, and clean text wrapping. | Files: `web/styles.css`, `tests/test_web_chat.py`. | Done when: `uv run pytest tests/test_web_chat.py` passes and the page renders at `375px` width with zero horizontal overflow.

## Manual test checklist (W1–W8, W9–W10)
Run the backend (`uv run uvicorn copilot.api:create_app --factory --reload`), open `http://localhost:8000/` in a browser, and tick each item while testing:

- [x] **W1 (Login):** Wrong ID (`C-999` + `4567`) and wrong digits (`C-101` + `0000`) show the exact same `"Wrong customer ID or digits."` error; `C-101` + `4567` logs in and shows `"Ayesha Siddiqui"`.
- [x] **W2 (Chat & typing):** Sending `"Where is my order QB-1001?"` disables `Send` and `"Talk to a person"` and shows `"typing…"` until the reply arrives; empty/spaces-only input does not send.
- [x] **W3 (Sources):** Asking `"How much is delivery?"` shows the help source(s) directly under the assistant reply.
- [x] **W4 (Ticket in chat):** Triggering a ticket (e.g. `"Talk to a person"` or refund > Rs 1,000) shows the ticket number (`T-0001`) and status (`open`) under the reply.
- [x] **W5 (My tickets):** Clicking `"My tickets"` lists `T-0001` with status, summary, order ID, and staff reply; after replying from the staff CLI (`staff reply T-0001 "Your rider is on the way"`), refreshing `"My tickets"` shows the staff reply and `waiting_on_customer`.
- [x] **W6 (Talk to a person):** Clicking `"Talk to a person"` uses `POST /api/chat` and displays the created/existing ticket number, status, and `"Our team replies within 24 hours."`.
- [x] **W7 (New chat & Log out):** Clicking `"New chat"` clears the conversation and starts a new `chat_id`; clicking `"Log out"` returns to the login screen and clears the session.
- [x] **W8 (No keys & phone screen):** Browser DevTools (`F12` → Sources) shows zero API keys (`GROQ_API_KEY`, `PINECONE_API_KEY`, `"AIza"`), requests go only to `/api/*`, and at `375px` mobile width there is no horizontal scroll.
- [x] **W9 & W10 (Text safety, 401, 429):** `<script>alert(1)</script>` or HTML in messages/replies renders as plain text; an expired/logged-out token (`401`) returns to the login screen; `429` shows a polite wait message.

- [x] Last (W1–W10, PH2-1, PH2-4, PH2-7, PH2-13): run `uv run pytest`, verify all manual checks above are ticked, report `TODO-LATER.md` open items before PR merge, and set `specs/07-web-chat/spec.md` status to `Done` (with user OK). | Done when: all Phase 1 and Phase 2 tests pass offline and the manual checklist is complete.

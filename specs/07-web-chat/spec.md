# Spec: Customer web chat

- Feature: 07 Customer web chat
- Status: Done
<!-- Draft = being written. Checked = you checked it against the brief. Done = merged. -->

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket customers need a simple, mobile-friendly web page to log in, chat with the customer assistant, see help sources and ticket numbers, view their own tickets, and reach a human agent. The page lives in `web/` as one plain HTML/CSS/JS frontend served directly by the FastAPI backend, holds zero API keys or secrets, and talks only to our backend endpoints.

## 2. User stories
- As a customer, I want to log in with my customer ID and the last 4 digits of my phone number, so that I can safely access only my own orders and tickets.
- As a customer, I want to see a clear `"typing…"` indicator while the assistant is working, help sources under each answer, and my ticket number and status when a ticket is opened, so that I trust the reply and know what happens next.
- As a customer, I want a `"My tickets"` view to check status and staff replies, a `"Talk to a person"` button for quick handover, and `"New chat"` / `"Log out"` buttons, so that I can manage my conversation on a phone or desktop screen.

## 3. Rules
- **W1 (Login screen):** The page starts on a login screen asking for customer ID (e.g. `C-101`) and the last 4 digits of the phone number. Submitting calls `POST /api/login`. On success (`200`), the session token and customer name are kept in memory/browser session and the chat screen opens. On failure (`401`), the page shows the backend's clear error message (`"Wrong customer ID or digits."`) without revealing whether the customer ID exists. On `429` (locked ID), it shows a polite wait message.
- **W2 (Chat screen & typing state):** The chat screen shows the conversation history, a message input box, and a Send button. When a message is sent, the message box and Send button (plus `"Talk to a person"`) are disabled and a `"typing…"` indicator is shown until the response arrives, then controls are re-enabled. Empty or whitespace-only messages are not sent.
- **W3 (Sources under each answer):** Under each assistant reply, any help sources returned in `sources` (e.g. `Refund policy › Fresh items`) are displayed clearly. If `sources` is empty, no empty sources box is shown.
- **W4 (Ticket number and status in chat):** When `POST /api/chat` returns a non-null `ticket` (`{"ticket_id", "status"}`), the chat shows the ticket number (e.g. `T-0001`) and its status (e.g. `open`) with that reply.
- **W5 ("My tickets" view):** A `"My tickets"` button/tab calls `GET /api/tickets` with the `Authorization: Bearer <token>` header and displays the customer's own tickets (`ticket_id`, `status`, `summary`, `order_id`, and `staff_reply`). If there are no tickets, a friendly empty message is shown.
- **W6 ("Talk to a person" button):** A `"Talk to a person"` button hands the chat to our team (`asked_for_human`) by **using the existing `POST /api/chat` endpoint** with the current `chat_id` and a handover message (`"Talk to a person"`). Because `POST /api/chat` runs `detect_handover` before the agent, it creates or dedupes the `asked_for_human` ticket and returns the ticket number, status, and `"Our team replies within 24 hours."` without needing any new backend endpoint.
- **W7 ("New chat" and "Log out"):** A `"New chat"` button generates a fresh `chat_id` and clears the visible chat messages so the next message starts a brand-new conversation. A `"Log out"` button calls `POST /api/logout` with the bearer token, clears the stored token and local chat/ticket state, and returns to the login screen.
- **W8 (Single plain page in `web/`, no keys, phone-sized screen):** The frontend is one plain HTML/CSS/JS page in `web/` served by FastAPI (`GET /` plus static assets under `web/`). It contains **no API keys or secrets** (`GROQ_API_KEY`, `PINECONE_API_KEY`, `"AIza"`, or any provider key), calls only our FastAPI backend (`/api/login`, `/api/logout`, `/api/chat`, `/api/tickets`, `/api/health`), and has a responsive layout that works cleanly on a phone-sized screen (375 px wide) with no horizontal scrolling.
- **W9 (Safe text rendering — never HTML):** Every user message, assistant reply, source label, ticket summary, and staff reply is inserted into the page as plain text (never parsed or injected as HTML), preventing script or markup injection.
- **W10 (Expired token & rate-limit handling):** If any authenticated request (`POST /api/chat`, `GET /api/tickets`, `POST /api/logout`) receives `401`, the page clears the stored token and chat/ticket state, returns to the login screen, and shows a polite message asking the customer to log in again. If `POST /api/login` or `POST /api/chat` receives `429`, the page shows a polite rate-limit/wait message without crashing.

## 4. Acceptance criteria
- **W1-a:** Given a customer on the login screen enters `C-101` and `4567` and submits, when `POST /api/login` returns `200` with a token and `"Ayesha Siddiqui"`, then the login screen hides, the chat screen appears showing the customer's name, and the token is attached to subsequent requests.
- **W1-b:** Given a customer enters `C-101` and wrong digits `0000` (or unknown ID `C-999` and `4567`), when `POST /api/login` returns `401 {"detail": "Wrong customer ID or digits."}`, then the page stays on the login screen and displays `"Wrong customer ID or digits."` in both cases.
- **W2-a:** Given a logged-in customer types `"Where is my order QB-1001?"` and clicks Send, when `POST /api/chat` is in flight, then the Send button and `"Talk to a person"` button are disabled and `"typing…"` is visible; when the `200` response returns, `"typing…"` disappears, the reply appears, and the buttons are enabled again.
- **W2-b:** Given the message box is empty or contains only spaces, when the customer clicks Send, then no `POST /api/chat` request is sent.
- **W3-a:** Given `C-101` asks `"How much is delivery?"` and `POST /api/chat` returns `sources: ["Delivery fees › Standard delivery"]`, when the reply renders, then `"Delivery fees › Standard delivery"` is visible directly under that assistant message.
- **W4-a:** Given `POST /api/chat` returns `ticket: {"ticket_id": "T-0001", "status": "open"}`, when the reply renders, then `"T-0001"` and `"open"` are displayed in the ticket badge/note under that message.
- **W5-a:** Given `C-101` has `T-0001` (`status: "waiting_on_customer"`, `staff_reply: "Your rider is on the way"`) and clicks `"My tickets"`, when `GET /api/tickets` returns `200`, then `T-0001`, `"waiting_on_customer"`, the summary, and `"Your rider is on the way"` are listed, and no internal notes or other customers' tickets appear.
- **W6-a:** Given a logged-in customer clicks `"Talk to a person"`, when the page sends `POST /api/chat` with the active `chat_id` and `"Talk to a person"`, then the backend returns `ticket: {"ticket_id": "T-0001", "status": "open"}` and the chat displays the reply along with `T-0001` and `open`.
- **W7-a:** Given `C-101` has messages in `"chat-1"` and clicks `"New chat"`, then the visible message list clears and the next message is sent with a new `chat_id` different from `"chat-1"`.
- **W7-b:** Given `C-101` clicks `"Log out"`, when `POST /api/logout` completes, then the stored token is cleared, the login screen is shown, and clicking `"My tickets"` or sending a message is no longer possible until logging in again.
- **W8-a:** Given `GET /` is requested from the FastAPI app and all files in `web/` are inspected, then the HTML page loads with status `200`, contains no `GROQ_API_KEY`, `PINECONE_API_KEY`, or `"AIza"` secret strings, calls only relative `/api/*` backend paths, and fits a `375px` phone-width viewport with zero horizontal overflow.
- **W9-a:** Given `POST /api/chat` or `GET /api/tickets` returns text containing `<img src=x onerror=alert(1)>` or `<script>alert(1)</script>`, when rendered in the chat or `"My tickets"` view, then the literal angle-bracket text is displayed safely and no script executes.
- **W10-a:** Given a customer's session token is invalid or expired and `POST /api/chat` or `GET /api/tickets` returns `401`, then the page clears the session, returns to the login screen, and shows a clear `"Session expired. Please log in again."` message.
- **W10-b:** Given `POST /api/login` or `POST /api/chat` returns `429`, then the page re-enables the form controls, does not crash, and shows a polite wait message (e.g. `"Too many requests. Please wait a few minutes and try again."`).

## 5. Edge cases
- **Double-click or Enter spam while `"typing…"` is active:** Because Send, input submission, and `"Talk to a person"` are disabled while a request is in flight, rapid clicks or Enter presses cannot fire duplicate `POST /api/chat` requests.
- **Markup or script injection in replies, sources, or staff replies:** Inserting all dynamic values as plain text (`textContent` / text nodes) ensures HTML tags in help pages, order notes, or ticket summaries never execute as markup.
- **Expired token (`401`) or network/server error (`429`, `500`, offline):** `401` immediately clears the session and returns to login; `429` shows a polite wait message; `500` or a failed `fetch` shows a polite retry message and re-enables the Send button so the user is never stuck in `"typing…"`.
- **Phone-sized screen (`375px`) with long order IDs, URLs, or ticket summaries:** Long text wraps cleanly inside message bubbles and ticket cards without breaking the layout or causing horizontal scrolling.
- **Empty `"My tickets"` list:** When `GET /api/tickets` returns `{"tickets": []}`, the view shows a clear `"You have no tickets yet."` message rather than a blank panel.

## 6. Not included
- Streaming replies token-by-token (Bonus feature, only after Features 4–8).
- Staff web page (Bonus feature; staff continue using the terminal CLI).
- Real sign-up, passwords, password reset, or uploading help pages from the website.
- Storing API keys or calling Groq/Pinecone directly from the browser.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Should FastAPI serve `web/` directly so no separate frontend server is required? | **Proposed (needs approval):** Yes — FastAPI serves `web/index.html` at `GET /` and static assets under `/web` (or `/static`), while keeping `FRONTEND_ORIGIN` CORS support if opened from another origin. |
| Where should the session token be stored in the browser? | **Proposed (needs approval):** In-memory (or `sessionStorage`) for the active tab, cleared on `"Log out"` or `401`, never persisted with any secret keys. |
| What exact text should `"Talk to a person"` send to `POST /api/chat`? | **Proposed (needs approval):** `"Talk to a person"` (exact T5 phrase) with the active `chat_id`, so `POST /api/chat`'s `detect_handover` creates/dedupes the `asked_for_human` ticket immediately. |

## 8. Change log
- v1 (2026-12-28): first version; rules W1–W8 plus safe text rendering (W9) and `401`/`429` handling (W10), `"Talk to a person"` via `POST /api/chat`, and phone-sized single-page `web/` scope.

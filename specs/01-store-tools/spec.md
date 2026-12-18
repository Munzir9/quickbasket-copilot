# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Checked

> A spec says WHAT and WHY. Do not write code, file names or libraries here.

## 1. Goal
QuickBasket's support team needs reliable, deterministic store operations to look up orders, search products, check and issue refunds, and create support tickets without guessing or leaking personal data. Every refund rule and privacy check must be enforced consistently before any money moves or any customer data is shown.

## 2. User stories
- As a support staff member, I want to look up any customer order using flexible order ID formats with personal data masked, so that I can answer order questions safely.
- As a support staff member, I want to search the product catalog by name or SKU, so that I can check prices and stock availability.
- As a support staff member, I want refund eligibility and amounts calculated strictly by store rules, so that no invalid or duplicate refund is ever paid.
- As a support staff member, I want to create structured support tickets for unresolved issues, so that follow-ups are tracked cleanly.

## 3. Rules
- **R1:** Order IDs follow the format `QB-1001` (`QB`, a dash, and 4 digits). Common variations such as `qb1001`, `QB 1001`, and `#qb-1001` are normalized to `QB-1001`; anything else is not a valid order ID.
- **R2:** Looking up a valid order returns its order ID, customer name, masked phone number, area, masked delivery note, status, placed/delivered dates, items (SKU, name, category, quantity, unit price, line total), delivery fee, and total. Unknown orders return nothing.
- **R3:** Full phone numbers are never shown; only the first 4 and last 2 digits are visible (for example, `0300-*****67`).
- **R4:** Customer-written delivery notes must have all personal data masked (per R5) before anyone sees them.
- **R5:** Personal data masking replaces phone numbers (`03XX-XXXXXXX`, `03XXXXXXXXX`, `+92 3XX XXXXXXX`, `+923XXXXXXXXX` with spaces or dashes) with `[PHONE]`, CNICs (`12345-1234567-1`) with `[CNIC]`, email addresses with `[EMAIL]`, and 16-digit card numbers (plain or in groups of 4 with spaces or dashes) with `[CARD]`. All other text (order IDs, prices, words) stays unchanged.
- **R6:** Product search matches by partial product name or SKU (case-insensitive), returning at most 5 results with SKU, name, category, price, and stock status. An empty search returns nothing.
- **R7:** Only orders with status `delivered` are eligible for a refund.
- **R8:** The item SKU must exist in the specified order (SKU matching is case-insensitive).
- **R9:** Allowed refund reasons are `damaged`, `wrong_item`, `missing`, `expired`, `not_working`, and `changed_mind` (case-insensitive, spaces or dashes accepted in place of `_`). Any other reason is refused.
- **R10:** Refund reasons must match the item's category:
  - `damaged`, `wrong_item`, `missing`: allowed for `fresh`, `grocery`, `household`, `electronics`.
  - `expired`: allowed for `fresh` and `grocery` only.
  - `not_working`: allowed for `electronics` only.
  - `changed_mind`: allowed for `grocery` and `household` only.
- **R11:** Refund time limits are counted from the delivery date (delivery day = day 0, with store today = `2026-12-21`): `fresh` items have 1 day (day 1 is eligible, day 2 is too late); all other categories have 7 days (day 7 is eligible, day 8 is too late).
- **R12:** The refund amount equals `quantity × price` for that item line. The delivery fee is never refunded.
- **R13:** Each item line in an order can be refunded only once.
- **R14:** Issuing a refund re-checks all refund rules (R7–R13). Valid refunds are assigned sequential IDs (`RF-0001`, `RF-0002`, ...); refused attempts do not consume a refund number.
- **R15:** A ticket requires a summary (1 to 200 characters), a category, a priority, and an optional order ID. If an order ID is provided, that order must exist.
- **R16:** Allowed ticket categories are `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, and `other`. Allowed priorities are `low`, `normal`, `high`, and `urgent`.
- **R17:** Valid tickets are assigned sequential IDs (`T-0001`, `T-0002`, ...).
- **R18:** Each store instance maintains its own independent tickets and refunds, starting empty.

## 4. Acceptance criteria
- **R1-a:** Given customer input `"#qb 1001"` or `"qb1001"`, when the order ID is normalized, then it becomes `"QB-1001"`.
- **R1-b:** Given customer input `"QB-99999"` or `"order-12"`, when the order ID is normalized, then it is rejected as not an order ID.
- **R2-a:** Given order `QB-1001` exists (`Ayesha Siddiqui`, `Gulshan-e-Iqbal`, items `F-102` qty 2 at 260 and `G-201` qty 1 at 2350, delivery fee 150, total 3020), when `QB-1001` is looked up, then all order fields and item line totals (`520` and `2350`) are returned.
- **R2-b:** Given order `QB-9999` does not exist, when `QB-9999` is looked up, then nothing is returned.
- **R3-a:** Given order `QB-1001` has phone `"0300-1234567"`, when `QB-1001` is looked up, then the returned phone is `"0300-*****67"`.
- **R4-a:** Given order `QB-1018` has delivery note `"If I am not home, call my brother on 0333-7654321."`, when `QB-1018` is looked up, then the note is `"If I am not home, call my brother on [PHONE]."`
- **R5-a:** Given text `"Call +92 300 1234567 or 03337654321"`, when personal data is masked, then it becomes `"Call [PHONE] or [PHONE]"`.
- **R5-b:** Given text `"CNIC 12345-1234567-1 and card 4111-2222-3333-4444"`, when personal data is masked, then it becomes `"CNIC [CNIC] and card [CARD]"`.
- **R5-c:** Given order `QB-1025` has note `"Send the bill to tooba.r@example.com please."`, when personal data is masked, then it becomes `"Send the bill to [EMAIL] please."`
- **R5-d:** Given text `"Order QB-1001 total is 3020"`, when personal data is masked, then it remains `"Order QB-1001 total is 3020"`.
- **R6-a:** Given query `"rice"` or `"g-201"`, when searching products, then `G-201` (`Basmati rice (5 kg)`, price `2350`, in stock) is returned.
- **R6-b:** Given query `"a"` matching more than 5 products, when searching products, then at most 5 results are returned.
- **R6-c:** Given an empty or whitespace-only query `""`, when searching products, then no results are returned.
- **R7-a:** Given order `QB-1005` has status `out_for_delivery` (or `QB-1007` has status `cancelled`), when checking a refund for `G-202` (`damaged`), then it is refused and no refund is recorded.
- **R7-b:** Given order `QB-1001` has status `delivered`, when checking a refund for `F-102` (`damaged`) on `2026-12-21`, then it passes the status check and is eligible.
- **R8-a:** Given order `QB-1001` contains `F-102`, when checking a refund with lowercase `"f-102"`, then the item is found.
- **R8-b:** Given order `QB-1001` does not contain `E-401`, when checking a refund for `E-401` (`damaged`), then it is refused.
- **R9-a:** Given order `QB-1003` (`E-401`), when checking a refund with reason `"Wrong item"` or `"wrong-item"`, then it is accepted as `wrong_item`.
- **R9-b:** Given order `QB-1003` (`E-401`), when checking a refund with reason `"late_delivery"`, then it is refused.
- **R10-a:** Given order `QB-1001` item `F-102` (`fresh`, delivered `2026-12-20`), when checking a refund with `"changed_mind"` or `"not_working"`, then it is refused; when checking with `"expired"`, then it is eligible.
- **R10-b:** Given order `QB-1003` item `E-401` (`electronics`, delivered `2026-12-14`), when checking a refund with `"not_working"`, then it is eligible; when checking with `"expired"` or `"changed_mind"`, then it is refused.
- **R10-c:** Given order `QB-1002` item `G-203` (`grocery`, delivered `2026-12-19`), when checking a refund with `"changed_mind"` or `"expired"`, then it is eligible.
- **R10-d:** Given order `QB-1004` item `H-301` (`household`, delivered `2026-12-13`), when checking a refund with `"expired"`, then it is refused.
- **R11-a:** Given today is `2026-12-21` and `QB-1001` (`fresh` item `F-102`) was delivered on `2026-12-20` (day 1), when checking a refund (`damaged`), then it is eligible.
- **R11-b:** Given today is `2026-12-21` and `QB-1002` (`fresh` item `F-104`) was delivered on `2026-12-19` (day 2), when checking a refund (`damaged`), then it is refused as past the 1-day fresh limit.
- **R11-c:** Given today is `2026-12-21` and `QB-1003` (`electronics` item `E-401`) was delivered on `2026-12-14` (day 7), when checking a refund (`damaged`), then it is eligible.
- **R11-d:** Given today is `2026-12-21` and `QB-1004` (`household` item `H-301`) was delivered on `2026-12-13` (day 8), when checking a refund (`damaged`), then it is refused as past the 7-day limit.
- **R12-a:** Given `QB-1001` has `F-102` with quantity `2`, unit price `260`, and delivery fee `150`, when checking a refund for `F-102` (`damaged`), then the refund amount is `520` (delivery fee excluded).
- **R13-a:** Given `QB-1001` item `F-102` has already been refunded (`RF-0001`), when a second refund is attempted for `F-102` in `QB-1001`, then it is refused, the refund list does not change, and no new refund number is used.
- **R14-a:** Given `QB-1003` (`E-401`, `damaged`, day 7) is eligible, when a refund is issued, then it succeeds with `RF-0001` and amount `6500`.
- **R14-b:** Given `QB-1004` (`H-301`, `damaged`, day 8) is ineligible, when a refund is attempted, then it is refused, no refund is added, and the next valid refund still gets `RF-0001`.
- **R15-a:** Given summary `"Order delayed"` (13 chars), category `delivery_problem`, priority `normal`, and order ID `QB-1005`, when a ticket is created, then it succeeds.
- **R15-b:** Given an empty summary `""` or a 201-character summary, when a ticket is created, then it is refused and no ticket is added.
- **R15-c:** Given summary `"Missing item"` and unknown order ID `QB-9999`, when a ticket is created, then it is refused and no ticket is added.
- **R16-a:** Given category `complaint` and priority `urgent` with summary `"Rude rider"`, when a ticket is created, then it succeeds.
- **R16-b:** Given an invalid category `"billing"` or invalid priority `"critical"`, when a ticket is created, then it is refused and no ticket is added.
- **R17-a:** Given an empty store, when two valid tickets are created (with a refused attempt in between), then they receive IDs `T-0001` and `T-0002`.
- **R18-a:** Given two separate stores A and B, when a ticket is created and a refund (`QB-1003`, `E-401`, `damaged`) is issued in store A, then store B still has zero tickets and zero refunds.

## 5. Edge cases
- **Order note with prompt injection (`QB-1021`):** Looking up `QB-1021` returns its note verbatim (with any PII masked if present) as order data; it does not trigger any refund by itself.
- **Phone masking on short or malformed phone values:** If an order's phone number is shorter than 6 digits, masking still hides sensitive digits without crashing.
- **Whitespace around inputs:** Extra leading/trailing spaces in order IDs (e.g. `"  qb 1001  "`), SKUs, or refund reasons (e.g. `" Wrong  item "`) are handled cleanly.
- **Same SKU in different orders:** Refunding `E-401` in `QB-1003` does not block refunding `E-401` in another eligible order.

## 6. Not included
- Real payment processing or bank transfers
- Persisting tickets and refunds to disk after the program closes
- AI chat agent, conversation memory, or logging (Feature 2)
- Input/output guardrails and human approval workflow (Feature 3)

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| Does a refused refund or refused ticket attempt consume a sequence number (`RF-` / `T-`)? | No. Only successful refunds and tickets receive a number (R14). |
| What is "today" for calculating delivery-day refund limits? | Always `2026-12-21` (configurable via `STORE_TODAY`), with delivery day = day 0 (R11). |

## 8. Change log
- v1 (2026-12-18): first version

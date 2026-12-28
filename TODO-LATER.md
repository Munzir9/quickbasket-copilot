# TODO-LATER

Open items to remember. Do not mark an item done without the user's OK. Before a feature PR is merged, tell the user which items are still open.

## 1) Phase 1 logs CLI Unicode bug (Windows)
- What: `python -m copilot.cli logs --last N` can crash on Windows with `UnicodeEncodeError` (cp1252).
- Why: Console/output encoding issue when printing log text.
- Where to fix: Output encoding handling in CLI/log printing (small fix).
- When: Small separate branch/PR (not inside unrelated feature work).

## 2) End-of-project docs (Part 7)
- What: README must explain how to start the backend and the web page; fill the Phase 2 answer sheet; Phase 1 bonus items are optional and not done.
- Why: Required for final submission/hand-in.
- Where to fix: `README.md` / Phase 2 answer sheet (per assignment instructions).
- When: At the end (Part 7), before final submission.

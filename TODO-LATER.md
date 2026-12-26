# TODO-LATER

Open items to remember. Do not mark an item done without the user's OK. Before a feature PR is merged, tell the user which items are still open.

## 1) Feature 4 Task 7 Try-it #3 (NOT passing)
- What: "doodh kharab tha, wapas kar sakte hain?" returns `19-aam-sawalat.md` and `14-account-and-login.md`; no fresh-items refund page in top results.
- Why: Retrieval/ranking mismatch for this Roman-Urdu query (correct pages exist; English diagnostic query finds `09-fresh-food-quality.md` / `08-refund-time-limits.md`).
- Where to fix: `copilot/knowledge.py` chunking/search behavior and help data/index checks; use data from Feature 8 E1 eval. Local probe script exists (not in git): `scratch/probe_help_scores.py`. First check chunk text of `19-aam-sawalat.md` and what `evals/help_cases.jsonl` expects. Idea: put `"Title > Heading"` inside chunk text (keep whole chunk <= 800 chars), then rebuild the index.
- When: During Feature 8 / E1 eval work (before marking Feature 4 fully done). After fix, rerun the 4 Try-it checks, then tick Task 7 and set Feature 4 spec to Done (with user OK).

## 2) MIN_SCORE is provisional (0.8)
- What: `MIN_SCORE=0.8` is provisional.
- Why: Chosen from one off-topic query ("Do you have a shop in Lahore?", score about 0.79). E5 scores are generally high.
- Where to fix: Tune with E1 (target at least 17/20 help-case hits) and the 10 handover cases in Feature 8. Keep `.env.example`, `get_min_score()` default in `copilot/config.py`, and the user's own `.env` consistent.
- When: Feature 8 (E1 eval / tuning).

## 3) Phase 1 logs CLI Unicode bug (Windows)
- What: `python -m copilot.cli logs --last N` can crash on Windows with `UnicodeEncodeError` (cp1252).
- Why: Console/output encoding issue when printing log text.
- Where to fix: Output encoding handling in CLI/log printing (small fix).
- When: Small separate branch/PR (not inside unrelated feature work).

## 4) End-of-project docs (Part 7)
- What: README must explain how to start the backend and the web page; fill the Phase 2 answer sheet; Phase 1 bonus items are optional and not done.
- Why: Required for final submission/hand-in.
- Where to fix: `README.md` / Phase 2 answer sheet (per assignment instructions).
- When: At the end (Part 7), before final submission.

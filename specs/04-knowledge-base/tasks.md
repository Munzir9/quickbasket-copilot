# Tasks: Help center knowledge base (RAG)

- Plan: specs/04-knowledge-base/plan.md

> Each task takes 30 minutes or less. Write tests before code. Tick [x] only when the check passes.

- [ ] 1 (K1-K8): Write all knowledge-base tests first (at least 8) named by criterion (including `test_K7_low_score_is_not_found`), using only `fake_embeddings()` + `memory_vector_store()` (and a tiny fixed-score fake store for score boundaries). Add empty stubs in `copilot/knowledge.py` for `load_help_pages`, `split_pages`, `build_index`, `HelpSearch.search` (raise `NotImplementedError` only) so tests collect. | Files: `tests/test_knowledge.py`, `copilot/knowledge.py` | Done when: the 8+ new tests fail for the right reason (NotImplementedError/missing behavior), and `uv run pytest` still passes the 75 existing tests.

- [ ] 2 (K1): Implement `load_help_pages(folder="data/help")` to load only `.md` files from that folder as LangChain `Document`s with metadata `file` and `title` (`# ` heading), deterministic order. | Files: `copilot/knowledge.py` | Done when: `test_K1_loads_help_pages_metadata` passes and no other folder is read.

- [ ] 3 (K2): Implement `split_pages(pages, max_chars=800)` to split on `## ` headings, then size-split long sections with small overlap (~100 chars), producing chunks with `file`, `title`, `heading`, `source` and body <= 800 chars. | Files: `copilot/knowledge.py` | Done when: `test_K2_split_pages_headings_and_source` and `test_K2_split_pages_800_799_801_boundaries` pass (799/800/801 boundary covered).

- [ ] 4 (K3-K5, D1-D2): Implement `build_index(...)` to clear old chunks safely (tolerate empty/nonexistent namespace), then upsert chunks with stable deterministic IDs into the given vector store; return `{"pages": int, "chunks": int}`; idempotent on rerun. | Files: `copilot/knowledge.py` | Done when: `test_K3_same_embeddings_and_exact_match_ranks_first` and `test_K5_build_index_idempotent_no_duplicates` pass (no duplicates after two builds).

- [ ] 5 (K6-K8, D1, D4): Implement `HelpSearch(store, min_score=0.6).search(query)` using `similarity_search_with_score` (top 3, best-first), applying `MIN_SCORE` (`found` only when best >= min_score; below cutoff => found False, results [], error None) and catching store/folder failures into a clear `error` with no crash/key/traceback. | Files: `copilot/knowledge.py` | Done when: `test_K6_search_returns_top3_best_first`, `test_K7_low_score_is_not_found`, and `test_K8_vector_store_failure_returns_clear_error` pass.

- [ ] 6 (K5, D3): Add `rebuild-index` command in CLI: use `get_vector_client()`/settings, create Pinecone index only if missing (classic dense serverless, dimension=`EMBEDDING_DIM`, metric=cosine, cloud=aws, region=us-east-1, `pc.list_indexes()`), then call `build_index` and print page/chunk counts. | Files: `copilot/cli.py` (and small config helper only if needed) | Done when: `uv run python -m copilot.cli rebuild-index` path is wired (prints counts) and existing CLI commands still work.

- [ ] 7 (manual, do by hand, no AI): Run the four "Try it" checks once with real Pinecone key. | Files: none (manual run) | Done when: (1) rebuild-index twice on unchanged `data/help/` prints same pages (20) and chunks with no duplicates; (2) "How much is delivery?" returns `03-delivery-times-and-fees.md` (`Delivery times and fees › Delivery fee`) first; (3) "doodh kharab tha, wapas kar sakte hain?" finds `09-fresh-food-quality.md` and/or `08-refund-time-limits.md`; (4) "Do you have a shop in Lahore?" returns `found: false` (below `MIN_SCORE`) with no invented answer. Note: Pinecone may need a short wait after upsert.

- [ ] 8 (contract docs): Update the `build_index` and `HelpSearch` signature lines in `TECH-REQUIREMENTS-PHASE-2.md` and `DEVIATIONS-FROM-CLIENT-DOCS.md` to the real signatures used by code/tests (store-object interface per D1), keeping contract names and rule meanings unchanged. | Files: `TECH-REQUIREMENTS-PHASE-2.md`, `DEVIATIONS-FROM-CLIENT-DOCS.md` | Done when: both docs show the real signatures and note the D1 store-object choice; no other contract names changed.

- [ ] Last: run `uv run pytest`, set the spec status to Done | Files: `specs/04-knowledge-base/spec.md` (status) | Done when: all tests are green (including the 75 existing tests) and spec status is `Done`.
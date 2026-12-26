# Plan: Help center knowledge base (RAG)

- Spec: specs/04-knowledge-base/spec.md

> A plan says HOW. Do not add new rules here. If a rule is missing, add it to the spec first.

## 1. Approach
Build Feature 4 as a small, offline-testable RAG module in `copilot/knowledge.py` using only LangChain 1.x pieces (`Document`, text splitter, vector store interface) and the existing Pinecone config helpers. `load_help_pages` reads only `data/help/*.md`; `split_pages` chunks by `## ` headings then by size with overlap (whole chunk `page_content` <= 800 chars, including any heading prefix if present); `build_index` clears then upserts stable-ID chunks into a LangChain vector store; `HelpSearch.search` wraps `similarity_search_with_score` and applies the `MIN_SCORE` cutoff and K8 error handling. The real Pinecone index is created only by the `rebuild-index` / `rebuildindex` CLI command (control-plane call in one place); after creating a missing index it waits until the index is ready before storing chunks (real Pinecone only). Tests use only `fake_embeddings()` + `memory_vector_store()` and never touch the network.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/knowledge.py` | new | Feature 4: `load_help_pages`, `split_pages`, `build_index`, `HelpSearch.search` (K1–K8). |
| `copilot/cli.py` | changed | Add `rebuild-index` / `rebuildindex` command: create Pinecone index if missing (D3), wait until ready, build index, print page/chunk counts. |
| `tests/test_knowledge.py` | new | Offline tests for K1–K8 (>=8), named by criterion (e.g. `test_K7_low_score_is_not_found`), fakes only. |
| `TECH-REQUIREMENTS-PHASE-2.md` | changed (later task) | Update `build_index` / `HelpSearch` signature lines to the real signatures used by code/tests. |
| `DEVIATIONS-FROM-CLIENT-DOCS.md` | changed (later task) | Record the real `build_index` / `HelpSearch` signature lines (contract-name note stays consistent). |
| `specs/04-knowledge-base/spec.md` | changed (last task) | Set Status to Done when all tests pass. |

## 3. Data
- Help page (loaded): LangChain `Document(page_content=<markdown>, metadata={"file": "07-refund-policy.md", "title": "Refund policy"})`.
- Chunk (indexed): LangChain `Document` with metadata `{"file": "07-refund-policy.md", "title": "Refund policy", "heading": "Fresh items", "source": "Refund policy › Fresh items"}`; `page_content` is the chunk body and its whole length is <= 800 chars (including any heading prefix if present), with ~100-char overlap on size splits.
- Stable chunk ID: deterministic hash/string from `file + heading + chunk_index` (D2) so rebuild upserts do not duplicate.
- Search result (contract): `{"found": bool, "results": [{"text", "source", "file", "score"}], "error": str | None}`. Example (found): `{"found": True, "results": [{"text": "The delivery fee is Rs 150 per order...", "source": "Delivery times and fees › Delivery fee", "file": "03-delivery-times-and-fees.md", "score": 0.91}], "error": None}`. Example (not found/error): `{"found": False, "results": [], "error": None}` or `{"found": False, "results": [], "error": "Help center is not available right now."}`.

## 4. Functions
| Function | Input | Output | Rules |
|---|---|---|---|
| `load_help_pages(folder="data/help")` | folder path (str/Path) | list of LangChain `Document`s (one per `.md`), metadata `file`, `title` (`# ` heading) | K1; read only that folder; deterministic order (sorted by filename). |
| `split_pages(pages, max_chars=800)` | pages list, `max_chars` | list of chunk `Document`s with metadata `file`, `title`, `heading`, `source` | K2; split on `## ` headings; long sections split by size with small overlap (~100 chars); whole `page_content` <= 800 (including any heading prefix if present); heading-only/no-body => 0 chunks; no `## ` => one chunk, `heading=""`, `source=title`. |
| `build_index(store, folder="data/help", *, namespace=None/collection default as decided)` (real signature; doc update in later task) | LangChain vector store object (PineconeVectorStore or InMemoryVectorStore), folder | `{"pages": int, "chunks": int}` | K3–K5, D1–D2; load+split; clear old chunks (`delete(delete_all=True, namespace=...)` when supported; tolerate empty/nonexistent namespace) then add with stable IDs; return counts; idempotent (same counts on rerun). |
| `HelpSearch(store, min_score=0.6)` (real signature; doc update in later task) | vector store object, min_score | object with `.search(query)` | K6–K8, D1, D4; stores store + min_score. |
| `HelpSearch.search(query)` | query text | `{"found": bool, "results": [{"text","source","file","score"}], "error": str|None}` | K6–K8; `similarity_search_with_score(query, k=3)`; sort best-first; keep top 3; `found` True only when best score >= `min_score` (depends only on best score; 0.6 found, 0.599 not found); below cutoff => `found False, results [], error None`; on any read/search failure => `found False, results [], error "<short clear message>"`, no crash, no key/traceback. |
| `rebuild-index` / `rebuildindex` CLI command (in `copilot/cli.py`) | CLI args/env settings | prints pages and chunks | K5, D3; both names work; only place that may create Pinecone index; uses `get_vector_client()` (`pc.list_indexes()`), creates classic dense serverless index only if missing (`dimension=EMBEDDING_DIM`, `metric="cosine"`, `cloud="aws"`, `region="us-east-1"`), waits until index is ready before storing chunks (real Pinecone only), then builds via `build_index` and prints counts. |

**Signature note (intentional, resolved by later task):** The tech-requirements section 4 currently shows `build_index(client, embeddings, collection=..., folder=...)` and `HelpSearch(client, embeddings, collection=..., min_score=...)`. The Feature 4 spec (D1/D3) fixes the design to a store-object interface (`PineconeVectorStore` / `memory_vector_store()`) so tests stay offline and both stores share one search path. The implementation will use the real store-based signatures above; a dedicated task updates the signature lines in `TECH-REQUIREMENTS-PHASE-2.md` and `DEVIATIONS-FROM-CLIENT-DOCS.md` to match.

## 5. Screens / CLI
- No web UI in this feature.
- CLI: `uv run python -m copilot.cli rebuild-index` or `uv run python -m copilot.cli rebuildindex` (and pip equivalents) prints `pages` and `chunks` (e.g. `Pages: 20` / `Chunks: N` or a single clear summary line) after a successful rebuild.
- Manual "Try it" (real Pinecone key once, no AI): the four checks listed in the spec section 4 / tasks (rebuild twice same counts; delivery-fee query; Roman-Urdu spoiled-milk query; Lahore off-topic => not found).

## 6. Test plan
| Test name | Checks criterion | Test file |
|---|---|---|
| `test_K1_loads_help_pages_metadata` | K1-a (20 docs, file/title metadata, only data/help) | `tests/test_knowledge.py` |
| `test_K2_split_pages_headings_and_source` | K2-a (heading/source metadata per `## `) | `tests/test_knowledge.py` |
| `test_K2_split_pages_800_799_801_boundaries` | K2-b/c/d (whole `page_content` 799/800/801 boundary; overlap; no chunk > 800) | `tests/test_knowledge.py` |
| `test_K3_same_embeddings_and_exact_match_ranks_first` | K3-a/b (same embedding object/path; exact chunk text ranks first) | `tests/test_knowledge.py` |
| `test_K5_build_index_idempotent_no_duplicates` | K5-a (rebuild twice => same pages/chunks, no duplicates) | `tests/test_knowledge.py` |
| `test_K6_search_returns_top3_best_first` | K6-a/c (cap 3, best-first, required keys) | `tests/test_knowledge.py` |
| `test_K7_low_score_is_not_found` | K7-a/b/c (0.6 found, 0.599 not found, 0.601 found; found depends only on best score) | `tests/test_knowledge.py` |
| `test_K8_vector_store_failure_returns_clear_error` | K8-a/b (missing folder / store error => found False, empty results, clear error, no crash, no traceback/key) | `tests/test_knowledge.py` |

Notes: tests use `fake_embeddings()` and `memory_vector_store()` only. Score-boundary tests use a tiny scripted fake store/subclass whose `similarity_search_with_score` returns chosen `(Document, score)` pairs (0.599/0.6/0.601) to assert cutoff behavior without network (D6). K2 tests assert `len(doc.page_content)` for the full chunk text. All tests offline, no `.env`, no Pinecone/Groq.

## 7. Risks
- Pinecone is eventually consistent after upserts, so the real "Try it" may need a short wait before searching a freshly rebuilt index (tests do not use Pinecone).
- E5 scores are generally higher than older embedding models, so `MIN_SCORE` is a starting value tuned with the E1 eval; an off-topic query may score above 0.6 until tuned.
- `PineconeEmbeddings` can make a network/read call when created, so tests never create it and missing-key checks happen before construction (already enforced in `config.py`).
- Signature mismatch risk: section 4 currently shows client/embeddings signatures while spec D1 uses a store object; code + tests will follow D1 and a dedicated task updates the contract-doc signature lines to the real signatures.
- `build_index` delete semantics differ by store (`delete(delete_all=True, namespace=...)` on Pinecone vs clear/recreate for in-memory); implementation must tolerate empty/nonexistent namespace and keep idempotency (D2).
- Installed `pinecone==8.1.2` control-plane API differs from newer docs (`pc.list_indexes()`); keep calls in the existing config/wrapper style (D3).

## 8. Not included
- Customer login/sessions/8 customer tools/`customer_agent.py` (Feature 5).
- Tickets, handover, triage, refund tickets, staff desk (Feature 6).
- FastAPI endpoints and web chat (Features 5/7).
- Guardrails G13–G18 and `evals/run_phase2.py` runner (Feature 8); E1 uses this search but is run in Feature 8.
- Uploading help pages from website, real payments, SMS/WhatsApp/email.
- Any new package install beyond what the change request already allows; no `langchain-community`.
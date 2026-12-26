# Deviations from Client Documents

## Why this exists
The original assignment PDFs and the first client markdown versions named different providers. This project uses the providers approved by the lead. This file records those differences so the code and documents stay consistent.

Edited with the lead's permission.

## Original (PDFs and first client version) / This project

| Area | Original (PDFs / first client version) | This project |
|---|---|---|
| Chat model | Google Gemini (`langchain-google-genai`, `GOOGLE_API_KEY`, `google_genai:...`) | Groq (`langchain-groq`, `GROQ_API_KEY`, `groq:openai/gpt-oss-120b`) |
| Vector database | Qdrant (`langchain-qdrant`, local/cloud Qdrant settings) | Pinecone (classic dense, serverless index; `pinecone` + `langchain-pinecone`) |
| Embeddings | Gemini embeddings (`gemini-embedding-001`, 768) / FastEmbed backup (384) | Pinecone Inference (`PineconeEmbeddings`, `multilingual-e5-large`, 1024) |
| Embedding dimension | 768 (or 384 backup) | 1024 |

## Changed setting names
- `GOOGLE_API_KEY` -> `GROQ_API_KEY`
- `QDRANT_URL`, `QDRANT_API_KEY`, `QDRANT_PATH`, `QDRANT_COLLECTION` -> `PINECONE_API_KEY`, `PINECONE_INDEX`
- `EMBEDDING_MODEL` value changed to `multilingual-e5-large`
- `EMBEDDING_DIM` value changed to `1024`

## Changed helper/fake names
- `memory_qdrant()` -> `memory_vector_store()`
- `get_vector_client()` now returns the Pinecone client (same function name; provider-specific behavior differs)
- `rag_check()` / `python -m copilot.config rag` is the Pinecone check command

## RAG check output
- `python -m copilot.config rag` prints the embedding length (`1024`) and `Pinecone OK` (it lists indexes and makes no index/create/change calls).

## Knowledge base contract signatures (Feature 4, D1)
- Real signatures used by code/tests (store-object interface, per approved spec D1): `build_index(store, folder="data/help", *, namespace=None)` and `HelpSearch(store, min_score=0.6)`.
- `HelpSearch.search(query)` return shape is unchanged.
- Reason: tests stay offline with `memory_vector_store()` and real use passes `PineconeVectorStore`; both share the same `similarity_search_with_score` path. Pinecone index creation/readiness is handled by the `rebuild-index`/`rebuildindex` CLI, not by `build_index`.

## .gitignore
- `db/` is ignored. `qdrant_data/` is not used.

## FastEmbed backup
- The FastEmbed backup mentioned in the original docs is not used in this project.

## What is unchanged
- The meaning and strength of all rules/requirements stays the same.
- Contract function names and required setting names remain (including `get_embeddings`, `get_vector_client`, `fake_embeddings`, `MIN_SCORE`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `DB_PATH`, `FRONTEND_ORIGIN`, `MAX_MESSAGES_PER_10_MIN`, and the Phase 2 contract names in the tech requirements).
- Phase 1 behavior, tests, and guardrails remain intact.

## Behaviour notes
- Pinecone is eventually consistent after upserts; real-index flows may need a short wait (tests do not).
- `PineconeEmbeddings` can make a read-only network call when created, so tests never create it and missing-key checks happen before construction.
- E5 embedding scores are generally higher, so `MIN_SCORE` is provisional (`0.8`, chosen from one off-topic "Do you have a shop in Lahore?" check where score was ~0.79). Tune it with E1 (target at least 17/20 hits) and the 10 handover cases in Feature 8; keep `.env.example`, the `get_min_score()` default in `copilot/config.py`, and the user's own `.env` consistent.
- Installed `pinecone==8.1.2` uses `pc.list_indexes()` (not `pc.indexes.list()`); control-plane calls are kept in one small wrapper.
- The assignment PDFs still show the old providers.

# QuickBasket Support Copilot

AI support copilot for QuickBasket (Karachi online grocery and home store). Phase 1 is a staff terminal copilot; Phase 2 adds a customer-facing assistant (RAG + backend + web chat) on the same project.

## Tech choices

- **Chat model:** Groq via `langchain-groq` (`MODEL=groq:...`).
- **Vector database:** Pinecone (classic dense, serverless index, cosine) via `pinecone` and `langchain-pinecone`.
- **Embeddings:** Pinecone Inference via `langchain_pinecone.PineconeEmbeddings` (`EMBEDDING_MODEL=multilingual-e5-large`, `EMBEDDING_DIM=1024`).
- **Backend/tests:** FastAPI + uvicorn + httpx; pytest; offline fakes (`fake_embeddings()`, `memory_vector_store()`).

Key settings (see `.env.example`, no real values): `GROQ_API_KEY`, `MODEL`, `STORE_TODAY`, `REQUESTS_PER_MINUTE`, `PINECONE_API_KEY`, `PINECONE_INDEX`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `MIN_SCORE`, `DB_PATH`, `FRONTEND_ORIGIN`, `MAX_MESSAGES_PER_10_MIN`.

## How to run

```bash
uv sync
uv run pytest
uv run python -m copilot.config          # Phase 1 model check
uv run python -m copilot.config rag      # Pinecone/embeddings check
uv run python -m copilot.cli chat        # staff chat
```

## Notes

- Provider names in the original client PDFs/docs were updated in the four client `.md` files with the lead's permission. See [DEVIATIONS-FROM-CLIENT-DOCS.md](DEVIATIONS-FROM-CLIENT-DOCS.md).
- Never commit `.env`, keys, `db/`, `logs/`, or `.venv/`.

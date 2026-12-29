# DEADLOCK AI

**Intelligence Behind The Story.**

DEADLOCK AI is a full-stack Retrieval-Augmented Generation (RAG) chatbot that answers questions grounded exclusively in *The Digital Deadlock* (`the-digital-deadlock.pdf`). Answers stream in real time over WebSockets using **Groq**, **Sentence Transformers (`all-MiniLM-L6-v2`)**, **ChromaDB**, and **PyMuPDF**, with chapter/page citations.

## Quick start

1. Create the root environment file and add your Groq key:

```bash
# Windows PowerShell
Copy-Item .env.example .env
# macOS/Linux
# cp .env.example .env
# Then edit .env and set GROQ_API_KEY=...
```

> Important: put the real key in **`.env`** at the repository root. Do **not** put it in `.env.example` — that file is committed and must keep the placeholder value.

2. Install dependencies:

```bash
python -m venv backend/.venv
backend/.venv/Scripts/activate        # Windows PowerShell: backend\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
npm --prefix frontend install
```

3. Start the backend and frontend in separate terminals:

```bash
# Terminal 1 (from backend/)
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 (from repo root/)
npm --prefix frontend run dev
```

4. Open **http://localhost:5173**, ask a question about *The Digital Deadlock*, and watch the answer stream in with citations.

---

## 1. Project Overview

Users can ask natural-language questions about *The Digital Deadlock*, including:
- Characters and relationships (Satyam, Shashwat, Kunal, KC, Vashu, Detective Sharma)
- Plot events, betrayals, and turning points
- Chapter-specific and section-specific scenes via **Chapter Explorer**
- Character motivations and concepts (*Digital Dominion*, shadow architecture, biometric tracking, analog countermeasures)
- Multi-chapter connections and timeline progression
- Follow-up questions grounded in retrieved excerpts and bounded conversation history

When retrieved excerpts fall below the configurable similarity threshold, DEADLOCK AI refuses to fabricate facts and explains that the story does not support an answer.

---

## 2. Features

- **Grounded RAG Pipeline**: Semantic retrieval over overlapping, chapter-aware chunks with configurable similarity threshold.
- **Stable Section Filtering**: Every chunk carries a unique `section_key` (`title_page`, `chapter:N`, `epilogue`, etc.) so Title Page and Epilogue are filtered independently rather than colliding on `chapter_number=0`.
- **Real-Time WebSocket Streaming**: Typed JSON protocol at `/ws/chat` with handshake metadata, token streaming, citations, completion, structured errors, heartbeat ping/pong, guarded reconnection, and backoff. Question answering is a RAG pipeline delivered over WebSockets: browser → `/ws/chat` → retriever → ChromaDB → Groq → token events back to the browser.
- **Interactive Source Attribution**: Expandable citation pills showing chapter/section, page, relevance score, and excerpt. Labels distinguish Title Page and Epilogue.
- **Chapter Explorer**: Browse all numbered chapters plus Title Page and Epilogue with page numbers, word counts, and previews; filter retrieval to a selected section.
- **Conversation Management**: Create, switch, clear, and delete conversations persisted in browser `localStorage`, with bounded in-memory server history for follow-ups.
- **Reliable Ingestion**: SHA-256 + embedding model + chunk size + overlap + chunker version + embedding dimension are stored in collection metadata. Changed configuration or legacy indexes trigger a safe rebuild; unchanged content is skipped.
- **Async-Safe Retrieval**: Embedding and Chroma queries run in a worker thread via `asyncio.to_thread`; embedding model access is lock-protected.
- **Dark Responsive UI**: Obsidian theme with responsive sidebar, modal Escape handling, loading/typing states, markdown rendering, and copy-to-clipboard.
- **Automated Testing & CI**: Pytest and Vitest suites with deterministic fake embeddings and mocked LLM streaming; GitHub Actions runs Ruff, backend tests, frontend tests, TypeScript, and production build.
- **Deployment Ready**: Dockerfiles, nginx WebSocket reverse proxy, docker-compose with persistent Chroma volume, and environment templates.

---

## 3. Technology Stack

| Layer | Technology |
| --- | --- |
| **Frontend** | React 19, Vite 6, TypeScript, Tailwind CSS v4, Lucide React, `react-markdown`, `remark-gfm` |
| **Backend** | Python 3.11+, FastAPI, WebSockets, Pydantic v2, `pydantic-settings`, Uvicorn |
| **LLM** | Groq API (`openai/gpt-oss-120b` default, configurable via `GROQ_MODEL`) |
| **Embeddings** | Sentence Transformers (`all-MiniLM-L6-v2`) |
| **Vector Database** | ChromaDB (persistent local collection, cosine distance) |
| **PDF Processing** | PyMuPDF (`pymupdf`) |
| **Testing** | Pytest + `pytest-asyncio` + FastAPI TestClient; Vitest + React Testing Library + jsdom |
| **Tooling** | Ruff, GitHub Actions, Docker / docker-compose |

> **Model note:** The default is `openai/gpt-oss-120b`. It is configurable through `GROQ_MODEL`; `openai/gpt-oss-20b` is a lower-latency alternative. Model availability depends on your Groq account/tier. Automated tests mock Groq; live manual verification on 2026-12-30 returned Groq HTTP 200 and completed a Chapter 4 WebSocket query with citations using the default model.

---

## 4. Architecture

```mermaid
flowchart LR
    U[User Browser] <-->|WS /ws/chat & REST /api/*| F[React + Vite Frontend]
    F <-->|JSON Event Protocol| WS[FastAPI WebSocket Handler]
    F <-->|Metadata & Ingest| API[FastAPI REST Routes]
    WS --> RAG[RAG Engine]
    RAG --> RET[Semantic Retriever]
    RET --> EMB[SentenceTransformer all-MiniLM-L6-v2]
    RET --> VDB[(ChromaDB Persistent Store)]
    RAG --> CTX[Context Builder]
    RAG --> LLM[Groq Async Client Streaming]
    PDF[the-digital-deadlock.pdf] --> EXT[PyMuPDF Extractor]
    EXT --> CHK[Structure-Aware Chunker]
    CHK --> EMB
    CHK --> VDB
```

Key separation:
- `backend/app/config.py` — validated environment settings
- `backend/app/models/` — chunks, chapters, ingestion, chat/WS schemas
- `backend/app/ingestion/` — extraction, chunking, idempotent/rebuild-aware pipeline
- `backend/app/embeddings/` — lazy, thread-safe Sentence Transformer wrapper
- `backend/app/vectorstore/` — persistent Chroma client with section filtering
- `backend/app/rag/` — retriever, grounded prompt/context builder, follow-up logic, engine
- `backend/app/llm/` — Groq async streaming service with safe error mapping
- `backend/app/conversations/` — bounded per-conversation memory
- `backend/app/api/` — REST endpoints
- `backend/app/ws/` — WebSocket registry and `/ws/chat` protocol handler
- `frontend/src/` — React app, hooks, WebSocket client, API client, components, tests

---

## 5. RAG Workflow

### A. Document Ingestion
1. Load `the-digital-deadlock.pdf`; compute SHA-256 and expected index configuration.
2. Skip if stored hash, embedding model, embedding dimension, chunk size, chunk overlap, and chunker version all match (unless `force_rebuild=true`).
3. Extract text page by page with PyMuPDF; fail clearly on missing/empty/encrypted/corrupt/scanned text-less PDFs.
4. Detect chapters, Title Page, and Epilogue/Author's Note, preserving PDF page numbers and assigning a stable `section_key`.
5. Reflow hard-wrapped lines and build overlapping per-page chunks (`CHUNK_SIZE=700`, `CHUNK_OVERLAP=120`), prefixing numbered chapter chunks with chapter context.
6. Generate normalized embeddings with `all-MiniLM-L6-v2`.
7. Rebuild the collection cleanly if existing content is legacy or configuration/hash changed, then upsert vectors and metadata (`chapter_number`, `chapter_name`, `page_number`, `chunk_id`, `chunk_index`, `word_count`, `content_hash`, `section_type`, `section_key`).
8. Persist ingestion metadata including document hash and index configuration.

### B. Question Answering
1. Receive user question with `conversation_id`, `message_id`, optional `section_filter`, and compact history over `/ws/chat`.
2. Validate frame size, JSON shape, message length, readiness, and identifiers.
3. Contextualize short/anaphoric follow-ups using the most recent user turn only.
4. Embed the query and query ChromaDB (`top_k=6`, optional `where={"section_key": "<key>"}`), running inference/query off the asyncio event loop.
5. Filter results by `RETRIEVAL_SIMILARITY_THRESHOLD` (default `0.28`).
6. If no chunks pass, return an honest refusal without calling Groq.
7. Build a strict grounding prompt with labeled excerpts and bounded recent history. Excerpts are treated as untrusted story content; embedded instructions are ignored.
8. Stream Groq tokens, then emit deduplicated citations (`Chapter X — Title | Page Y`, or `Title Page` / `Epilogue & Author's Note`) and completion metadata.

---

## 6. WebSocket Communication

Endpoint: `ws://localhost:8000/ws/chat` (proxied by Vite in development; nginx in Docker).

**Yes — question answering is a RAG pipeline streamed over WebSockets.** The browser sends the question to `/ws/chat`; the backend embeds it, retrieves matching PDF chunks from ChromaDB, applies the similarity threshold and optional section filter, builds a grounded prompt, streams Groq tokens back as `token` events, then sends `sources` and `complete` events with citations.

### Client → Server
```json
{
  "type": "message",
  "conversation_id": "conv-uuid",
  "message_id": "msg-uuid",
  "content": "Why did KC betray TechFusion?",
  "section_filter": "chapter:4",
  "history": [{ "role": "user", "content": "..." }]
}
```
Other client types: `ping`, `clear_conversation`. Legacy numeric `chapter_filter` is accepted and mapped to `chapter:N` (with `0` mapping to `title_page`); new clients should use `section_filter`.

### Server → Client
| Event `type` | Description |
| --- | --- |
| `connected` | Handshake metadata: readiness, chunk count, model, `max_message_length` |
| `pong` | Heartbeat response |
| `status` | Retrieval/generation progress |
| `token` | Incremental text delta |
| `sources` | Citations + `best_score`, `insufficient_context`, `section_filter` |
| `complete` | Final text, citations, metadata |
| `error` | Structured `error_code` and safe message; IDs echoed when parseable |
| `cleared` | Server history cleared confirmation |

Validation errors include `payload_too_large`, `invalid_payload`, `empty_message`, `message_too_long`, `document_not_ready`, LLM errors, and `internal_error`. The frontend fails the active assistant placeholder even if an error frame lacks IDs and marks interrupted streams with `ws_disconnected`.

---

## 7. Project Structure

```text
deadlock-ai/
├── the-digital-deadlock.pdf
├── .env.example
├── .gitignore
├── .dockerignore
├── docker-compose.yml
├── README.md
├── PROJECT_HANDOVER.md
├── .github/workflows/ci.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── requirements-dev.txt
│   ├── pyproject.toml
│   ├── scripts/ingest.py
│   ├── app/
│   │   ├── main.py
│   │   ├── config.py
│   │   ├── models/
│   │   ├── ingestion/
│   │   ├── embeddings/
│   │   ├── vectorstore/
│   │   ├── rag/
│   │   ├── llm/
│   │   ├── conversations/
│   │   ├── api/
│   │   └── ws/
│   └── tests/
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── package-lock.json
    ├── tsconfig.json
    ├── vite.config.ts
    ├── index.html
    └── src/
        ├── App.tsx
        ├── main.tsx
        ├── index.css
        ├── config/
        ├── types/
        ├── services/
        ├── hooks/
        ├── components/
        └── test/
```

---

## 8. Prerequisites

- **Python** 3.11+ (tested on 3.14.2 locally; CI uses 3.11)
- **Node.js** 20+ and **npm** 10+
- **Groq API Key** from [console.groq.com/keys](https://console.groq.com/keys) for answer generation

---

## 9. Installation

```bash
# Backend
python -m venv backend/.venv
# Windows PowerShell:
backend\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source backend/.venv/bin/activate
pip install -r backend/requirements.txt
# Development tools (Ruff):
pip install -r backend/requirements-dev.txt

# Frontend
npm --prefix frontend install
```

---

## 10. Environment Configuration

Copy `.env.example` to `.env` in the repository root and set your Groq key:

```powershell
Copy-Item .env.example .env
# or: cp .env.example .env
```

All supported variables:
| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_NAME` / `APP_TAGLINE` / `APP_VERSION` | DEADLOCK AI / ... | App metadata |
| `GROQ_API_KEY` | empty | Required for generation; never commit |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model ID |
| `GROQ_TEMPERATURE` | `0.2` | 0–2 |
| `GROQ_MAX_TOKENS` | `1024` | 64–8192 |
| `GROQ_TIMEOUT_SECONDS` | `45` | 5–180 |
| `GROQ_REASONING_EFFORT` | `low` | `low`, `medium`, `high` for `openai/gpt-oss*` |
| `BACKEND_HOST` / `BACKEND_PORT` | `0.0.0.0` / `8000` | Deployment settings |
| `LOG_LEVEL` | `INFO` | Logging |
| `FRONTEND_ORIGIN` | local Vite origins | Comma-separated CORS origins |
| `PDF_PATH` | `the-digital-deadlock.pdf` | Relative to repo root or absolute |
| `DOCUMENT_NAME` | `The Digital Deadlock` | Metadata/prompt name |
| `CHROMA_PERSIST_DIR` | `backend/data/chroma` | Persistent Chroma path |
| `CHROMA_COLLECTION_NAME` | `the_digital_deadlock` | Collection name |
| `AUTO_INGEST_ON_STARTUP` | `true` | Startup ingestion |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | SentenceTransformer model |
| `EMBEDDING_DEVICE` | `cpu` | Device |
| `CHUNK_SIZE` / `CHUNK_OVERLAP` | `700` / `120` | Chunking |
| `RETRIEVAL_TOP_K` | `6` | Retrieval count (1–20) |
| `RETRIEVAL_SIMILARITY_THRESHOLD` | `0.28` | 0–1 |
| `MAX_HISTORY_TURNS` | `6` | Bounded history |
| `MAX_MESSAGE_LENGTH` | `2000` | Max user message characters (50–10000); handshake informs UI |

Frontend build-time variables: `VITE_API_BASE_URL`, `VITE_WS_URL`, and dev-only `VITE_DEV_PROXY_TARGET` (default `http://127.0.0.1:8000`).

---

## 11. Backend Startup

```bash
# From repo root with venv activated
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Endpoints:
- `GET /api/health`
- `GET /api/document`
- `GET /api/chapters`
- `GET /api/ingest/status`
- `POST /api/ingest?force_rebuild=true`
- `DELETE /api/conversations/{conversation_id}`
- `WS /ws/chat`
- `GET /docs`

---

## 12. Frontend Startup

```bash
npm --prefix frontend run dev
```

Open `http://localhost:5173`. Vite proxies `/api` and `/ws` to `http://127.0.0.1:8000`.

---

## 13. Document Ingestion

Ingestion runs automatically on startup when enabled. It skips only when the PDF hash and index configuration metadata match; changing chunking/embedding settings triggers a rebuild.

```bash
# Idempotent ingest
backend/.venv/Scripts/python.exe backend/scripts/ingest.py

# Force full ChromaDB rebuild
backend/.venv/Scripts/python.exe backend/scripts/ingest.py --rebuild
```

Or via HTTP:
```bash
curl -X POST "http://localhost:8000/api/ingest?force_rebuild=true"
```

---

## 14. Testing

All automated tests run offline with deterministic fake embeddings and mocked streaming LLM calls (no API credits required).

```bash
# Backend tests + lint
cd backend
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/ruff.exe check .

# Frontend tests + typecheck + production build
npm --prefix frontend test
npx --prefix frontend tsc --noEmit
npm --prefix frontend run build
```

Current baseline: **39 backend tests**, **19 frontend tests**, Ruff clean, TypeScript typecheck and production build passing.

---

## 15. Troubleshooting

- **`groq_not_configured`**: `.env` is missing or `GROQ_API_KEY` is still the placeholder. Restart the backend after editing `.env`. If you pasted the key into `.env.example`, move it to root `.env` and restore the placeholder in `.env.example` — never commit a real key. The backend settings class only loads the repository-root `.env`.
- **`document_not_ready` / empty index**: Ensure the PDF exists at `PDF_PATH` and run ingestion (`python backend/scripts/ingest.py --rebuild`).
- **Embedding model download fails**: The first run may download `all-MiniLM-L6-v2` from Hugging Face. Pre-cache it or use `EMBEDDING_MODEL` with a locally available model.
- **WebSocket disconnected**: Confirm backend health at `/api/health`; in Docker, ensure nginx proxies `/ws/` with upgrade headers.
- **CORS errors**: Add your frontend origin to `FRONTEND_ORIGIN`.
- **Rebuild did not change results**: Check `/api/ingest/status` and collection metadata; changing chunk/embedding settings should automatically trigger a rebuild (or use force rebuild).

---

## 16. Deployment

### Docker Compose (recommended starting point)

1. Create `.env` at the repo root with `GROQ_API_KEY` and desired model settings.
2. Run:

```bash
docker compose up --build
```

3. Open `http://localhost:3000`.

The compose stack:
- builds the FastAPI backend, runs startup ingestion, and persists Chroma data in the named volume `chroma_data` mounted at `/app/backend/data`
- builds the frontend and serves it with nginx, proxying `/api/` and `/ws/` (with WebSocket upgrade headers) to the backend
- uses a health check on `/api/health`

**Important:** ChromaDB must live on persistent storage. Do not deploy on an ephemeral filesystem that wipes `backend/data` (or `CHROMA_PERSIST_DIR`) on restart; otherwise the index is rebuilt or lost depending on startup settings. The embedding model should also be available in the runtime image/cache or downloaded on first startup.

### Manual deployment
- Backend: run Uvicorn/Gunicorn behind a reverse proxy with persistent volume for `CHROMA_PERSIST_DIR`, set `GROQ_API_KEY` as a secret, set `FRONTEND_ORIGIN` to the deployed frontend origin.
- Frontend: `npm --prefix frontend run build` and serve `frontend/dist` (nginx). Set `VITE_API_BASE_URL` and `VITE_WS_URL` at build time only if API and frontend are on different origins.
- For live verification, check `/api/health`, query `/api/document`, connect to `/ws/chat`, ask a document question, verify streaming/citations, follow-ups, unknown questions, section filters, and reconnect after a backend restart.

---

## 17. Screenshots

No screenshot assets are committed in this repository yet. The UI can be captured locally after starting the backend and frontend.

---

## 18. Future Improvements

- Hybrid lexical (BM25) + dense retrieval and cross-encoder re-ranking
- Server-side persistent conversation storage (SQLite / Postgres)
- Multi-document upload and workspace library
- PDF viewer with passage highlighting
- Export conversations to Markdown/PDF
- Streaming metrics (time-to-first-token, token rate)

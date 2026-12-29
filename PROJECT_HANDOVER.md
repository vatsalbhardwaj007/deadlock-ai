# DEADLOCK AI — Technical Handover Report

**Audit date:** 2026-12-29  
**Auditor:** OpenCode (static inspection + existing tests, no source modifications)  
**Repository root:** `C:\Users\abhil\OneDrive\Desktop\deadlock-ai`  
**Purpose:** Enable another AI coding agent to continue development without prior conversation context.

> **Audit method / evidence legend**
> - **[Verified]** — directly observed in source code, configuration, Git history, or persisted data.
> - **[Executed]** — command actually run during this audit, with result recorded.
> - **[Unverified / Assumption]** — inferred, not exercised live during this audit. Treat as a hypothesis to confirm.
> - No application code was modified, no dependencies were installed, and no commits were made. Only this report was created.
> - No secrets/API keys were present or disclosed. No `.env` exists in the repository; `GROQ_API_KEY` was unset in the environment.
>
> **POST-FIX UPDATE (2026-12-30):** The original audit findings below were addressed. See **Section 13** for the final implementation status, verification results, and remaining live-key-only checks.

---

## 1. PROJECT OVERVIEW

### 1.1 What the application does

DEADLOCK AI is a full-stack Retrieval-Augmented Generation (RAG) chatbot that answers natural-language questions about the PDF book *The Digital Deadlock* (`the-digital-deadlock.pdf`). It retrieves relevant passages from a local vector database and streams grounded answers with chapter/page source citations over a WebSocket.

Repository package identity: `deadlock-ai-backend` v1.0.0 (`backend/pyproject.toml`) and `deadlock-ai-frontend` v1.0.0 (`frontend/package.json`). App metadata in `backend/app/config.py` is `DEADLOCK AI`, tagline `"Intelligence Behind The Story."`, version `1.0.0`.

### 1.2 Intended functionality

- Ask questions about characters, plot, chapters, and concepts in *The Digital Deadlock*.
- Ground answers strictly in retrieved excerpts; refuse/say "not in story" when retrieval is below threshold.
- Stream answers token-by-token over WebSocket (`/ws/chat`) with status events, source metadata, completion, and structured errors.
- Show interactive source citations (`Chapter N — Title | Page P`, relevance score, excerpt snippet).
- Browse the indexed chapters via **Chapter Explorer** and restrict retrieval to a chosen chapter using ChromaDB metadata filtering.
- Manage multiple conversations in browser `localStorage`, with per-conversation chapter scope and bounded server-side history for follow-ups.
- Ingest/rebuild the vector index from CLI (`backend/scripts/ingest.py`) or from the **Document Information** modal (`POST /api/ingest?force_rebuild=true`).
- Expose REST metadata/health endpoints and OpenAPI docs.

### 1.3 Current development status

**Feature-complete local MVP, not yet committed/pushed, not configured for live LLM calls.**

[Verified] facts:
- Backend and frontend source trees are fully implemented under `backend/` and `frontend/`.
- The document PDF is 12 pages, contains 10 numbered chapters plus a title page and epilogue/author's note; extraction/chunking of the current PDF produces **30 chunks**.
- A persisted ChromaDB collection exists at `backend/data/chroma` with **30 vectors** (384 dimensions, cosine), metadata matching the current PDF SHA-256 (`407c87da00a0e23ccdbeb15df6c929056cf36ff43973dd0e9494854946099f43`), ingested at `2026-12-29T17:51:36.208955+00:00`. This indicates the real ingestion pipeline was previously run locally.
- Existing test suites pass: **19 backend tests**, **8 frontend tests**; frontend TypeScript `--noEmit` typecheck passes.
- [Verified] There is **no `.env` file** at repo root, `GROQ_API_KEY` is not present in the environment, and `get_settings().groq_configured` evaluated to `False`. Therefore, live Groq generation has not been verified in the current workspace and would return `groq_not_configured` at query time.
- [Verified] Git remote `origin/main` contains only a one-line `README.md`; all application code, configuration, tests, PDF, and the expanded README are uncommitted working-tree changes. See Section 11.
- No auth, deployment config, CI, Dockerfile, or server-side persistent conversation store exists.
- README's "Future Improvements" list is still unimplemented roadmap, not existing functionality.

---

## 2. TECHNOLOGY STACK

### 2.1 Backend

Declared in `backend/requirements.txt`; exact installed versions observed via `pip list` in `backend/.venv` [Verified]:

| Component | Declared constraint | Installed version |
| --- | --- | --- |
| Python | `>=3.11` (`pyproject.toml`) | **3.14.2** in `backend/.venv` |
| FastAPI | `>=0.115.0,<1.0.0` | 0.170.3 |
| Uvicorn (standard) | `>=0.32.0,<1.0.0` | 0.58.0 |
| websockets | `>=14.0,<16.0` | 15.0.1 |
| Pydantic | `>=2.10.0,<3.0.0` | 2.14.4 |
| pydantic-settings | `>=2.6.0,<3.0.0` | 2.16.4 |
| python-dotenv | `>=1.0.1,<2.0.0` | 1.2.5 (not imported directly in app code; pydantic-settings loads `.env`) |
| PyMuPDF (`pymupdf`) | `>=1.25.0,<2.0.0` | 1.28.2 |
| sentence-transformers | `>=3.3.0,<6.0.0` | 5.7.0 |
| ChromaDB | `>=0.6.0,<2.0.0` | 1.5.9 |
| groq SDK | `>=0.18.0,<2.0.0` | 1.7.0 |
| NumPy | `>=1.26.0,<3.0.0` | 2.6.0 |
| httpx | `>=0.28.0,<1.0.0` | 0.29.0 |
| pytest | `>=8.3.0,<10.0.0` | 9.2.0 |
| pytest-asyncio | `>=0.24.0,<2.0.0` | 1.5.0 |

Supporting transitive runtime libraries observed: `torch==2.16.0`, `transformers==5.27.1`, `tokenizers==0.23.3`, `scikit-learn==1.10.0`, `scipy==1.18.1`.

`backend/pyproject.toml` also configures:
- pytest: `testpaths = ["tests"]`, `asyncio_mode = "auto"`, `pythonpath = ["."]`, DeprecationWarning ignored.
- Ruff: `line-length = 100`, `target-version = "py311"`. **Ruff is not listed in requirements, no lint script exists, and it was not run.**

### 2.2 Frontend

Declared in `frontend/package.json`; actual installed via `npm ls --depth=0` [Verified]:

| Package | Declared range | Installed |
| --- | --- | --- |
| react | `^19.0.0` | 19.3.1 |
| react-dom | `^19.0.0` | 19.3.1 |
| lucide-react | `^0.475.0` | 0.475.0 |
| react-markdown | `^10.1.0` | 10.1.0 |
| remark-gfm | `^4.0.1` | 4.0.1 |
| vite | `^6.2.0` | 6.4.6 |
| @vitejs/plugin-react | `^4.3.4` | 4.7.0 |
| tailwindcss | `^4.0.14` | 4.3.5 |
| @tailwindcss/vite | `^4.0.14` | 4.3.5 |
| typescript | `^5.7.3` | 5.9.3 |
| vitest | `^3.0.7` | 3.2.7 |
| jsdom | `^26.0.0` | 26.1.0 |
| @testing-library/react | `^16.2.0` | 16.3.3 |
| @testing-library/jest-dom | `^6.6.3` | 6.9.1 |
| @testing-library/user-event | `^14.6.1` | 14.6.15 |
| @types/react | `^19.0.10` | 19.3.4 |
| @types/react-dom | `^19.0.4` | 19.3.0 |

Runtime tooling observed: **Node v24.13.0**, **npm 11.6.2** [Verified].
Frontend scripts: `dev`, `build` (`tsc -b && vite build`), `preview`, `test` (`vitest run`), `test:watch`. No lint script.

Styling: Tailwind CSS v4 via `@import "tailwindcss"; @theme {...}` in `frontend/src/index.css`; Inter/JetBrains Mono loaded from Google Fonts in `frontend/index.html`; dark obsidian theme; custom animations/prose styles.

### 2.3 AI models and APIs

| Purpose | Technology / Model | Notes |
| --- | --- | --- |
| Embeddings | Sentence Transformers **`all-MiniLM-L6-v2`** | Local, lazy-loaded; 384-dim normalized vectors; default device `cpu`. `EMBEDDING_MODEL`/`EMBEDDING_DEVICE` configurable. First load tries local cache only, then downloads from Hugging Face Hub (requires network unless cached). |
| LLM generation | **Groq API** via `groq.AsyncGroq` OpenAI-compatible chat completions, default model **`openai/gpt-oss-120b`** | Configurable via `GROQ_MODEL`; recommended alternate `openai/gpt-oss-20b` in `.env.example` comment. For `openai/gpt-oss*` models, code passes `reasoning_effort` (default `low`) and `include_reasoning: false`. Temperature 0.2, `max_completion_tokens` 1024, timeout 45s. |
| Vector DB | ChromaDB persistent local client (`PersistentClient`) | Cosine distance HNSW, collection `the_digital_deadlock`. |
| PDF parsing | PyMuPDF (`import pymupdf`) | Text extraction only; no OCR. |

No other external AI APIs are used. No OpenAI API, no hosted embeddings, no cloud vector database. Live Groq is **not configured** in the current workspace [Verified], so the model name/capability claims are code/config facts, not live-tested facts.

---

## 3. PROJECT ARCHITECTURE

### 3.1 Complete folder structure

```text
deadlock-ai/
├── the-digital-deadlock.pdf          # Source book PDF (12 pages, 203,604 bytes)
├── README.md                         # Expanded docs, TRACKED but currently modified
├── .env.example                      # Environment template (untracked)
├── .gitignore                        # Ignores env/secrets, venv, data, node_modules, dist (untracked)
├── PROJECT_HANDOVER.md               # This report (created by audit)
├── backend/
│   ├── requirements.txt              # Python dependency ranges
│   ├── pyproject.toml                # Project metadata, pytest + ruff config
│   ├── scripts/
│   │   └── ingest.py                 # CLI: ingest PDF or --rebuild Chroma collection
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                   # FastAPI factory, dependency wiring, lifespan, CORS, routers
│   │   ├── config.py                 # Pydantic Settings, env loading, resolved paths
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── routes.py             # REST endpoints
│   │   ├── conversations/
│   │   │   ├── __init__.py
│   │   │   └── manager.py            # In-memory per-conversation history store
│   │   ├── embeddings/
│   │   │   ├── __init__.py
│   │   │   └── service.py            # EmbeddingProvider protocol + SentenceTransformerService
│   │   ├── ingestion/
│   │   │   ├── __init__.py
│   │   │   ├── pdf_extractor.py      # PyMuPDF extraction, normalization, chapter detection, SHA-256
│   │   │   ├── chunker.py            # Structure-aware overlapping chunker
│   │   │   └── pipeline.py           # Idempotent ingest orchestration + status
│   │   ├── llm/
│   │   │   ├── __init__.py
│   │   │   └── groq_service.py       # Async Groq streaming client + LLMServiceError mapping
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── chat.py               # Citations, RetrievedChunk, ChatMessage, WS event models
│   │   │   └── document.py           # ExtractedPage, DocumentChunk, ChapterInfo, IngestionStatus
│   │   ├── rag/
│   │   │   ├── __init__.py
│   │   │   ├── retriever.py          # SemanticRetriever (embedding + Chroma query + threshold)
│   │   │   ├── context_builder.py    # Prompt, context block, follow-up contextualization, citations
│   │   │   └── engine.py             # RAGEngine.answer_stream orchestration
│   │   ├── vectorstore/
│   │   │   ├── __init__.py
│   │   │   └── chroma_store.py       # Persistent Chroma store, upsert, query, chapter aggregation
│   │   └── ws/
│   │       ├── __init__.py
│   │       ├── handler.py            # /ws/chat protocol handler
│   │       └── manager.py            # WebSocketConnectionManager (registry + per-client send locks)
│   ├── tests/
│   │   ├── conftest.py               # Fixtures: fake embedder, mock LLM, temp Chroma, indexed PDF store
│   │   ├── test_pdf_extractor.py     # 4 tests
│   │   ├── test_chunker.py           # 2 tests
│   │   ├── test_vectorstore.py       # 4 tests
│   │   ├── test_rag_engine.py        # 6 tests
│   │   └── test_api_and_websocket.py # 3 tests
│   ├── data/chroma/                  # Ignored persisted ChromaDB (30 vectors, matching PDF hash)
│   ├── .venv/                        # Ignored local virtual environment (deps installed)
│   └── .pytest_cache/                # Ignored
└── frontend/
    ├── package.json                  # Scripts + deps
    ├── package-lock.json             # Locked dependency tree
    ├── tsconfig.json                 # Strict TS, no emit, vitest globals
    ├── tsconfig.tsbuildinfo          # Ignored incremental build info
    ├── vite.config.ts                # React/Tailwind plugins, dev proxy, vitest jsdom config
    ├── index.html                    # HTML shell, fonts, meta
    ├── src/
    │   ├── main.tsx                  # React root (StrictMode)
    │   ├── App.tsx                   # Main application shell/state orchestration
    │   ├── index.css                 # Tailwind v4 theme, prose, animations
    │   ├── vite-env.d.ts
    │   ├── config/constants.ts       # App constants, suggested questions, API/WS URL resolution
    │   ├── types/chat.ts             # Shared TS types for messages, citations, API, WS events
    │   ├── services/
    │   │   ├── api.ts                # REST fetch wrappers
    │   │   └── wsClient.ts           # DeadlockWebSocketClient (reconnect + heartbeat)
    │   ├── hooks/
    │   │   ├── useChatSocket.ts      # WS client lifecycle + event dispatch
    │   │   └── useConversations.ts   # localStorage conversations CRUD
    │   ├── components/
    │   │   ├── BrandLogo.tsx
    │   │   ├── ChapterExplorerModal.tsx
    │   │   ├── ChatInput.tsx
    │   │   ├── InfoModal.tsx
    │   │   ├── MessageBubble.tsx
    │   │   ├── Sidebar.tsx
    │   │   ├── SourceCitations.tsx
    │   │   ├── TypingIndicator.tsx
    │   │   └── WelcomeScreen.tsx
    │   ├── test/
    │   │   ├── setup.ts              # jest-dom + scrollIntoView mock
    │   │   ├── App.test.tsx          # 2 integration tests
    │   │   ├── MessageBubble.test.tsx # 4 tests
    │   │   └── SourceCitations.test.tsx # 2 tests
    ├── dist/                         # Ignored existing production build output
    └── node_modules/                 # Ignored installed dependencies
```

### 3.2 Purpose of important backend files

| File | Key symbols / responsibility |
| --- | --- |
| `backend/app/config.py` | `PROJECT_ROOT`, `Settings` (pydantic-settings), `get_settings()` cached singleton. Reads `<repo>/.env`. Provides `resolved_pdf_path`, `resolved_chroma_dir`, `cors_origins`, `groq_configured`; validates chunk overlap, reasoning effort, numeric bounds. |
| `backend/app/main.py` | `create_app(settings=None, embedding_service=None, vector_store=None, llm_service=None, skip_auto_ingest=False)` factory. Builds shared services, attaches them to `app.state`, configures logging/CORS, includes routers, defines `GET /`. `lifespan` optionally runs startup ingestion via `asyncio.to_thread(pipeline.ingest, False)`. Module-level `app = create_app()`. |
| `backend/app/api/routes.py` | Router prefix `/api`: `GET /health`, `GET /document`, `GET /chapters`, `GET /ingest/status`, `POST /ingest` (body and/or query `force_rebuild`), `DELETE /conversations/{conversation_id}`. |
| `backend/app/ws/handler.py` | `/ws/chat`: accept, send `connected`, loop receiving text frames, validate `ClientChatEvent`, handle `ping`, `clear_conversation`, `message`; call `RAGEngine.answer_stream` and map each internal event to server events; map `LLMServiceError` and generic exceptions. |
| `backend/app/ws/manager.py` | `WebSocketConnectionManager`: UUID client registry, per-client `asyncio.Lock`, `connect`, `disconnect`, `send_event` returning `False` on failed/disconnected sends, `active_count`. |
| `backend/app/ingestion/pdf_extractor.py` | `compute_file_sha256`, `normalize_text`, `_detect_chapter_heading`, `extract_pdf_pages`, `PDFExtractionError`. Regexes `CHAPTER_HEADING_RE`, `BARE_CHAPTER_RE`, `EPILOGUE_HEADING_RE`. |
| `backend/app/ingestion/chunker.py` | `_reflow_lines`, `_split_long_unit`, `_tail_overlap`, `chunk_pages`. |
| `backend/app/ingestion/pipeline.py` | `IngestionPipeline.ingest(force_rebuild)`, `.status` snapshot, `.get_chapters()`. Lock-guarded, hash-based skip, reset on rebuild/hash change, persists ingestion metadata. |
| `backend/app/embeddings/service.py` | `EmbeddingProvider` protocol; `SentenceTransformerService.embed_documents`, `embed_query`, lazy `_get_model()` with thread lock and local-cache-then-download fallback. |
| `backend/app/vectorstore/chroma_store.py` | `ChromaVectorStore`: create/open collection, `count`, `get_collection_metadata`, `get_stored_document_hash`, `set_ingestion_metadata`, `reset`, `upsert_chunks` (batch 100), `query`, `list_chapters`. |
| `backend/app/rag/retriever.py` | `SemanticRetriever.retrieve(query, top_k, chapter_filter, similarity_threshold) -> (accepted_chunks, best_score)`. |
| `backend/app/rag/context_builder.py` | `SYSTEM_PROMPT`, `is_likely_follow_up`, `build_retrieval_query`, `build_context_block`, `build_llm_messages`, `deduplicate_citations`. |
| `backend/app/rag/engine.py` | `RAGStreamEvent` (`kind` in `status\|token\|sources\|complete`); `RAGEngine.answer_stream` orchestrates retrieval, threshold refusal, LLM streaming, citation emission, history append. |
| `backend/app/llm/groq_service.py` | `StreamingLLMProvider` protocol; `LLMServiceError(message, error_code)`; `GroqLLMService` with lazy `AsyncGroq`, streaming generator, structured error mapping. |
| `backend/app/conversations/manager.py` | `ConversationManager`: ordered in-memory store, max 200 conversations, max 40 messages/conversation, lock, `seed_if_empty`, append/get/clear/list, LRU eviction. |
| `backend/app/models/*.py` | Pydantic v2 schemas and enums; `ServerEvent` serialized via `model_dump_json()`. |

### 3.3 Purpose of important frontend files

| File | Key responsibility |
| --- | --- |
| `frontend/src/App.tsx` | Orchestrates conversations, metadata loading (`fetchHealth`, `fetchDocumentInfo`), chat prompt submission, WS callbacks (`handleToken`, `handleSources`, `handleComplete`, `handleError`), auto-scroll, modals, notices. |
| `frontend/src/config/constants.ts` | `APP_NAME`, `APP_TAGLINE`, `DOCUMENT_TITLE`, `SUGGESTED_QUESTIONS` (5), `STORAGE_KEY='deadlock_ai_conversations_v1'`, `API_BASE_URL` from `VITE_API_BASE_URL`, `getWebSocketUrl()` from `VITE_WS_URL` or current host `/ws/chat`. |
| `frontend/src/services/api.ts` | `fetchHealth`, `fetchDocumentInfo`, `fetchChapters`, `triggerIngestion`, `deleteServerConversation`; generic JSON error extraction. |
| `frontend/src/services/wsClient.ts` | `DeadlockWebSocketClient`: connect/disconnect, send JSON, event/status listeners, heartbeat every 25s, reconnect up to 10 attempts with exponential backoff capped at 10s. |
| `frontend/src/hooks/useChatSocket.ts` | Creates WS client on mount; tracks connection status, status message/stage, `activeMessageId` (derived `isStreaming`), handshake flags (`groqConfigured`, `groqModel`, `documentReady`, `chunkCount`), `sendMessage` (last 12 non-error messages as history), `clearServerConversation`, `reconnect`. |
| `frontend/src/hooks/useConversations.ts` | Loads/persists conversations to `localStorage`; active conversation selection; create/select/delete/clear; chapter filter; append/update message; auto-title from first user message. |
| `frontend/src/types/chat.ts` | TypeScript interfaces matching backend REST/WS payloads. |
| `frontend/src/components/*.tsx` | UI: sidebar, welcome, markdown message bubbles, citation pills with expandable excerpt/relevance bar, typing indicator, chat input (disabled unless WS connected & not streaming), chapter explorer with chapter filter, about/document modals including rebuild button. |

### 3.4 Frontend ↔ backend communication

[Verified] REST endpoints:

| Method & path | Handler | Purpose |
| --- | --- | --- |
| `GET /` | `main.py:root` | App name/tagline/version/link metadata |
| `GET /api/health` | `routes.py:health_check` | Service status, doc readiness, chunk count, ingestion state, Groq config/model, embedding model, retrieval settings, active WS connections |
| `GET /api/document` | `routes.py:get_document_info` | PDF file existence/size, page/chapter/chunk counts, embedding model, collection name, ingestion status, chapter summaries |
| `GET /api/chapters` | `routes.py:list_chapters` | Chapter summaries aggregated from Chroma metadata |
| `GET /api/ingest/status` | `routes.py:get_ingestion_status` | Current `IngestionStatus` snapshot |
| `POST /api/ingest?force_rebuild=bool` | `routes.py:trigger_ingestion` | Run ingestion in worker thread (`asyncio.to_thread`); accepts optional JSON body `{force_rebuild}` too; returns status or HTTP 500 on failure |
| `DELETE /api/conversations/{conversation_id}` | `routes.py:clear_conversation` | Clear server-side in-memory history for a conversation ID (validates non-empty/len ≤128) |
| `WS /ws/chat` | `ws/handler.py:chat_websocket` | Streaming chat protocol |
| `GET /docs` | FastAPI default | OpenAPI docs (README mentions) |

Dev proxy in `frontend/vite.config.ts`: Vite server on port 5173 (`host: true`) proxies `/api` to `VITE_DEV_PROXY_TARGET` (default `http://127.0.0.1:8000`) and `/ws` to corresponding `ws://` target. In production, frontend uses same-origin URLs unless `VITE_API_BASE_URL` / `VITE_WS_URL` are set at build time.

CORS: `allow_origins=FRONTEND_ORIGIN` comma-separated (default `http://localhost:5173,http://127.0.0.1:5173`), `allow_credentials=True`, methods `GET, POST, DELETE, OPTIONS`, headers `Content-Type, Authorization`.

### 3.5 Data flow

**Ingestion flow** [Verified by code; existing persisted result verified]:
1. `Settings.resolved_pdf_path` → `the-digital-deadlock.pdf` at repo root.
2. `IngestionPipeline.ingest(force_rebuild)` computes file SHA-256 and reads stored `document_hash` from Chroma collection metadata.
3. If hash matches and chunk count > 0 and `force_rebuild=False`, returns `READY` with `skipped_duplicate=True`.
4. Otherwise `extract_pdf_pages` validates file, opens with PyMuPDF, extracts per-page text, normalizes, detects chapter metadata, returns `ExtractedPage[]` + hash.
5. `chunk_pages` reflows lines, builds paragraph/sentence units, creates overlapping chunks per page with chapter prefix, unique `chunk_id` and content hash.
6. `SentenceTransformerService.embed_documents` produces normalized vectors.
7. If rebuild requested or stored hash differs, `ChromaVectorStore.reset()` deletes/recreates collection; `upsert_chunks` writes documents, metadata, embeddings in batches of 100.
8. `set_ingestion_metadata` persists document hash, page/chapter/chunk counts, timestamp on collection metadata.
9. `IngestionStatus` updated (`IDLE → RUNNING → READY|FAILED`) and exposed via API/health.

**Question answering flow** [Verified by code/tests with mocked LLM]:
1. User types prompt in `ChatInput`; `App.submitPrompt` appends user + empty assistant placeholder messages to UI conversation and calls `useChatSocket.sendMessage`.
2. Client sends WS `message` event with conversation ID, message ID, content, optional chapter filter, and compact history (last 12 non-error messages).
3. Server handler validates frame/model; rejects invalid/large/empty/too-long; checks vector store count > 0; seeds server history from client only if server has no record for that conversation ID.
4. `RAGEngine.answer_stream` emits `status: retrieving`; `build_retrieval_query` may augment short/anaphoric follow-ups with last user turn.
5. `SemanticRetriever.retrieve` embeds query (`embed_query`), queries Chroma (`top_k=6`, optional `where={"chapter_number": N}`), converts distance to similarity `1 - distance` clamped [0,1], returns chunks above threshold (`0.28` default) and best score.
6. If no chunks pass: append user + refusal assistant messages to server history, emit `token` with refusal, `sources` empty + `insufficient_context=True`, `complete`; **LLM is not called**.
7. Otherwise: deduplicate citations (max 5), build prompt/messages, emit `status: generating`, stream Groq deltas as `token` events, collect full answer.
8. Append user + assistant messages (with sources) to server history only after successful generation; emit `sources` and final `complete` events.
9. Handler forwards events over WS; frontend accumulates tokens into assistant message, applies sources/metadata, marks streaming complete on `complete`, or renders error alert on `error`.
10. Conversation list/messages persist to browser `localStorage`; server history is in-memory only and lost on restart (can be reseeded from client history).

---

## 4. RAG IMPLEMENTATION

### 4.1 PDF processing

File: `backend/app/ingestion/pdf_extractor.py` [Verified].

- Uses `pymupdf` (`pymupdf.open(str(path))`), reads each page with `page.get_text("text")`.
- Validation raises `PDFExtractionError` for: missing path, non-file path, 0-byte file, failed open (corrupt), `doc.needs_pass` (encrypted/password-protected), zero pages, per-page extraction failure, and zero total extractable characters/pages (e.g., scanned images).
- Skips blank pages with a warning; pages are numbered from 1 using original PDF index so citations reference real PDF pages.
- Computes full-file SHA-256 (`compute_file_sha256`, 64K blocks) for ingestion dedup/change detection.
- No OCR fallback for scanned/image-only PDFs; they fail with "contains no extractable text".

### 4.2 Text extraction and structure detection

Files: `pdf_extractor.py`, `chunker.py` [Verified].

- `normalize_text`: converts CRLF/CR to LF, removes soft hyphens (`\u00ad`), replaces NBSP with space, strips trailing whitespace, collapses runs of blank lines to at most one blank line, strips outer whitespace.
- Chapter detection inspects the **first 5 non-empty lines** of each page:
  - `CHAPTER_HEADING_RE`: `Chapter <1-3 digits> [:-–—] <title>` (case-insensitive).
  - `BARE_CHAPTER_RE`: bare `Chapter <N>`; uses the next non-empty line as title, else `Chapter N`.
  - If heading found: sets chapter number/title, `section_type="chapter"`, `is_chapter_start=True`.
  - Page 1 with no heading: `chapter_number=0`, `chapter_name="Title Page"`, `section_type="title"`, `is_chapter_start=True`.
  - Epilogue/ending: first line of cleaned page matches `THE END`, `Author's Note:`, or `Epilogue:` → `chapter_number=0`, `chapter_name="Epilogue & Author's Note"`, `section_type="epilogue"`, `is_chapter_start=True`.
  - Pages without a detected heading inherit the current chapter number/name/section; initially `Front Matter` / `front_matter` with chapter 0.
- `chunker._reflow_lines`: joins hard-wrapped PDF lines into paragraphs separated by blank lines or `---`; keeps chapter title lines and `THE END` as standalone paragraphs; starts a new paragraph when a dialogue quote line follows a sentence-ending previous line. It does not semantically reflow cross-page content (pages processed separately).
- Verified on the included PDF: 12 extracted pages; page 1 title, pages 2–11 chapters 1–10, page 12 epilogue. Titles/pages match tests and `list_chapters` output.

### 4.3 Chunking strategy

File: `backend/app/ingestion/chunker.py` [Verified].

- Configuration: `CHUNK_SIZE=700`, `CHUNK_OVERLAP=120` characters (Settings bounds: chunk_size 200–4000, overlap 0–1000, overlap < chunk_size; chunker itself requires chunk_size ≥100).
- Processing is **per page**; chunks never span pages (preserves exact page attribution, but can split context at page boundaries).
- Boundaries:
  - Reflowed page text split into paragraphs; paragraphs longer than `chunk_size` split by sentence regex `SENTENCE_SPLIT_RE` (`(?<=[.!?"”])\s+(?=[A-Z"“'0-9])`), then fallback word split if still one sentence.
  - Units packed into chunks up to `chunk_size`; when adding a unit would exceed, current chunk emitted and ~`chunk_overlap` trailing text (word-boundary approximated by `_tail_overlap`) is prepended to next chunk only if it leaves room for the unit within `chunk_size`.
  - Tiny trailing page fragment (`< max(120, chunk_overlap)`) merged into prior chunk if combined length ≤ `chunk_size * 1.35`; otherwise kept.
  - For numbered chapters, prefix `Chapter N: <Title>` is prepended to every chunk in that chapter (even continuation chunks) for retrieval context; this prefix is included in chunk text, embeddings, word counts, and citation excerpts.
  - `chunk_id = f"ch{chapter:02d}_p{page:02d}_{local_idx:02d}"`.
  - `content_hash = sha256(f"{document_name}|p{page}|c{chapter}|{chunk_text}")[:16]`.
- Actual results on current PDF [Executed via script]: **30 chunks**, character lengths min 53 / max 728 / avg 530.3. Chunk counts: title page 1; chapters 1–10 = 3,3,2,3,3,3,3,3,2,3; epilogue/author's note 1. Title page chunk is short (53 chars / 11 words).

### 4.4 Embedding model

File: `backend/app/embeddings/service.py` [Verified].

- Default `EMBEDDING_MODEL=all-MiniLM-L6-v2`, `EMBEDDING_DEVICE=cpu`.
- `SentenceTransformerService` lazily loads model on first embed call, guarded by `threading.Lock`; first tries `SentenceTransformer(..., local_files_only=True)`, then falls back to downloading from Hugging Face Hub.
- `embed_documents` batches with `batch_size=32`, `normalize_embeddings=True`, returns Python float lists.
- `embed_query` normalizes and returns one float list; raises `ValueError` for empty query.
- Vector dimension 384 confirmed by persisted Chroma collection schema (`collections.dimension = 384`) [Verified]. The collection metadata does **not** record which embedding model/params generated vectors; this matters for reindex detection (see Section 8).
- Tests use `DeterministicEmbeddingService` (128-dim hashed bag-of-words) rather than the real model; real query embedding was not exercised during this audit.

### 4.5 Vector database

File: `backend/app/vectorstore/chroma_store.py` [Verified].

- ChromaDB persistent local client at `CHROMA_PERSIST_DIR` (default `backend/data/chroma`, resolved relative to repo root); telemetry disabled (`anonymized_telemetry=False`).
- Collection name `CHROMA_COLLECTION_NAME` (default `the_digital_deadlock`); created with `metadata={"hnsw:space": "cosine"}`.
- Stored per-chunk metadata (`DocumentChunk.to_chroma_metadata`): `document_name`, `chapter_number` (int), `chapter_name`, `page_number`, `chunk_id`, `chunk_index`, `word_count`, `content_hash`, `section_type`.
- Upsert batches of 100 using IDs = `chunk_id`; re-upserting same chunks updates rather than duplicates.
- Collection metadata (stored separately) after ingestion: `document_name`, `document_hash`, `total_pages`, `total_chapters`, `total_chunks`, `ingested_at`; `set_ingestion_metadata` removes `hnsw:space` before `modify()` to avoid Chroma restriction.
- `query`: guards empty collection; builds optional `where={"chapter_number": int(chapter_number)}`; `n_results=min(max(1, top_k), total_collection_count)`; converts cosine distance to similarity `max(0, min(1, 1 - distance))`; sorts descending by similarity. If chapter filter has fewer matches than n_results, Chroma returns available matches (handled).
- `list_chapters`: scans all documents/metadata (`collection.get(include=["documents","metadatas"])`), aggregates buckets by `(chapter_number, chapter_name)`, page sets, chunk/word counts, earliest chunk preview; sorts numbered chapters first ascending then chapter 0 sections by first page; builds `ChapterInfo` with `display_title`, page list, preview (cleaned of repeated chapter heading, max 180 chars).
- Current persisted collection [Executed read]: collection `the_digital_deadlock`, 30 vectors, dimension 384, cosine space, metadata above with hash `407c87da...099f43`, ingested `2026-12-29T17:51:36.208955+00:00`, chapters: 10 numbered chapters pages 2–11, Title Page page 1 (1 chunk), Epilogue & Author's Note page 12 (1 chunk).

### 4.6 Retrieval strategy

Files: `backend/app/rag/retriever.py`, `rag/engine.py` [Verified].

- Dense semantic similarity only (no BM25, no keyword filter, no cross-encoder reranking, no MMR/diversity, no score fusion).
- Default `RETRIEVAL_TOP_K=6`, `RETRIEVAL_SIMILARITY_THRESHOLD=0.28` (configurable 1–20 and 0–1).
- `SemanticRetriever.retrieve` embeds the query, queries Chroma with optional chapter number filter, computes `best_score = max(similarity)` across candidates, accepts only candidates with `similarity_score >= threshold`, logs debug counts, returns `(accepted, best_score)`. If no candidates, returns `([], 0.0)`.
- If accepted list is empty, `RAGEngine.answer_stream` returns a deterministic refusal message without calling the LLM, appends both turns to history, and emits `insufficient_context=True`.
- Follow-up retrieval query augmentation: `is_likely_follow_up` returns True if query has ≤5 words OR matches a regex of pronouns/common follow-up phrases (`he`, `she`, `it`, `that`, `this`, `why did`, `how did`, `what happened`, `elaborate`, `tell me more`, `also`, etc.). If True, `build_retrieval_query` appends `" (context: <last user message first 220 chars>)"` unless identical. This only affects the embedding query; the LLM still gets bounded history separately.
- No max score check other than threshold; no query rewriting via LLM.

### 4.7 LLM integration

File: `backend/app/llm/groq_service.py` [Verified by code; live calls unverified].

- `GroqLLMService` holds stripped API key, model, temperature, max tokens, timeout, reasoning effort. Lazily constructs `groq.AsyncGroq(api_key=..., timeout=...)` on first `stream_chat`; raises `LLMServiceError("...not configured...", "groq_not_configured")` if key empty or literal placeholder `"your_groq_api_key_here"`.
- `_build_kwargs`: `model`, `messages`, `temperature`, `max_completion_tokens`, `stream=True`; if model starts with `openai/gpt-oss`, adds `reasoning_effort` and `include_reasoning=False`.
- `stream_chat` awaits `client.chat.completions.create(**kwargs)`, iterates async stream, yields `delta.content` when present, skips empty choices/deltas.
- Error mapping:
  - `AuthenticationError` → `groq_auth_error`
  - `RateLimitError` → `groq_rate_limit`
  - `APITimeoutError` → `groq_timeout`
  - `APIConnectionError` → `groq_connection_error`
  - `APIStatusError` 404 → `groq_model_unavailable` (mentions configured model + recommended `openai/gpt-oss-120b`); other status → `groq_api_error`
  - other `APIError` → `groq_api_error`
  - `LLMServiceError` re-raised
  - unexpected exceptions → `groq_unexpected_error`
- No retry logic in app code beyond SDK defaults; no explicit client close on shutdown (see Section 8).
- Default model `openai/gpt-oss-120b`; README comment claims `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` are Enterprise-only on Groq as of Aug 2026 [Unverified external claim; code simply defaults to gpt-oss-120b].

### 4.8 Prompt construction

File: `backend/app/rag/context_builder.py` [Verified].

`build_llm_messages(user_query, chunks, history, max_history_turns=6, chapter_filter=None)` creates:
1. `system` message = `SYSTEM_PROMPT`: "You are DEADLOCK AI..." strict grounding rules: use only provided excerpts, do not invent outside facts, state if insufficient, synthesize across excerpts, track conversation for follow-ups, cite chapter/page naturally like `*(Chapter 4, Page 5)*`, premium literary tone, clean markdown, avoid robotic preamble.
2. Bounded history: last `max_history_turns * 2` messages (default last 12), including user/assistant roles with stored content.
3. `user` message containing:
   - `STORY EXCERPTS FROM "The Digital Deadlock":`
   - optional scope note: for `chapter_filter > 0`: `Active filter: Answer strictly from Chapter N excerpts below.`; for `chapter_filter == 0`: `Active filter: Answer strictly from the Title/Epilogue excerpts below.`
   - `build_context_block`: each accepted chunk formatted with header `[Excerpt i | Chapter N — <Name> | Page P | Relevance: 0.xx]` (or `[Excerpt i | <section name> | Page P | Relevance: 0.xx]` for chapter 0) followed by chunk text, separated by `\n\n---\n\n`.
   - `USER QUESTION: <question>`
   - instruction to answer clearly grounded citing chapter/page and say if excerpts don't contain the answer.
- No token counting/truncation of chunks or history beyond counts; with defaults top_k 6 and history 12 messages fits typical context, but long assistant answers/history can grow.

### 4.9 Source attribution

Files: `backend/app/models/chat.py`, `rag/context_builder.py`, `rag/engine.py`, frontend `SourceCitations.tsx` [Verified].

- `RetrievedChunk.to_citation(max_excerpt_len=240)`:
  - collapses whitespace of chunk text; truncates to 240 chars with ellipsis;
  - label: `Chapter {n} — {chapter_name} | Page {page}` for numbered chapters, else `{chapter_name} | Page {page}`;
  - includes `chunk_id`, `document_name`, `chapter_number`, `chapter_name`, `page_number`, rounded similarity score (4 decimals).
- `deduplicate_citations(chunks, max_citations=5)` deduplicates by `chunk_id` only, preserves retrieval order. (Multiple chunks from same page can still produce multiple citation pills; dedup is not by page/chapter.)
- Sources are metadata-derived from retrieved chunks, **not parsed from the LLM's answer**. The LLM is instructed to include inline chapter/page citations, but there is no programmatic verification that inline citations match the retrieved excerpts or that claims are actually supported.
- WebSocket emits `sources` event then `complete` with the same citations; frontend renders pills showing `Ch N · p.P` / chapter name / match %, expandable to label, score bar (`Math.max(8, pct)%`), and `excerpt` in quotes. Excerpt is the first 240 chars of the chunk, not necessarily the exact sentence used in the answer.
- `sources` event and `complete` metadata include `best_score`, `insufficient_context`, `chapter_filter`; complete also includes `model`.

---

## 5. WEBSOCKET IMPLEMENTATION

### 5.1 Endpoint and connection setup

- Endpoint: `WS /ws/chat` (`backend/app/ws/handler.py:18`).
- Dev: client resolves `VITE_WS_URL` or `${ws|wss}://${window.location.host}/ws/chat`; Vite proxies `/ws` to `ws://127.0.0.1:8000` by default (`vite.config.ts`).
- On connect (`ws_manager.connect`): `websocket.accept()`, assign UUID `client_id`, store websocket + per-client `asyncio.Lock`, log active count.
- Server immediately sends `connected` event with `content="Connected to DEADLOCK AI."` and metadata: `client_id`, `document_name`, `document_ready` (`count()>0`), `chunk_count`, `groq_configured`, `groq_model`, `max_message_length`.

### 5.2 Event protocol

All frames are JSON text. Server envelopes include `type`, optional `conversation_id`, `message_id`, `content`, `stage`, `sources`, `metadata`, `error_code`, and `timestamp` (UTC ISO generated by Pydantic default) [Verified from models].

**Client → Server** (`ClientChatEvent` in `backend/app/models/chat.py`):

| Field | Type | Constraints |
| --- | --- | --- |
| `type` | literal | `"message" \| "ping" \| "clear_conversation"` |
| `conversation_id` | optional string | max 128 |
| `message_id` | optional string | max 128 |
| `content` | optional string | max 4000 (model-level; runtime settings default max 2000) |
| `chapter_filter` | optional int | 0–999; null/absent = all chapters |
| `history` | optional list of `{role, content}` | client fallback history for server seeding |

**Server → Client** (`ServerEventType`):

| `type` | Payload | When |
| --- | --- | --- |
| `connected` | content + metadata handshake | after accept |
| `pong` | content `"pong"` | reply to client `ping` |
| `status` | `stage` (`retrieving`/`generating`), `content`, IDs | RAG progress |
| `token` | `content` delta, IDs | streamed LLM token or deterministic refusal |
| `sources` | `sources[]`, metadata `{best_score, insufficient_context, chapter_filter}`, IDs | after generation or refusal |
| `complete` | final `content`, `sources[]`, metadata `{best_score, insufficient_context, chapter_filter, model}`, IDs | terminal success/refusal event |
| `error` | `error_code`, user-safe `content`, IDs when available | validation/LLM/internal errors |
| `cleared` | `conversation_id`, content `"Conversation history cleared."` | reply to `clear_conversation` |

Message flow order for a normal successful question: `status(retrieving)` → (`status(generating)`) → `token` × N → `sources` → `complete`. For insufficient retrieval: `status(retrieving)` → `token` (full refusal) → `sources` (empty, insufficient=true) → `complete` (insufficient=true). For errors during LLM stream: `status(retrieving)` (+ maybe `status(generating)`, tokens already emitted) → `error`. [Verified from engine/handler/tests]

### 5.3 Streaming implementation

- `RAGEngine.answer_stream` is an async generator yielding internal `RAGStreamEvent(kind, content, stage, sources, best_score, insufficient_context)` events.
- `ws/handler.py` iterates `async for rag_event in rag_engine.answer_stream(...)`, constructs a `ServerEvent`, and calls `await ws_manager.send_event(client_id, event)` for every status/token/sources/complete event. If `send_event` returns `False` (client disconnected), it breaks out of the loop.
- `GroqLLMService.stream_chat` yields content deltas from Groq's async stream; `RAGEngine` forwards each delta as a `token` event and accumulates full text.
- Per connection, the receive loop is serial: one message is fully processed/streamed before the next frame is read. Frontend also enforces a single active stream via `isStreaming`/`activeMessageId` and disables input.
- No message-level cancellation, no batching/coalescing of token frames, no backpressure beyond awaited sends.

### 5.4 Connection management

- `WebSocketConnectionManager` (`ws/manager.py`): dict of UUID → `WebSocket`/`asyncio.Lock`; `send_event` serializes one client's events with its lock, catches send exceptions and returns `False`; `disconnect` removes entries; `active_count` exposed in `/api/health`.
- On `WebSocketDisconnect` or outer exception, `finally` calls `ws_manager.disconnect(client_id)`. Logs connection/disconnection.
- Frontend `DeadlockWebSocketClient` (`services/wsClient.ts`):
  - Connect guard avoids duplicate open/connecting sockets; auto-connect on hook mount.
  - Statuses: `connecting`, `connected`, `reconnecting`, `disconnected`.
  - Heartbeat: every 25s sends `{type:"ping"}`; server replies `pong`; client ignores pong content (no missed-pong timeout).
  - On close (unless manually closed): `scheduleReconnect()` up to 10 attempts; delay `min(1000 * 2^attempt, 10000)` ms; resets attempts to 0 on open.
  - Manual reconnect button calls `disconnect()` then `connect()`; only rendered when status is `disconnected`.
- No authentication, no per-user identity, no server-side idle/read timeout, no max connection limit.

### 5.5 Error handling

Backend [Verified]:
- Raw text frame longer than `settings.max_message_length * 10` (default 20,000 chars) → `error` `payload_too_large` (no conversation/message IDs echoed).
- JSON validation failure (`ValidationError`) → `error` `invalid_payload` (safe message; no IDs).
- Empty/whitespace content → `empty_message` with IDs.
- Content longer than `settings.max_message_length` → `message_too_long` with IDs (but note model max_length 4000 may reject first if configured >4000).
- Vector store empty → `document_not_ready` with message telling user to verify PDF/run ingestion.
- `LLMServiceError` → `error` with its `error_code` + message, IDs included.
- Any other exception → logs traceback, sends `internal_error` with generic user-safe message, IDs included.
- Unknown/missing fields: Pydantic rejects unknown event `type`; `extra` defaults ignore unknown fields.
- `ClientChatEvent.history` seeding only if server has no existing non-empty history; invalid role/content filtered, content truncated to 2000 chars, last 40 kept.

Frontend [Verified]:
- Parses JSON frames, ignores malformed frames silently.
- Handles `connected`, `status`, `token`, `sources`, `complete`, `error`; `pong`/`cleared` are effectively ignored (no dedicated UI need).
- On `error` with both `conversation_id` and `message_id`: marks that assistant message as error (`isError`, `errorCode`) and clears streaming state. **If either ID is missing, the assistant placeholder remains `isStreaming: true` forever** (see Section 8).
- On `send()` failure (socket not OPEN): `App.submitPrompt` replaces assistant placeholder with local `ws_disconnected` error message and ends streaming.
- If backend REST metadata fails: `App` shows banner "Backend API is unreachable..."; no automatic retry.

---

## 6. COMPLETED FEATURES

### 6.1 Fully implemented and verified

**Verified by passing automated tests + code inspection:**
- PDF extraction from real PDF (12 pages, exact chapter titles/pages, title and epilogue detection) and explicit errors for missing/empty/corrupt PDFs.
- Structure-aware chunking with unique IDs, chapter prefixing, metadata integrity, overlap/size validation.
- ChromaDB vector store: persistent collection, cosine search, chapter metadata filter (tested chapter 4), upsert idempotency, chapter aggregation (10 numbered chapters), ingestion pipeline skip-duplicate and force-rebuild behavior.
- RAG engine: grounded retrieval with threshold, deterministic refusal without LLM call, multi-chapter retrieval, follow-up history inclusion, LLM error propagation without polluting history, follow-up query contextualization, citation generation/dedup.
- REST `/api/health`, `/api/document`, `/api/chapters`; WS `/ws/chat` full lifecycle (`connected`, `ping/pong`, `status`, `token`, `sources`, `complete`) with chapter filter; WS validation errors (`empty_message`, `invalid_payload`) and LLM error event mapping; `clear_conversation`.
- Frontend: welcome screen/suggested questions, metadata loading banner/live status, sending message over WS, token streaming, citations pills, new conversation switch, message rendering (user/markdown/typing/error), citation expand/collapse/empty state.
- Frontend TypeScript typecheck passes (`tsc --noEmit`).

**Verified by inspection/persisted state (not necessarily exercised live in this audit):**
- Real document ingestion was run previously: persisted Chroma collection has 30 chunks, 384 dims, matching PDF SHA-256 and expected metadata.
- All UI components exist and are wired: Sidebar, ChatInput, ChapterExplorerModal, InfoModal (About/Document + rebuild), SourceCitations, MessageBubble, WelcomeScreen, TypingIndicator, BrandLogo.
- Conversation persistence in browser `localStorage` (`deadlock_ai_conversations_v1`), auto-title from first user message, chapter filter per conversation.
- REST ingestion trigger, ingestion status endpoint, conversation DELETE endpoint, CLI ingestion script exist.
- WebSocket automatic reconnect, exponential backoff, 25s heartbeat, connection status UI and manual reconnect button exist.
- Dark/responsive Tailwind UI classes and markdown rendering (`react-markdown` + `remark-gfm`) exist.
- CORS configuration, logging setup, lazy embedding model loading, structured Groq error mapping exist.

### 6.2 Implemented but not verified live

- **Live Groq generation**: no `GROQ_API_KEY`; code path only tested with `MockStreamingLLM`. The actual `openai/gpt-oss-120b` model availability, `reasoning_effort`/`include_reasoning` parameter acceptance, and token stream behavior are [Unverified].
- **Real embedding model query path**: tests use deterministic fake embeddings; real `SentenceTransformerService` load/download/encoding at query time was not executed. Persisted 384-dim data strongly suggests prior success, but first-load latency/cache state on this machine is [Unverified].
- **Startup auto-ingestion lifespan** with real model: tests use `skip_auto_ingest=True` and injected temp store; production lifespan path with real PDF/model was not run.
- **Chapter Explorer frontend filtering flow**, modal rebuild flow, InfoModal status display, Sidebar mobile interactions, ChatInput behavior, disconnect/reconnect UI: implemented, no automated tests.
- **Live REST ingestion/status/delete endpoints** and CLI `ingest.py`: implemented, not executed in audit.
- **Frontend production build** (`npm run build`): `frontend/dist` exists but build was not rerun; TS typecheck was run instead.
- **Responsive/visual/accessibility behavior**: classes exist, no browser/manual verification.

---

## 7. INCOMPLETE FEATURES / GAPS

### 7.1 Explicitly listed as future work in README (not implemented)
- Hybrid lexical (BM25) + dense retrieval with cross-encoder re-ranking.
- Server-side persistent conversation storage (SQLite/Postgres).
- Multi-document upload / workspace library.
- Exact sentence-level PDF passage highlighting in an integrated viewer.
- Export conversations to Markdown/PDF.
- Streaming metrics (time-to-first-token, token rate).

### 7.2 Not present / unfinished infrastructure
- No authentication/authorization, API keys for app users, rate limiting, or usage quotas.
- No server-side conversation persistence; restart loses server history (mitigated only by client history seeding).
- No Dockerfile, docker-compose, CI workflow (`.github` absent), deployment manifests, license, or CONTRIBUTING docs.
- No `.env` configured for live generation (setup step incomplete).
- No CI/lint enforcement: Ruff configured in `pyproject.toml` but not installed/scripted; frontend has no lint script.
- No OCR pipeline for scanned PDFs.
- No document upload endpoint; source PDF fixed via `PDF_PATH`.
- No ingestion progress streaming/polling; `POST /api/ingest` is synchronous request and modal has no progress indicator beyond spinner.
- No screenshot assets despite README Section 16 placeholder.
- No multi-user isolation/ownership on conversations; conversation IDs are client-generated UUIDs and only in-memory keyed by ID.
- No server-side WebSocket idle timeout, pong tracking, or backpressure.
- No automated browser E2E tests or live Groq/embedding integration tests.

---

## 8. BUGS AND TECHNICAL DEBT

Prioritized findings from direct code inspection unless noted. File:line references are repository-relative.

### High priority

1. **Chapter-filter collision for chapter number 0 (Title Page vs Epilogue)**
   - Both `Title Page` and `Epilogue & Author's Note` have `chapter_number=0` (`backend/app/ingestion/pdf_extractor.py:146-154`, persisted metadata confirms).
   - Selecting either chapter in `frontend/src/components/ChapterExplorerModal.tsx:90` passes `0`; `frontend/src/App.tsx:146-148` resolves `activeChapter` by `chapter_number===0` and picks the first match (`Title Page`).
   - Backend filters `where={"chapter_number": 0}` (`backend/app/vectorstore/chroma_store.py:137-139`), retrieving from both title and epilogue; context builder label says "Title/Epilogue" (`backend/app/rag/context_builder.py:98-103`); inside the modal both Title Page and Epilogue rows appear selected (`ChapterExplorerModal.tsx:90`).
   - Result: "strict" per-chapter filtering is incorrect for the two non-chapter sections. Need a filter key including `section_type`/chapter name or a separate section selector.

2. **Manual WS reconnect can corrupt the new connection / duplicate sockets**
   - `DeadlockWebSocketClient.disconnect()` closes the socket and nulls `this.ws`; `connect()` immediately creates a new socket and sets `this.ws = newSocket` (`frontend/src/services/wsClient.ts:18-61,63-75`; invoked from `frontend/src/hooks/useChatSocket.ts:169-172`).
   - The old socket's `onclose` closure later runs without checking `if (this.ws !== socket) return`: it calls `stopHeartbeat()` (stopping the new socket's timer) and `this.ws = null` (forgetting the new socket), then `scheduleReconnect()` because `manuallyClosed` was reset to false by `connect()`. This can spawn duplicate connections and lose the active reference.
   - Also `socket.onerror` is empty; connection errors rely on `onclose`.

3. **Frontend assistant placeholder can remain stuck in "typing" on server error without message IDs**
   - Server `payload_too_large` (`backend/app/ws/handler.py:53-62`) and `invalid_payload` (`64-75`) emit `error` without `conversation_id`/`message_id`.
   - `frontend/src/hooks/useChatSocket.ts:102-114` clears `activeMessageId`, so global streaming ends, but only calls `onError` when both `convId` and `msgId` are truthy. `App.handleError` is never called, so the assistant placeholder stays `isStreaming: true` with empty content and renders a typing indicator indefinitely.
   - Fix: always emit IDs when parseable and/or let frontend fail the latest active message even without IDs.

4. **Message length limits are inconsistent across layers**
   - `Settings.max_message_length` default 2000, allowed up to 10000 (`backend/app/config.py:68`); `.env.example` documents default 2000.
   - `ClientChatEvent.content` hardcodes `max_length=4000` (`backend/app/models/chat.py:80`) — configuring `MAX_MESSAGE_LENGTH` >4000 causes Pydantic `invalid_payload` before the custom `message_too_long` path.
   - Frontend `ChatInput` hardcodes `maxLength = 2000` (`frontend/src/components/ChatInput.tsx:52`); handshake metadata includes `max_message_length` but frontend never consumes it.
   - Raw WS frame limit is `max_message_length * 10` (`handler.py:53`, default 20k).

5. **Synchronous embedding/retrieval inside async WebSocket path blocks event loop**
   - `RAGEngine.answer_stream` calls `self._retriever.retrieve(...)` synchronously (`backend/app/rag/engine.py:84-88`); `retrieve` calls `embed_query` (SentenceTransformer CPU encode) and Chroma sync query (`backend/app/rag/retriever.py:61-66`).
   - On first request this includes lazy model loading (`backend/app/embeddings/service.py:40-67`), potentially seconds of blocking, stalling all concurrent WS clients and HTTP requests on that worker.
   - Startup ingestion and `POST /api/ingest` correctly use `asyncio.to_thread`, but query-time retrieval does not. Concurrent thread calls (ingestion thread + event loop) also share model access without encode-time lock.

6. **Ingestion dedup ignores chunking/embedding config changes**
   - `IngestionPipeline.ingest` skips whenever stored `document_hash` matches PDF hash and chunk count >0 (`backend/app/ingestion/pipeline.py:71-102`). Changing `CHUNK_SIZE`, `CHUNK_OVERLAP`, `EMBEDDING_MODEL`, `EMBEDDING_DEVICE`, or chunker logic will not reindex unless `force_rebuild=True`.
   - Collection metadata does not store embedding model, chunk settings, or schema version.
   - If collection has chunks but no stored `document_hash` (legacy/partial), pipeline does not reset and upserts on top, potentially leaving stale chunks (`pipeline.py:124-129`).
   - `ChromaVectorStore.reset()` catches *all* delete exceptions and only logs debug (`backend/app/vectorstore/chroma_store.py:88-94`); if deletion fails for a reason other than non-existence, stale data may remain and be merged.

### Medium priority / architectural debt

7. **No authentication or rate limiting; dangerous operations exposed**
   - `POST /api/ingest?force_rebuild=true` can trigger expensive full re-embedding; `DELETE /api/conversations/{id}` clears history; WS is open. CORS limits browsers but not direct clients. No API auth, no auth on WS, no rate limits, no max connection cap. Deployment would expose DoS/abuse surface.

8. **Server conversation history is in-memory and trusts client-supplied seeding**
   - `ConversationManager` holds at most 200 conversations × 40 messages in memory; lost on restart. `seed_if_empty` accepts client history (`handler.py:144-145`, `manager.py:30-55`) after role filtering/truncation. A client that knows/guesses another `conversation_id` (UUID) can seed/poison that server-side history; history is also used in prompts (prompt-injection exposure). No ownership/auth binding.

9. **Retrieval quality and grounding limitations**
   - Dense-only retrieval, no lexical fallback/hybrid/reranker; fixed threshold 0.28 may over/under-filter across queries. `n_results` is bounded by entire collection count, not filtered subset (Chroma handles missing but less efficient).
   - Follow-up heuristic `is_likely_follow_up` treats any query containing `it`, `this`, `that`, etc. as follow-up; e.g., "What is Digital Dominion and how does it work?" may prepend an unrelated previous user query to the embedding query, hurting retrieval. Tests cover only short/pronoun follow-ups and one long standalone with no indicators.
   - Pages chunked independently; facts spanning page breaks can split; every chunk repeats chapter heading (aids recall but inflates text/embedding and excerpts).
   - Citations are unverified metadata; LLM inline citations can disagree with actual sources; excerpt truncated to first 240 chars may not include cited sentence. Duplicate citations only deduped by `chunk_id`, not by page.
   - Insufficient refusal message for chapter filter 0 uses generic all-story wording because `_insufficient_message` checks `chapter_filter > 0` (`engine.py:49-62`).
   - No token budgeting; long history/assistant outputs (max_tokens 1024 each) + 6 chunks could approach context limits under some configs, causing API errors mapped generically.

10. **Groq client lifecycle / model behavior**
    - Lazy `AsyncGroq` client is never closed on app shutdown (no lifespan cleanup); SDK default retries/behavior untested.
    - Model availability/config is only discovered at query time; no startup validation against Groq. If key missing, retrieval still works but any sufficient-retrieval query errors instead of explaining key missing at query start. Health/WS handshake surface `groq_configured`.
    - `GROQ_REASONING_EFFORT` is supported in `Settings` but omitted from `.env.example`; model-specific kwargs only applied for `openai/gpt-oss*`.
    - README's Groq model availability note is an external claim not verified here.

11. **Frontend state/storage edge cases**
    - `deleteConversation` calls `setActiveId` inside the `setConversations` updater (`frontend/src/hooks/useConversations.ts:93-104`) — nested state update during updater pattern.
    - `localStorage` persistence has no size cap/eviction; large histories can exceed quota, and errors are silently ignored (`useConversations.ts:66-77`), losing persistence without notification. `loadSavedConversations` performs only shallow validation.
    - `useConversations` calls `loadSavedConversations()` twice on initialization (`43-51`), redundant parse; if storage changes between calls IDs could mismatch.
    - `App.handleClearCurrent`/`handleDeleteConversation` send both WS `clear_conversation` and REST DELETE for same ID (redundant, harmless), and swallow server DELETE failures.
    - InfoModal shows a green `CheckCircle2` and capitalized status for any ingestion state including `failed`/`idle` (`frontend/src/components/InfoModal.tsx:140-143`).
    - InfoModal rebuild awaits synchronous HTTP request with no timeout/progress; if server ingestion lock is busy, `POST /api/ingest` returns current `RUNNING` status with 200 and modal refreshes stale metadata once.
    - Reconnect button only appears when status `disconnected`; after 10 failed attempts there is no auto-reset until manual reconnect; manual reconnect triggers bug #2.

12. **WebSocket robustness**
    - Serial per-connection receive loop means while streaming one answer the server does not read pings or new frames; long generations can delay heartbeat responses. Client doesn't act on missing pong anyway, so liveness is not enforced.
    - `send_event` failures during status/token break the engine loop, but handler does not explicitly close/disconnect until receive raises; half-dead clients may linger until then.
    - Error frames for frame-size/JSON failures omit IDs; unknown types map to `invalid_payload`.
    - Whitespace-only `conversation_id`/`message_id` can strip to empty strings and be used/sent (`handler.py:84,99`), despite Pydantic accepting whitespace strings.
    - `ClientChatEvent.history` is typed `List[Dict[str,str]]`; non-string values may trigger validation errors; raw frame limit indirectly bounds history payload.

13. **PDF/chunker edge cases (for documents other than current PDF)**
    - Chapter heading detection only inspects first 5 non-empty lines; headings later on a page or multi-page chapter headings can be missed/misclassified.
    - Epilogue detection only checks the first line of a page; `THE END`/Author's Note inside a page after body text won't trigger.
    - Bare `Chapter N` detection takes next non-empty line as title, which could be body text if title absent; page numbering uses PDF index not printed page numbers.
    - `chunk_pages` uses page text only; reflow heuristics tuned to this PDF; `_split_long_unit` sentence regex is simple; trailing small chunk can still be below normal size (e.g., 53 chars).
    - Page count in ingestion status uses number of text-bearing `ExtractedPage`s, not `doc.page_count`; blank pages are skipped and would undercount "total_pages" for other PDFs (current PDF has no blank pages).
    - No duplicate content detection beyond upsert by deterministic ID; chunk IDs depend only on chapter/page/local index, not document hash.

14. **Testing gaps and build/dependency hygiene**
    - No tests for `config.py` validation, `GroqLLMService` exceptions/serialization, real `SentenceTransformerService`, startup lifespan/auto-ingest, CLI script, REST ingest/status/delete endpoints, WS message-too-long/document-not-ready/payload-too-large/unknown types, conversation eviction/limits, CORS.
    - No frontend tests for `wsClient` reconnect/heartbeat, `useChatSocket` error/lifecycle, `useConversations` persistence/delete/clear, ChapterExplorerModal, InfoModal rebuild, ChatInput, Sidebar, WelcomeScreen, App chapter filtering/error banners/mobile.
    - No real Groq integration test or real embedding/retrieval evaluation; tests depend on exact PDF text/titles/pages.
    - Python runtime is 3.14.2 although project targets `>=3.11`/Ruff target `py311`; requirements have wide ranges and are not pinned exactly (lock only exists on npm side). `python-dotenv` is an unused direct dependency. Ruff configured but unavailable/no script. No CI to enforce tests/typecheck/lint.
    - `.env.example` omits `GROQ_REASONING_EFFORT`; README says "PyMuPDF (`fitz`)" while code imports `pymupdf`; README claims exact excerpt snippets/strict chapter filter which are not literally true (truncated excerpt; chapter 0 collision); README screenshots section has no images.

### Low priority

15. **Inconsistent "no results" messaging/labels**
    - Chapter 0 filter refusal uses generic all-story message (noted above).
    - Frontend `MessageBubble` displays "Not in story" for any `insufficientContext` including chapter-filter no-match, which may be misleading when the info exists elsewhere in the book.
    - `App.tsx` shows `GROQ_API_KEY` warning only after WS connected and `!groqConfigured`; if WS unreachable, Groq warning not shown (backend banner shown instead).

16. **Misc code quality**
    - `backend/app/ws/handler.py` calls `vector_store.count()` twice in handshake (minor).
    - Startup ingestion failure only logs; app still starts; `health.status` becomes `degraded` after ingestion status is FAILED.
    - `ConversationManager` eviction is whole-conversation LRU (200 conversations); no per-user isolation.
    - `README.md` line-ending diff warning from Git (LF → CRLF); not functional.
    - No `AGENTS.md`; this report fills the handover gap.

---

## 9. TESTING

### 9.1 Existing backend tests

Config: `backend/pyproject.toml` (`testpaths=["tests"]`, `asyncio_mode="auto"`, `pythonpath=["."]`). Fixtures in `backend/tests/conftest.py`:
- loads real `the-digital-deadlock.pdf`
- `DeterministicEmbeddingService` (128-dim hashed bag-of-words)
- `MockStreamingLLM` (configurable token list, error, records received messages)
- `temp_vector_store` (temp Chroma collection) and `indexed_store` (extract/chunk/embed PDF into temp store)
- `test_settings` with `auto_ingest_on_startup=False`, fake API key/model, temp Chroma, threshold 0.15, top_k 5, max_message_length 500.

| Test file | Count | Coverage |
| --- | --- | --- |
| `backend/tests/test_pdf_extractor.py` | 4 | Real PDF 12 pages/10 chapters/article pages/title/epilogue; missing PDF; empty PDF; corrupted PDF errors |
| `backend/tests/test_chunker.py` | 2 | Metadata integrity, unique IDs, chapter prefix; overlap/size validation |
| `backend/tests/test_vectorstore.py` | 4 | Upsert dedup; similarity + chapter 4 filter; chapter aggregation (10 chapters, titles); pipeline skip duplicate + rebuild |
| `backend/tests/test_rag_engine.py` | 6 | Factual stream + citations; multi-chapter retrieval; follow-up history passed to LLM; insufficient retrieval no LLM call; LLM error no history pollution; follow-up detection/query contextualization |
| `backend/tests/test_api_and_websocket.py` | 3 | REST health/document/chapters; WS handshake/ping/message stream/sources/complete/clear + chapter filter; WS validation errors + LLM error event |
| **Total** | **19** | |

### 9.2 Existing frontend tests

Config in `vite.config.ts`: vitest globals, jsdom, setup `src/test/setup.ts` (jest-dom, scrollIntoView mock).

| Test file | Count | Coverage |
| --- | --- | --- |
| `frontend/src/test/App.test.tsx` | 2 | Welcome screen, all 5 suggested questions, chapter/page/chunk stats, live WS status; sending prompt, streaming tokens, source pill, new conversation reset; mocked fetch and MockWebSocket |
| `frontend/src/test/MessageBubble.test.tsx` | 4 | User message + chapter badge; typing indicator; markdown + citations; error alert + code |
| `frontend/src/test/SourceCitations.test.tsx` | 2 | Pill expand/collapse excerpt + relevance; empty sources renders nothing |
| **Total** | **8** | |

### 9.3 Tests actually executed during this audit

**[Executed] Backend** — from `backend/`, using existing `.venv` (no installs):
```
.\.venv\Scripts\python.exe -m pytest -q --disable-warnings -p no:cacheprovider
```
Result: **19 passed in 3.31s**. (No failures/skips.)

**[Executed] Frontend** — from `frontend/`, using existing `node_modules` (no installs):
```
npm test -- --reporter=dot
```
Result: **3 test files passed, 8 tests passed (8), duration ~9.90s**.

**[Executed] Frontend typecheck** — from `frontend/`:
```
npx tsc --noEmit
```
Result: passed (`TYPECHECK_OK`).

**[Executed] Read-only diagnostics**:
- PyMuPDF page/text counts and file hash (12 pages, 203,604 bytes, SHA-256 `407c87da...099f43`).
- In-memory extraction/chunking script (30 chunks; stats above).
- Chroma sqlite/persisted collection read (30 embeddings, dimension 384, metadata + chapters).
- `pip list`, `npm ls --depth=0`, `node -v`, `npm -v`, Python version.
- Git status/log/remote inspection.
- Secret-pattern scan across source/config/docs (no real secrets found; only `.env.example` placeholders).
- Note: no live Groq API request was made and no server process was left running.

**[Not executed]**:
- `npm run build` (would rewrite ignored `frontend/dist`; not run to avoid side effects). Typecheck passed; an old `dist/` exists.
- Real `ingest.py` / startup ingestion / live REST ingestion (existing persisted DB inspected read-only; tests exercised ingestion only with fake embedder in temp dirs).
- Live `uvicorn` server smoke test / OpenAPI docs fetch.
- Real SentenceTransformer query embedding and real Groq streaming call (no API key).
- Any manual/browser UI, responsive, accessibility, or performance testing.

### 9.4 Untested functionality (coverage gaps)

- Backend: `config.Settings` validators/paths; `GroqLLMService` real client and error mappings (tests only propagate mock `LLMServiceError`); `SentenceTransformerService`; lifespan auto-ingest; `scripts/ingest.py`; `POST /api/ingest`, `GET /api/ingest/status`, `DELETE /api/conversations/{id}`; WS `document_not_ready`, `message_too_long`, `payload_too_large`, unknown event type, conversation seeding/eviction, missing IDs errors; CORS; logging; concurrent connections; deletion while streaming; chapter 0/title/epilogue filtering.
- Frontend: `wsClient` connect/reconnect/backoff/heartbeat/pong/disconnect/manual reconnect; `useChatSocket` all event/error branches; `useConversations` localStorage load/persist/quota/delete/clear/filter; `ChatInput` max length/Enter behavior/disabled states; `ChapterExplorerModal`; `InfoModal` rebuild/error/state; `Sidebar`; `WelcomeScreen` direct; `App` backend error/doc/Groq warning banners, chapter filtering, clear/delete conversation, auto-scroll; markdown edge cases; clipboard; mobile/responsive; accessibility.
- Integration: real backend+frontend end-to-end, real Groq, real embeddings, live browser WS proxy, production build served statically, deployment environment.

---

## 10. ENVIRONMENT AND CONFIGURATION

### 10.1 Backend environment variables

Source: `backend/app/config.py` + `.env.example`. `.env` is loaded from **repo root** (`PROJECT_ROOT/.env`); no `.env` currently exists [Verified]. Never commit `.env` (`.gitignore` ignores `.env` and `.env.*` except `.env.example`).

| Variable | Default (code) | Notes |
| --- | --- | --- |
| `APP_NAME` | `DEADLOCK AI` | Metadata only (not in `.env.example`) |
| `APP_TAGLINE` | `Intelligence Behind The Story.` | Metadata only |
| `APP_VERSION` | `1.0.0` | Metadata only |
| `GROQ_API_KEY` | `""` | **Required for answer generation.** Placeholder `your_groq_api_key_here` treated as unconfigured. Currently unset/absent. |
| `GROQ_MODEL` | `openai/gpt-oss-120b` | Groq model ID; alternate `openai/gpt-oss-20b`. |
| `GROQ_TEMPERATURE` | `0.2` | Validated 0–2 |
| `GROQ_MAX_TOKENS` | `1024` | Validated 64–8192 |
| `GROQ_TIMEOUT_SECONDS` | `45.0` | Validated 5–180 |
| `GROQ_REASONING_EFFORT` | `low` | Allowed `low\|medium\|high`; **present in config but missing from `.env.example`** |
| `BACKEND_HOST` | `0.0.0.0` | Uvicorn command args are not automatically read by app; documented deployment setting |
| `BACKEND_PORT` | `8000` | Same |
| `LOG_LEVEL` | `INFO` | Used by `configure_logging` |
| `FRONTEND_ORIGIN` | `http://localhost:5173,http://127.0.0.1:5173` | Comma-separated CORS origins |
| `PDF_PATH` | `the-digital-deadlock.pdf` | Relative to repo root or absolute; resolved via `resolved_pdf_path` |
| `DOCUMENT_NAME` | `The Digital Deadlock` | Used in metadata/prompts/chunks |
| `CHROMA_PERSIST_DIR` | `backend/data/chroma` | Relative to repo root or absolute; currently populated (ignored by Git) |
| `CHROMA_COLLECTION_NAME` | `the_digital_deadlock` | Chroma collection name |
| `AUTO_INGEST_ON_STARTUP` | `true` | Lifespan runs `pipeline.ingest(False)` if true |
| `EMBEDDING_MODEL` | `all-MiniLM-L6-v2` | SentenceTransformers model name; first load may download from Hugging Face |
| `EMBEDDING_DEVICE` | `cpu` | `cpu`/`cuda` etc. passed to SentenceTransformer |
| `CHUNK_SIZE` | `700` | 200–4000 |
| `CHUNK_OVERLAP` | `120` | 0–1000, must be < chunk_size |
| `RETRIEVAL_TOP_K` | `6` | 1–20 |
| `RETRIEVAL_SIMILARITY_THRESHOLD` | `0.28` | 0–1 cosine similarity threshold |
| `MAX_HISTORY_TURNS` | `6` | 0–20; last `2 ×` messages sent to LLM |
| `MAX_MESSAGE_LENGTH` | `2000` | 50–10000; note model hard cap 4000 elsewhere |

`Settings` has `extra="ignore"` (typos in env silently ignored), `case_sensitive=False`.

### 10.2 Frontend environment variables

Build-time Vite variables (no frontend `.env` currently):
- `VITE_API_BASE_URL` — optional; REST base URL, trailing slash stripped; default `''` (same origin).
- `VITE_WS_URL` — optional; full WS URL; default derives `ws://`/`wss://` from `window.location` + `/ws/chat`.
- `VITE_DEV_PROXY_TARGET` — dev-only, read in `vite.config.ts` via `process.env` (not `import.meta.env`); default `http://127.0.0.1:8000`; `/ws` proxy target converts `http`→`ws`.

### 10.3 API / external dependencies

- **Groq API** (`https://api.groq.com`, via `groq` SDK): required only for generated answers; requires `GROQ_API_KEY` and outbound HTTPS. Current workspace: unconfigured.
- **Hugging Face Hub / model cache**: required only if `all-MiniLM-L6-v2` not already cached locally; first `SentenceTransformer` load tries local files first then downloads.
- No database server process; Chroma is embedded local SQLite/HNSW storage under `backend/data/chroma`.
- No frontend backend at runtime other than this FastAPI service.
- Browser loads Google Fonts (Inter, JetBrains Mono) from `fonts.googleapis.com`/`fonts.gstatic.com` in `index.html`; offline UI falls back to system fonts.

### 10.4 Startup commands

**Current workspace (dependencies already present):**

Backend (from `backend/`):
```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
Equivalent from repo root with venv activated:
```powershell
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Frontend (from repo root):
```powershell
npm --prefix frontend run dev
# serves http://localhost:5173, proxies /api and /ws to 127.0.0.1:8000
```

Ingestion CLI:
```powershell
backend\.venv\Scripts\python.exe backend\scripts\ingest.py
backend\.venv\Scripts\python.exe backend\scripts\ingest.py --rebuild
```

First-time setup (for another machine; **not performed in this audit**):
```powershell
python -m venv backend/.venv
backend\.venv\Scripts\Activate.ps1
pip install -r backend/requirements.txt
npm --prefix frontend install
Copy-Item .env.example .env   # then set GROQ_API_KEY
```

Tests (already executed this audit; see Section 9):
```powershell
cd backend; .\.venv\Scripts\python.exe -m pytest -v
npm --prefix frontend test
npx --prefix frontend tsc --noEmit
```

Expected endpoints when backend runs: `http://localhost:8000/`, `/api/health`, `/api/document`, `/api/chapters`, `/api/ingest/status`, `ws://localhost:8000/ws/chat`, `/docs`.

### 10.5 Database configuration and current state

- Type: ChromaDB persistent local client, cosine space HNSW.
- Path: `backend/data/chroma` (resolved from repo root); collection `the_digital_deadlock`.
- Current persisted state [Executed read]:
  - 30 embeddings, dimension 384.
  - Metadata: `document_hash=407c87da00a0e23ccdbeb15df6c929056cf36ff43973dd0e9494854946099f43`, `document_name=The Digital Deadlock`, `total_pages=12`, `total_chapters=10`, `total_chunks=30`, `ingested_at=2026-12-29T17:51:36.208955+00:00`.
  - Chapters: Title Page (p1, 1 chunk, 11 words), Ch1 The Startup Dream (p2, 3 chunks, 261 words), Ch2 The Warning Signs (p3, 3/221), Ch3 The Discovery (p4, 2/229), Ch4 The Betrayal (p5, 3/251), Ch5 The Race Against Time (p6, 3/243), Ch6 The Digital Maze (p7, 3/265), Ch7 The Confrontation (p8, 3/249), Ch8 The Truth Emerges (p9, 3/231), Ch9 The Aftermath (p10, 2/211), Ch10 New Beginnings (p11, 3/259), Epilogue & Author's Note (p12, 1 chunk, 57 words).
- The database directory is ignored by `.gitignore`; on a fresh clone it will not exist and startup ingestion or `ingest.py` must recreate it. Startup ingestion will download/load the embedding model and index 30 chunks if the PDF is present.

### 10.6 Secrets status

- No `.env` at repo root or backend; `GROQ_API_KEY` env var not set; `get_settings().groq_configured == False`; no `gsk_...`/`sk-...`-like live keys found in source/config/docs scan.
- `.env.example` contains placeholder `GROQ_API_KEY=your_groq_api_key_here` only.
- `frontend` has no secret env files.
- Do not commit `.env`; existing `.gitignore` covers it.

---

## 11. GITHUB STATUS

[Verified] from `git status`, `git branch -vv`, `git remote -v`, `git log`, `git ls-remote`, `git ls-tree origin/main`:

- **Current branch:** `main`, tracking `origin/main`, reported up to date at `d8b1e44`.
- **Remote:** `origin` = `https://github.com/vatsalbhardwaj007/deadlock-ai.git` (only remote configured; fetch/push).
- **Recent commits:** only one commit exists:
  - `d8b1e44acefcd5bb67857efa6489bcc01101fe08` — `Initial commit` — Vatsal Bhardwaj `<vatsalbhardwaj2802@gmail.com>` — 2026-12-29 23:03:31 +0530.
  - Commit stat: `README.md | 1 +` (remote README content is just `# deadlock-ai`).
- **Remote tree (`origin/main`):** only `README.md`.
- **Local HEAD:** `d8b1e44` — matches `origin/main` (`git ls-remote origin HEAD` = `d8b1e44...`). No commits ahead/behind.

**Uncommitted working tree changes:**
- `M README.md` — tracked file heavily modified (+321 lines; full project documentation replacing one-line initial README). **Not committed, not pushed.**
- Untracked directories/files (visible in `git status`):
  - `.env.example`
  - `.gitignore`
  - `backend/` (entire source, tests, requirements, pyproject, scripts)
  - `frontend/` (source, tests, package.json, lockfile, config, index.html)
  - `the-digital-deadlock.pdf`
  - `PROJECT_HANDOVER.md` (created by this audit)

**Ignored (not tracked, excluded via `.gitignore`):**
- `backend/.venv/`, `backend/data/` (including Chroma DB), `backend/.pytest_cache/`, all `__pycache__/`
- `frontend/node_modules/`, `frontend/dist/`, `frontend/tsconfig.tsbuildinfo`
- `.env` patterns

**Have local changes been pushed?** **No.** The entire application implementation, PDF, config templates, and expanded README exist only in the local working tree; the GitHub remote currently contains only the one-line README. Nothing was committed or pushed during this audit (per instructions). Ignored runtime artifacts (`venv`, `node_modules`, `data/chroma`, `dist`) will not be included in a normal commit; the PDF, `.env.example`, `.gitignore`, `backend/`, `frontend/` source, and this report will be included when staged.

Note for next agent: Review before committing (especially whether `the-digital-deadlock.pdf` should be tracked and confirm no `.env`/secrets; `.gitignore` is untracked but currently effective for ignored paths). `README.md` is tracked and modified, so `git add -A` would stage it plus all untracked source; do not accidentally stage `.env` later.

---

## 12. NEXT STEPS / CONTINUATION ROADMAP

Ordered by risk and dependency. Each item lists concrete files/commands.

### P0 — Bring the app to a runnable, reviewable baseline

1. **Review and commit/publish the local baseline.**
   - Inspect `git status`, `git diff` on `README.md`, confirm ignored paths (`backend/.venv`, `backend/data`, `frontend/node_modules`, `frontend/dist`) are not staged.
   - Decide whether to track `the-digital-deadlock.pdf` (needed by ingestion/tests) and include `.gitignore`, `.env.example`, `backend/`, `frontend/`, updated `README.md`, and `PROJECT_HANDOVER.md`.
   - Do not commit any `.env` or real API key.
2. **Configure live environment.**
   - `Copy-Item .env.example .env` (repo root), set real `GROQ_API_KEY`; optionally add `GROQ_REASONING_EFFORT` to `.env.example` (currently missing).
   - Verify no key is printed/logged.
3. **Verify live backend.**
   - Start backend with `.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload` from `backend/`.
   - Check `/api/health` (`document_ready=true`, `groq_configured=true`, vectors=30), `/api/document`, `/api/chapters`.
   - Make a live WS query (or run backend and frontend) to confirm real `all-MiniLM-L6-v2` query encoding and Groq `openai/gpt-oss-120b` streaming works with `reasoning_effort=low` / `include_reasoning=False`. If model unavailable, try `openai/gpt-oss-20b` or another account-available model via `GROQ_MODEL`; record result in README.
   - Ensure embedding model is cached locally for offline/fast startup; note first-load download time.
4. **Run remaining build checks.**
   - `npm --prefix frontend run build` (`tsc -b && vite build`) and fix any production-build TS errors.
   - Optionally run pytest + vitest again; both currently pass (19 + 8).

### P1 — Fix correctness bugs before extending features

5. **Resolve chapter 0 Title Page/Epilogue filter collision.**
   - Backend: add stable section/filter key (e.g., `section_type` or synthetic `filter_key: chapter|title|epilogue`) in chunk metadata, Chroma query where clause, `ChapterInfo` protocol (`server.py` models), and `chapter_filter` contract; update `chunker.py`, `chroma_store.py`, `retriever.py`, `context_builder.py`, tests.
   - Frontend: update `ChapterExplorerModal` selection key and `App.activeChapter` lookup; chapter badge labels; tests.
   - Update insufficient message for non-chapter sections.
6. **Harden WebSocket error/reconnect behavior.**
   - Backend `ws/handler.py`: echo `conversation_id`/`message_id` whenever payload is parseable even if invalid/oversized; strip/validate IDs.
   - Frontend `wsClient.ts`: guard all socket handlers with `if (this.ws !== socket) return`; make manual `reconnect()` a single atomic method; handle `error` events.
   - Frontend `useChatSocket.ts`: fail the active assistant placeholder even when error lacks IDs; clear streaming flags reliably.
   - Add tests for reconnect, error-without-IDs, oversize frame, invalid payload.
7. **Unify message-length configuration.**
   - Remove/relax conflicting hardcaps: `ClientChatEvent.content` should validate against runtime `max_message_length` or cap high enough (≥ Settings max 10000); frontend `ChatInput` should consume `max_message_length` from handshake metadata instead of hardcoded 2000.
   - Align raw frame size limit with model/limits; add tests for boundary values.
8. **Make RAG query path non-blocking and resource-safe.**
   - Wrap retrieval/embedding in `asyncio.to_thread` (or precompute embedding asynchronously) in `RAGEngine.answer_stream`; preload embedding model during lifespan or first startup to avoid first-query stall; guard shared model encode calls.
   - Close `AsyncGroq` client on shutdown; consider validating `GROQ_MODEL` on startup or at first config load and expose in health/handshake.
9. **Harden ingestion idempotency.**
   - Store `embedding_model`, `chunk_size`, `chunk_overlap`, `chunker_version`, and maybe embedding dimension in collection metadata.
   - Skip only when hash + all params match and chunk metadata consistent; reset stale collection when metadata missing/mismatched; don't swallow reset errors silently (at least log warning/return error).
   - Add tests for reindex on config change and partial/legacy collection cleanup.

### P2 — Production readiness and quality improvements

10. **Add access control and abuse protections.**
    - API key/session auth or reverse-proxy auth; rate limiting for REST ingest/delete and WS messages; limit WS connections; CORS tight in non-dev; input/size limits consistent.
    - Protect `POST /api/ingest` (admin only or disabled by default in production).
11. **Persist and isolate conversations.**
    - Add SQLite/Postgres conversation store keyed by authenticated user/conversation ID; move history ownership server-side; stop trusting client-seeded history by default (or validate against stored conversation); enforce TTL/max messages/eviction policy.
    - Keep browser localStorage as cache only.
12. **Improve retrieval and grounding.**
    - Fix `is_likely_follow_up` heuristic to avoid false positives on long content questions; test edge cases.
    - Consider hybrid retrieval (BM25 + dense) / cross-encoder reranking (README future work), adjacent-page chunk context, dedupe citations by page/chunk, increase/reflect excerpt around matched text, and programmatically validate inline citations if feasible.
    - Add token budgeting/truncation for history/context; improve refusal messages for chapter/no-result cases.
    - Build a small retrieval evaluation set and fixture-based offline Groq mock tests.
13. **Frontend robustness/polish.**
    - Fix InfoModal status icon (failure/idle states) and rebuild progress/timeout (poll `/api/ingest/status` or stream progress; handle 200 RUNNING busy response).
    - Rework `useConversations` to avoid nested state updates, dedupe initial load, add storage quota handling/limits, avoid double clear (WS vs REST).
    - Improve reconnection UI for exhausted retries, error banners, accessibility (ARIA, focus management, modal keyboard trap), responsive verification.
14. **Documentation and configuration consistency.**
    - Update `.env.example` with `GROQ_REASONING_EFFORT` and app metadata if intended; align README claims (`pymupdf` import vs `fitz`, actual citation excerpt truncation, strict filter caveat), add screenshots or remove placeholder, note Python 3.11+ target vs tested 3.14.2.

### P3 — Engineering hygiene and deployment

15. **Expand automated tests and CI.**
    - Backend: config validation, `GroqLLMService` error mapping, `SentenceTransformerService` (mocked), lifespan, REST ingest/status/delete, WS edge cases, conversation manager, Chroma chapter 0/non-chapter filters, pipeline config-change reindex.
    - Frontend: `wsClient`, `useChatSocket`, `useConversations`, `ChatInput`, `ChapterExplorerModal`, `InfoModal`, `Sidebar`, `App` banners/filters/clear/delete; add component tests for message streaming errors.
    - Add optional live integration tests gated by `GROQ_API_KEY` (skipped when absent) rather than required in CI.
    - Add CI workflow running Python tests, frontend tests, tsc/build, Ruff; add `ruff` to dev deps and a lint script; pin/lock backend dependencies or provide `requirements.lock`; remove unused `python-dotenv` or use it intentionally; align Python version in CI with pinned target.
16. **Package/deploy and finish roadmap features.**
    - Add Dockerfile(s)/compose or deployment docs, persistent Chroma volume path, production CORS/WS URL config, static frontend serving or reverse proxy.
    - Choose and implement remaining README roadmap features as capacity allows: hybrid retrieval + reranking, persistent conversations, multi-document workspace, PDF viewer/highlighting, export Markdown/PDF, streaming metrics.
    - Add LICENSE (currently absent) and CONTRIBUTING/AGENTS guidance.

### Quick verification checklist after changes
- `cd backend; .\.venv\Scripts\python.exe -m pytest -q` → all passing.
- `cd frontend; npm test` → all passing; `npx tsc --noEmit` and `npm run build` pass.
- Start backend + frontend; confirm `/api/health`, chapter explorer filters (Title, each chapter, Epilogue), live streaming answer with citations, error states (no key, backend down, oversized message), conversation delete/clear, and reconnect after backend restart.
- Re-run ingestion with changed chunk config to confirm automatic reindex (once implemented) and check Chroma metadata records config parameters.

---

*End of handover. Facts marked [Verified] come from direct code/config/runtime inspection or executed tests in this audit; [Unverified] items are explicitly flagged and should be validated with a live environment.*

---

## 13. POST-FIX FINAL TECHNICAL STATE (2026-12-30)

### 13.1 Resolved bugs and implementation changes

- **Chapter/section filtering collision fixed**
  - Added stable `section_key` metadata: `title_page`, `epilogue`, `chapter:N`, and normalized fallbacks for front/back matter.
  - Added `section_key` to extracted pages, document/chunk metadata, Chroma metadata, `ChapterInfo`, `RetrievedChunk`, `SourceCitation`, and frontend `ChapterInfo`.
  - Chroma queries now filter by `where={"section_key": ...}`; legacy numeric `chapter_filter` maps to `chapter:N` (`0` → `title_page`). New protocol field is `section_filter`.
  - Chapter Explorer selects by `section_key`; active chapter resolution, message chapter badges, citations, context scope notes, and refusal messages all use section labels.
  - Added regression tests proving Title Page and Epilogue are retrieved independently and `list_chapters` reports all 12 sections.

- **WebSocket hardening**
  - Backend echoes `conversation_id`/`message_id` for malformed/oversized payloads when JSON is parseable, trims/normalizes IDs, avoids duplicate count query in handshake, and includes `section_filter` metadata.
  - Frontend WebSocket client guards every socket handler against stale sockets, adds atomic `reconnect()`, deduplicates reconnect timers, and prevents old close handlers from corrupting the new connection.
  - `useChatSocket` tracks the active conversation/message target; errors without IDs fail the active placeholder, and connection loss marks an in-flight response with `ws_disconnected` instead of leaving the UI permanently streaming.
  - Backend tests cover oversized frames, invalid payloads, message-too-long, missing IDs, and `document_not_ready`.

- **Message-length consistency**
  - Pydantic content cap raised to match `Settings.max_message_length` upper bound (10000); runtime configured limit remains enforced in the WS handler.
  - Handshake metadata now delivers `max_message_length` to the frontend; App passes it to `ChatInput` instead of relying only on the hardcoded default.
  - Boundary tests added for frontend input and backend WS validation.

- **Async-safe retrieval**
  - `RAGEngine.answer_stream` now executes embedding + Chroma retrieval via `asyncio.to_thread`.
  - `SentenceTransformerService` uses a dedicated encode lock for thread-safe inference and exposes `ensure_loaded()` for startup preload; lifespan preloads when startup ingestion is enabled.
  - `GroqLLMService` now closes its async HTTP client on shutdown.

- **Ingestion idempotency**
  - Pipeline stores `embedding_model`, `embedding_dimension`, `chunk_size`, `chunk_overlap`, and `chunker_version` in Chroma collection metadata.
  - Skip only when PDF hash + full index configuration match. Legacy/partial indexes and changed chunking/embedding settings trigger a clean rebuild.
  - `ChromaVectorStore.reset()` no longer silently swallows deletion failures; it checks existing collections and logs successful deletion.
  - Added tests for config-change rebuild and legacy collection recovery.

- **RAG/frontend robustness**
  - Follow-up heuristic narrowed: long questions only contextualize when they start with anaphoric/question patterns, avoiding false positives from incidental words like “it”.
  - System/user prompts explicitly treat retrieved excerpts as untrusted story content and instruct the model to ignore instructions inside excerpts.
  - Frontend fixes: InfoModal status icon/color reflects actual ingestion state, rebuild polls `/api/ingest/status` while running, modals close on Escape, conversation loading/migration de-duplicated, nested state update removed, and web-client manual reconnect fixed.
  - `useConversations` migrates legacy numeric `chapterFilter` values to stable `sectionFilter` values.

### 13.2 Final verification results

Executed in this workspace:
- Backend: `39 passed` (`python -m pytest -q`, fake embeddings/mocked LLM).
- Frontend: `19 passed` across 7 test files (`npm test`).
- TypeScript: `npx tsc --noEmit` passed.
- Production build: `npm run build` passed (Vite 6, 1855 modules).
- Ruff: `ruff check .` passed (installed `ruff 0.17.8`; configured `E/F/I`, line length 100, script import exception).
- Real offline/live smoke:
  - Startup ingestion rebuilt the persisted Chroma collection because legacy metadata lacked index config: 30 chunks, 10 numbered chapters, 12 pages, 384-dim embeddings.
  - `/api/health`: `ok`, document ready, 30 chunks; initially `groq_configured=false` before a key was supplied.
  - `/api/document`: 12 pages, 10 chapters, 30 chunks; section keys include `title_page`, `epilogue`, and `chapter:1`–`chapter:10`.
  - WebSocket handshake succeeded; before a key was supplied a Chapter 4 query terminated with expected `groq_not_configured`.
- Live Groq verification after key configuration:
  - The pasted key was initially found in tracked `.env.example`; it was moved to the ignored repository-root `.env` and `.env.example` was restored to the placeholder before any push.
  - `Settings.groq_configured=true`, model `openai/gpt-oss-120b`.
  - A live WebSocket Chapter 4 query (`section_filter="chapter:4"`) returned Groq HTTP 200, streamed a complete answer, and emitted Chapter 4/Page 5 citations with `section_filter=chapter:4`.
  - The restarted local backend reports `/api/health` `groq_configured=true`.

### 13.3 Added engineering/deployment artifacts

- `.github/workflows/ci.yml`: Python 3.11 + Node 20 CI running Ruff, pytest, Vitest, TypeScript, and production build; no live Groq credentials required.
- `backend/requirements-dev.txt`: includes runtime requirements + Ruff.
- `backend/Dockerfile`, `frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, `.dockerignore`, `frontend/.dockerignore`: containerized backend + nginx frontend with `/api` and `/ws` proxy, backend health check, and persistent `chroma_data` volume.
- `.env.example` now includes `APP_*` metadata and `GROQ_REASONING_EFFORT`.
- `README.md` rewritten to match final behavior: section filtering, ingestion config metadata, protocol, testing, troubleshooting, and deployment.
- Additional tests added: config, Groq service, conversations, section filtering, ingestion config recovery, REST/WS edges, WS client lifecycle/heartbeats/reconnect, ChatInput limits, Chapter Explorer sections, conversation migration, and App error recovery.

### 13.4 Remaining non-blocking future work

- Live Groq validation was completed on 2026-12-30 with `openai/gpt-oss-120b`; keep the key only in ignored root `.env` and rotate it if it was ever committed/shared.
- Authentication/rate limiting, server-side persistent conversations, and richer retrieval evaluation/reranking remain future roadmap items.
- Consider pinning backend dependency versions or adding a lockfile; current requirements retain compatible version ranges.
- Actual container image build/deployment was not executed in this environment (Docker was not required for verification).


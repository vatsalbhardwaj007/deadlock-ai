"""FastAPI application entrypoint and dependency wiring for DEADLOCK AI."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.config import Settings, get_settings
from app.conversations.manager import ConversationManager
from app.embeddings.service import EmbeddingProvider, SentenceTransformerService
from app.ingestion.pipeline import IngestionPipeline
from app.llm.groq_service import GroqLLMService, StreamingLLMProvider
from app.rag.engine import RAGEngine
from app.rag.retriever import SemanticRetriever
from app.vectorstore.chroma_store import ChromaVectorStore
from app.ws.handler import router as ws_router
from app.ws.manager import WebSocketConnectionManager


def configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )


def create_app(
    settings: Optional[Settings] = None,
    embedding_service: Optional[EmbeddingProvider] = None,
    vector_store: Optional[ChromaVectorStore] = None,
    llm_service: Optional[StreamingLLMProvider] = None,
    skip_auto_ingest: bool = False,
) -> FastAPI:
    """Create and configure the DEADLOCK AI FastAPI application.

    Accepts optional dependency overrides for clean isolated automated testing.
    """
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)
    logger = logging.getLogger(__name__)

    emb = embedding_service or SentenceTransformerService(
        model_name=cfg.embedding_model,
        device=cfg.embedding_device,
    )
    store = vector_store or ChromaVectorStore(
        persist_dir=cfg.resolved_chroma_dir,
        collection_name=cfg.chroma_collection_name,
    )
    llm = llm_service or GroqLLMService(
        api_key=cfg.groq_api_key,
        model=cfg.groq_model,
        temperature=cfg.groq_temperature,
        max_tokens=cfg.groq_max_tokens,
        timeout_seconds=cfg.groq_timeout_seconds,
        reasoning_effort=cfg.groq_reasoning_effort,
    )
    pipeline = IngestionPipeline(
        pdf_path=cfg.resolved_pdf_path,
        document_name=cfg.document_name,
        embedding_service=emb,
        vector_store=store,
        chunk_size=cfg.chunk_size,
        chunk_overlap=cfg.chunk_overlap,
    )
    retriever = SemanticRetriever(
        embedding_service=emb,
        vector_store=store,
        top_k=cfg.retrieval_top_k,
        similarity_threshold=cfg.retrieval_similarity_threshold,
    )
    conversations = ConversationManager()
    rag_engine = RAGEngine(
        retriever=retriever,
        llm_service=llm,
        conversation_manager=conversations,
        max_history_turns=cfg.max_history_turns,
    )
    ws_manager = WebSocketConnectionManager()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info("Starting %s v%s — %s", cfg.app_name, cfg.app_version, cfg.app_tagline)
        if not cfg.groq_configured:
            logger.warning(
                "GROQ_API_KEY is not configured. Copy .env.example to .env and add your key."
            )
        if cfg.auto_ingest_on_startup and not skip_auto_ingest:
            status = await asyncio.to_thread(pipeline.ingest, False)
            if status.state.value == "failed":
                logger.error("Startup ingestion failed: %s", status.error)
            else:
                logger.info("Startup ingestion ready: %s", status.message)
        ensure_loaded = getattr(emb, "ensure_loaded", None)
        if (
            ensure_loaded
            and cfg.auto_ingest_on_startup
            and not skip_auto_ingest
        ):
            try:
                await asyncio.to_thread(ensure_loaded)
            except Exception as exc:
                logger.warning("Embedding preload failed: %s", exc)
        yield
        close_llm = getattr(llm, "aclose", None)
        if close_llm:
            try:
                await close_llm()
            except Exception as exc:
                logger.debug("Failed closing LLM client: %s", exc)
        logger.info("Shutting down %s.", cfg.app_name)

    app = FastAPI(
        title=cfg.app_name,
        description=f"{cfg.app_tagline} RAG-based AI chatbot for The Digital Deadlock.",
        version=cfg.app_version,
        lifespan=lifespan,
    )

    # Wire shared state
    app.state.settings = cfg
    app.state.embedding_service = emb
    app.state.vector_store = store
    app.state.llm_service = llm
    app.state.ingestion_pipeline = pipeline
    app.state.retriever = retriever
    app.state.conversation_manager = conversations
    app.state.rag_engine = rag_engine
    app.state.ws_manager = ws_manager

    # Configure CORS strictly to configured frontend origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "Authorization"],
    )

    app.include_router(api_router)
    app.include_router(ws_router)

    @app.get("/")
    async def root():
        return {
            "name": cfg.app_name,
            "tagline": cfg.app_tagline,
            "version": cfg.app_version,
            "health": "/api/health",
            "websocket": "/ws/chat",
        }

    return app


app = create_app()

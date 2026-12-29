"""REST API routes for health, document metadata, chapter exploration, and ingestion."""

from __future__ import annotations

import asyncio
from typing import Any, Dict, List

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.models.document import ChapterInfo, DocumentInfoResponse, IngestionState, IngestionStatus

router = APIRouter(prefix="/api", tags=["DEADLOCK AI"])


class IngestRequest(BaseModel):
    force_rebuild: bool = False


@router.get("/health")
async def health_check(request: Request) -> Dict[str, Any]:
    """Return service health, vector store readiness, and LLM configuration status."""
    state = request.app.state
    settings = state.settings
    ingestion_status: IngestionStatus = state.ingestion_pipeline.status
    chunk_count = state.vector_store.count()
    active_ws = state.ws_manager.active_count

    overall_status = "ok"
    if ingestion_status.state == IngestionState.FAILED:
        overall_status = "degraded"

    return {
        "status": overall_status,
        "app_name": settings.app_name,
        "tagline": settings.app_tagline,
        "version": settings.app_version,
        "document_name": settings.document_name,
        "document_ready": chunk_count > 0,
        "chunk_count": chunk_count,
        "ingestion_state": ingestion_status.state.value,
        "groq_configured": settings.groq_configured,
        "groq_model": settings.groq_model,
        "embedding_model": settings.embedding_model,
        "retrieval_threshold": settings.retrieval_similarity_threshold,
        "retrieval_top_k": settings.retrieval_top_k,
        "active_connections": active_ws,
    }


@router.get("/document", response_model=DocumentInfoResponse)
async def get_document_info(request: Request) -> DocumentInfoResponse:
    """Return document metadata, ingestion status, and indexed chapter list."""
    state = request.app.state
    settings = state.settings
    pdf_path = settings.resolved_pdf_path
    file_exists = pdf_path.exists() and pdf_path.is_file()
    file_size = pdf_path.stat().st_size if file_exists else 0

    chapters: List[ChapterInfo] = state.vector_store.list_chapters()
    numbered_chapters = [c for c in chapters if c.chapter_number > 0]
    ingestion_status: IngestionStatus = state.ingestion_pipeline.status
    total_pages = ingestion_status.total_pages or len(
        {p for ch in chapters for p in ch.page_numbers}
    )

    return DocumentInfoResponse(
        document_name=settings.document_name,
        file_name=pdf_path.name,
        file_exists=file_exists,
        file_size_bytes=file_size,
        total_pages=total_pages,
        total_chapters=len(numbered_chapters),
        total_chunks=state.vector_store.count(),
        embedding_model=settings.embedding_model,
        collection_name=state.vector_store.collection_name,
        ingestion_status=ingestion_status,
        chapters=chapters,
    )


@router.get("/chapters", response_model=List[ChapterInfo])
async def list_chapters(request: Request) -> List[ChapterInfo]:
    """Return indexed chapters available for exploration and metadata filtering."""
    return request.app.state.vector_store.list_chapters()


@router.get("/ingest/status", response_model=IngestionStatus)
async def get_ingestion_status(request: Request) -> IngestionStatus:
    """Return the observable state of the ingestion pipeline."""
    return request.app.state.ingestion_pipeline.status


@router.post("/ingest", response_model=IngestionStatus)
async def trigger_ingestion(
    request: Request,
    payload: IngestRequest | None = None,
    force_rebuild: bool = Query(default=False),
) -> IngestionStatus:
    """Run (or rebuild) document ingestion safely on a worker thread."""
    rebuild = force_rebuild or (payload.force_rebuild if payload else False)
    pipeline = request.app.state.ingestion_pipeline
    status = await asyncio.to_thread(pipeline.ingest, rebuild)
    if status.state == IngestionState.FAILED:
        raise HTTPException(
            status_code=500,
            detail=status.error or "Document ingestion failed.",
        )
    return status


@router.delete("/conversations/{conversation_id}")
async def clear_conversation(request: Request, conversation_id: str) -> Dict[str, str]:
    """Clear server-side context for a specific conversation ID."""
    cleaned = conversation_id.strip()
    if not cleaned or len(cleaned) > 128:
        raise HTTPException(status_code=400, detail="Invalid conversation ID.")
    request.app.state.conversation_manager.clear_conversation(cleaned)
    return {"status": "cleared", "conversation_id": cleaned}

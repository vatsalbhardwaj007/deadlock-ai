"""Idempotent, observable document ingestion pipeline."""

from __future__ import annotations

import logging
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import List

from app.embeddings.service import EmbeddingProvider
from app.ingestion.chunker import CHUNKER_VERSION, chunk_pages
from app.ingestion.pdf_extractor import PDFExtractionError, compute_file_sha256, extract_pdf_pages
from app.models.document import ChapterInfo, IngestionState, IngestionStatus
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)


class IngestionPipeline:
    """Orchestrates PDF extraction, chunking, embedding generation, and ChromaDB indexing."""

    def __init__(
        self,
        pdf_path: Path,
        document_name: str,
        embedding_service: EmbeddingProvider,
        vector_store: ChromaVectorStore,
        chunk_size: int = 700,
        chunk_overlap: int = 120,
    ) -> None:
        self._pdf_path = Path(pdf_path)
        self._document_name = document_name
        self._embedding_service = embedding_service
        self._vector_store = vector_store
        self._chunk_size = chunk_size
        self._chunk_overlap = chunk_overlap
        self._lock = threading.Lock()
        self._status = IngestionStatus(
            state=IngestionState.IDLE,
            document_name=self._document_name,
            pdf_path=str(self._pdf_path),
            message="Ingestion has not been run yet.",
        )

    @property
    def status(self) -> IngestionStatus:
        """Return a snapshot of the current ingestion status."""
        return self._status.model_copy(deep=True)

    def ingest(self, force_rebuild: bool = False) -> IngestionStatus:
        """Run the full ingestion pipeline safely and idempotently.

        If the PDF SHA-256 matches the collection's recorded hash and force_rebuild is False,
        ingestion is skipped to avoid duplicate work.
        """
        if not self._lock.acquire(blocking=False):
            return self.status

        try:
            self._status = IngestionStatus(
                state=IngestionState.RUNNING,
                document_name=self._document_name,
                pdf_path=str(self._pdf_path),
                message="Starting document ingestion…",
            )

            if not self._pdf_path.exists():
                raise PDFExtractionError(f"PDF file not found: {self._pdf_path}")

            file_hash = compute_file_sha256(self._pdf_path)
            meta = self._vector_store.get_collection_metadata()
            existing_hash = self._vector_store.get_stored_document_hash()
            existing_count = self._vector_store.count()
            expected_embedding_model = str(
                getattr(self._embedding_service, "model_name", "unknown")
            )
            config_matches = (
                meta.get("embedding_model") == expected_embedding_model
                and str(meta.get("chunk_size")) == str(self._chunk_size)
                and str(meta.get("chunk_overlap")) == str(self._chunk_overlap)
                and meta.get("chunker_version") == CHUNKER_VERSION
                and int(meta.get("embedding_dimension", 0) or 0) > 0
            )

            if (
                not force_rebuild
                and existing_hash == file_hash
                and existing_count > 0
                and config_matches
            ):
                ingested_at_raw = meta.get("ingested_at")
                parsed_time = None
                if isinstance(ingested_at_raw, str):
                    try:
                        parsed_time = datetime.fromisoformat(ingested_at_raw)
                    except ValueError:
                        parsed_time = None

                self._status = IngestionStatus(
                    state=IngestionState.READY,
                    document_name=self._document_name,
                    pdf_path=str(self._pdf_path),
                    document_hash=file_hash,
                    total_pages=int(meta.get("total_pages", 0)),
                    total_chapters=int(meta.get("total_chapters", 0)),
                    total_chunks=existing_count,
                    last_ingested_at=parsed_time,
                    skipped_duplicate=True,
                    message="Vector index is already up to date; skipped duplicate ingestion.",
                )
                logger.info(
                    "Skipped duplicate ingestion for '%s' (%d chunks already indexed).",
                    self._document_name,
                    existing_count,
                )
                return self.status

            # Extract text & structure
            self._status.message = "Extracting text and chapters from PDF…"
            pages, verified_hash = extract_pdf_pages(self._pdf_path)

            # Chunk pages
            self._status.message = "Splitting pages into overlapping semantic chunks…"
            chunks = chunk_pages(
                pages=pages,
                document_name=self._document_name,
                chunk_size=self._chunk_size,
                chunk_overlap=self._chunk_overlap,
            )
            if not chunks:
                raise PDFExtractionError("No chunks could be generated from the extracted PDF text.")

            # Generate embeddings
            self._status.message = f"Generating embeddings for {len(chunks)} chunks…"
            embeddings = self._embedding_service.embed_documents([c.text for c in chunks])

            # Rebuild or update collection cleanly whenever existing data is present
            # but not reusable (force rebuild, legacy data, hash/config mismatch).
            if force_rebuild or existing_count > 0:
                if force_rebuild or existing_hash != verified_hash or not config_matches:
                    self._status.message = "Rebuilding ChromaDB vector collection…"
                    self._vector_store.reset()

            self._status.message = "Persisting vectors and metadata in ChromaDB…"
            inserted = self._vector_store.upsert_chunks(chunks, embeddings)

            chapter_numbers = {c.chapter_number for c in chunks if c.chapter_number > 0}
            embedding_dimension = len(embeddings[0]) if embeddings else 0
            now = datetime.now(timezone.utc)
            self._vector_store.set_ingestion_metadata(
                document_name=self._document_name,
                document_hash=verified_hash,
                total_pages=len(pages),
                total_chapters=len(chapter_numbers),
                total_chunks=inserted,
                ingested_at=now.isoformat(),
                extra_metadata={
                    "embedding_model": expected_embedding_model,
                    "embedding_dimension": embedding_dimension,
                    "chunk_size": self._chunk_size,
                    "chunk_overlap": self._chunk_overlap,
                    "chunker_version": CHUNKER_VERSION,
                },
            )

            self._status = IngestionStatus(
                state=IngestionState.READY,
                document_name=self._document_name,
                pdf_path=str(self._pdf_path),
                document_hash=verified_hash,
                total_pages=len(pages),
                total_chapters=len(chapter_numbers),
                total_chunks=inserted,
                last_ingested_at=now,
                skipped_duplicate=False,
                message=f"Successfully indexed {inserted} chunks across {len(chapter_numbers)} chapters.",
            )
            logger.info(self._status.message)
            return self.status

        except Exception as exc:
            logger.exception("Ingestion failed for '%s'.", self._document_name)
            self._status = IngestionStatus(
                state=IngestionState.FAILED,
                document_name=self._document_name,
                pdf_path=str(self._pdf_path),
                error=str(exc),
                message=f"Ingestion failed: {exc}",
            )
            return self.status
        finally:
            self._lock.release()

    def get_chapters(self) -> List[ChapterInfo]:
        """Return chapter metadata aggregated from ChromaDB."""
        return self._vector_store.list_chapters()

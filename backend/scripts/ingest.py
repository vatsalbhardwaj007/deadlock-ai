"""CLI script to ingest or rebuild The Digital Deadlock vector database."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

# Allow running directly as `python backend/scripts/ingest.py`
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.embeddings.service import SentenceTransformerService
from app.ingestion.pipeline import IngestionPipeline
from app.models.document import IngestionState
from app.vectorstore.chroma_store import ChromaVectorStore


def main() -> int:
    parser = argparse.ArgumentParser(description="Ingest The Digital Deadlock PDF into ChromaDB.")
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="Force a complete rebuild of the ChromaDB vector collection.",
    )
    args = parser.parse_args()

    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )

    embedding_service = SentenceTransformerService(
        model_name=settings.embedding_model,
        device=settings.embedding_device,
    )
    vector_store = ChromaVectorStore(
        persist_dir=settings.resolved_chroma_dir,
        collection_name=settings.chroma_collection_name,
    )
    pipeline = IngestionPipeline(
        pdf_path=settings.resolved_pdf_path,
        document_name=settings.document_name,
        embedding_service=embedding_service,
        vector_store=vector_store,
        chunk_size=settings.chunk_size,
        chunk_overlap=settings.chunk_overlap,
    )

    status = pipeline.ingest(force_rebuild=args.rebuild)
    print(f"\nState:    {status.state.value}")
    print(f"Document: {status.document_name}")
    print(f"Pages:    {status.total_pages}")
    print(f"Chapters: {status.total_chapters}")
    print(f"Chunks:   {status.total_chunks}")
    print(f"Skipped:  {status.skipped_duplicate}")
    print(f"Message:  {status.message}")

    if status.state == IngestionState.FAILED:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

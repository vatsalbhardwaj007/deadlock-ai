"""Tests for ingestion rebuilds when index configuration changes."""

from __future__ import annotations

from pathlib import Path

from app.ingestion.chunker import CHUNKER_VERSION
from app.ingestion.pipeline import IngestionPipeline
from app.models.document import IngestionState
from app.vectorstore.chroma_store import ChromaVectorStore


def test_pipeline_rebuilds_when_chunk_config_changes(
    pdf_path: Path, embedder, temp_vector_store: ChromaVectorStore
) -> None:
    first = IngestionPipeline(
        pdf_path=pdf_path,
        document_name="The Digital Deadlock",
        embedding_service=embedder,
        vector_store=temp_vector_store,
        chunk_size=700,
        chunk_overlap=120,
    )
    result = first.ingest(force_rebuild=False)
    assert result.state == IngestionState.READY
    meta = temp_vector_store.get_collection_metadata()
    assert meta["embedding_model"] == "deterministic-test-embedder"
    assert meta["embedding_dimension"] == 128
    assert meta["chunk_size"] == 700
    assert meta["chunk_overlap"] == 120
    assert meta["chunker_version"] == CHUNKER_VERSION

    second = IngestionPipeline(
        pdf_path=pdf_path,
        document_name="The Digital Deadlock",
        embedding_service=embedder,
        vector_store=temp_vector_store,
        chunk_size=300,
        chunk_overlap=40,
    )
    rebuilt = second.ingest(force_rebuild=False)
    assert rebuilt.state == IngestionState.READY
    assert rebuilt.skipped_duplicate is False
    new_meta = temp_vector_store.get_collection_metadata()
    assert new_meta["chunk_size"] == 300
    assert new_meta["chunk_overlap"] == 40
    assert temp_vector_store.count() == rebuilt.total_chunks


def test_pipeline_recovers_legacy_collection_without_config_metadata(
    pdf_path: Path, embedder, indexed_store
) -> None:
    store, old_chunks = indexed_store
    # Legacy indexed store has chunks but no ingestion config metadata.
    assert "embedding_model" not in store.get_collection_metadata()
    assert "chunker_version" not in store.get_collection_metadata()
    pipeline = IngestionPipeline(
        pdf_path=pdf_path,
        document_name="The Digital Deadlock",
        embedding_service=embedder,
        vector_store=store,
        chunk_size=700,
        chunk_overlap=120,
    )
    result = pipeline.ingest(force_rebuild=False)
    assert result.state == IngestionState.READY
    assert result.skipped_duplicate is False
    assert store.count() == len(old_chunks)
    assert store.get_collection_metadata()["chunk_size"] == 700

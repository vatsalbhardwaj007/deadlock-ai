"""Tests for ChromaDB insertion, deduplication, filtering, and idempotent ingestion."""

from __future__ import annotations

from pathlib import Path

from app.ingestion.pipeline import IngestionPipeline
from app.models.document import IngestionState
from app.vectorstore.chroma_store import ChromaVectorStore


def test_upsert_prevents_duplicates(indexed_store, embedder) -> None:
    store, chunks = indexed_store
    initial_count = store.count()
    assert initial_count == len(chunks)

    # Re-upsert the exact same chunks
    embeddings = embedder.embed_documents([c.text for c in chunks])
    store.upsert_chunks(chunks, embeddings)
    assert store.count() == initial_count


def test_similarity_search_and_chapter_metadata_filter(indexed_store, embedder) -> None:
    store, _ = indexed_store

    query_vec = embedder.embed_query("Digital Dominion surveillance worldwide Detective Sharma")
    all_results = store.query(query_vec, top_k=5)
    assert len(all_results) == 5
    assert all(0.0 <= r.similarity_score <= 1.0 for r in all_results)

    # Restrict strictly to Chapter 4
    ch4_results = store.query(query_vec, top_k=5, chapter_number=4)
    assert len(ch4_results) > 0
    assert all(r.chapter_number == 4 for r in ch4_results)
    assert all(r.chapter_name == "The Betrayal" for r in ch4_results)


def test_list_chapters_aggregates_all_story_chapters(indexed_store) -> None:
    store, _ = indexed_store
    chapters = store.list_chapters()
    numbered = [c for c in chapters if c.chapter_number > 0]
    assert len(numbered) == 10
    assert numbered[0].display_title == "Chapter 1: The Startup Dream"
    assert numbered[-1].display_title == "Chapter 10: New Beginnings"


def test_pipeline_skips_duplicate_and_supports_rebuild(
    pdf_path: Path, embedder, temp_vector_store: ChromaVectorStore
) -> None:
    pipeline = IngestionPipeline(
        pdf_path=pdf_path,
        document_name="The Digital Deadlock",
        embedding_service=embedder,
        vector_store=temp_vector_store,
        chunk_size=700,
        chunk_overlap=120,
    )

    first = pipeline.ingest(force_rebuild=False)
    assert first.state == IngestionState.READY
    assert first.skipped_duplicate is False
    assert first.total_chapters == 10
    assert first.total_chunks > 10

    # Second run skips duplicate
    second = pipeline.ingest(force_rebuild=False)
    assert second.state == IngestionState.READY
    assert second.skipped_duplicate is True
    assert second.total_chunks == first.total_chunks

    # Force rebuild re-indexes cleanly without doubling count
    rebuilt = pipeline.ingest(force_rebuild=True)
    assert rebuilt.state == IngestionState.READY
    assert rebuilt.skipped_duplicate is False
    assert rebuilt.total_chunks == first.total_chunks
    assert temp_vector_store.count() == first.total_chunks

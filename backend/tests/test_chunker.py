"""Tests for overlapping structure-aware text chunking."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.ingestion.chunker import chunk_pages
from app.ingestion.pdf_extractor import extract_pdf_pages


def test_chunk_generation_preserves_metadata_and_uniqueness(pdf_path: Path) -> None:
    pages, _ = extract_pdf_pages(pdf_path)
    chunks = chunk_pages(pages, document_name="The Digital Deadlock", chunk_size=700, chunk_overlap=120)

    assert len(chunks) > len(pages)

    chunk_ids = [c.chunk_id for c in chunks]
    assert len(chunk_ids) == len(set(chunk_ids)), "Chunk IDs must be unique"

    for chunk in chunks:
        assert chunk.document_name == "The Digital Deadlock"
        assert chunk.page_number >= 1
        assert chunk.char_count == len(chunk.text)
        assert chunk.word_count > 0
        meta = chunk.to_chroma_metadata()
        assert meta["document_name"] == "The Digital Deadlock"
        assert meta["chapter_name"] == chunk.chapter_name
        assert meta["chapter_number"] == chunk.chapter_number
        assert meta["page_number"] == chunk.page_number
        assert meta["chunk_id"] == chunk.chunk_id

    # Chapter chunks carry their chapter heading context
    ch4_chunks = [c for c in chunks if c.chapter_number == 4]
    assert len(ch4_chunks) >= 1
    assert all("Chapter 4" in c.text for c in ch4_chunks)


def test_chunk_overlap_and_size_validation(pdf_path: Path) -> None:
    pages, _ = extract_pdf_pages(pdf_path)
    with pytest.raises(ValueError, match="chunk_overlap"):
        chunk_pages(pages, "The Digital Deadlock", chunk_size=300, chunk_overlap=300)
    with pytest.raises(ValueError, match="chunk_size"):
        chunk_pages(pages, "The Digital Deadlock", chunk_size=50, chunk_overlap=10)

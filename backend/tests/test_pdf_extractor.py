"""Tests for PyMuPDF PDF extraction and chapter/page preservation."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.ingestion.pdf_extractor import PDFExtractionError, extract_pdf_pages


def test_extracts_all_chapters_from_real_pdf(pdf_path: Path) -> None:
    pages, file_hash = extract_pdf_pages(pdf_path)

    assert len(pages) == 12
    assert len(file_hash) == 64

    chapter_numbers = sorted({p.chapter_number for p in pages if p.chapter_number > 0})
    assert chapter_numbers == list(range(1, 11))

    # Verify key chapters match exact titles and pages
    by_page = {p.page_number: p for p in pages}
    assert by_page[1].section_type == "title"
    assert "The Digital Deadlock" in by_page[1].cleaned_text

    assert by_page[2].chapter_number == 1
    assert by_page[2].chapter_name == "The Startup Dream"

    assert by_page[5].chapter_number == 4
    assert by_page[5].chapter_name == "The Betrayal"

    assert by_page[9].chapter_number == 8
    assert by_page[9].chapter_name == "The Truth Emerges"

    assert by_page[11].chapter_number == 10
    assert by_page[11].chapter_name == "New Beginnings"

    assert by_page[12].section_type == "epilogue"


def test_raises_for_missing_pdf(tmp_path: Path) -> None:
    with pytest.raises(PDFExtractionError, match="not found"):
        extract_pdf_pages(tmp_path / "does-not-exist.pdf")


def test_raises_for_empty_pdf(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.pdf"
    empty_file.write_bytes(b"")
    with pytest.raises(PDFExtractionError, match="empty"):
        extract_pdf_pages(empty_file)


def test_raises_for_corrupted_pdf(tmp_path: Path) -> None:
    bad_file = tmp_path / "corrupt.pdf"
    bad_file.write_bytes(b"definitely not a valid pdf binary header")
    with pytest.raises(PDFExtractionError, match="Failed to open PDF"):
        extract_pdf_pages(bad_file)

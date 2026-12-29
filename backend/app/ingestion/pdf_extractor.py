"""PDF text extraction using PyMuPDF with chapter heading and page preservation."""

from __future__ import annotations

import hashlib
import logging
import re
from pathlib import Path
from typing import List, Tuple

import pymupdf  # PyMuPDF

from app.models.document import ExtractedPage, build_section_key

logger = logging.getLogger(__name__)

# Matches headings like "Chapter 1: The Startup Dream", "Chapter 4 - The Betrayal",
# or "Chapter 10 — New Beginnings".
CHAPTER_HEADING_RE = re.compile(
    r"^\s*Chapter\s+(\d{1,3})\s*[:\-–—]\s*(.+?)\s*$",
    re.IGNORECASE,
)

# Matches bare headings like "Chapter 1" on its own line.
BARE_CHAPTER_RE = re.compile(
    r"^\s*Chapter\s+(\d{1,3})\s*$",
    re.IGNORECASE,
)

EPILOGUE_HEADING_RE = re.compile(
    r"^\s*(?:THE\s+END|Author['’]?s\s+Note\s*:?|Epilogue\s*:?)\b",
    re.IGNORECASE,
)


class PDFExtractionError(Exception):
    """Raised when the source PDF is missing, corrupted, encrypted, or empty."""


def compute_file_sha256(file_path: Path) -> str:
    """Compute SHA-256 hex digest of a file for deduplication and change detection."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as fh:
        for block in iter(lambda: fh.read(65536), b""):
            hasher.update(block)
    return hasher.hexdigest()


def normalize_text(raw: str) -> str:
    """Normalize line breaks, soft hyphens, and excessive whitespace while preserving paragraphs."""
    text = raw.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\u00ad", "")  # soft hyphen
    text = text.replace("\u00a0", " ")  # non-breaking space
    # Collapse trailing spaces per line
    lines = [line.rstrip() for line in text.split("\n")]
    # Collapse 3+ blank lines to 2
    cleaned_lines: List[str] = []
    blank_run = 0
    for line in lines:
        if not line.strip():
            blank_run += 1
            if blank_run <= 1:
                cleaned_lines.append("")
        else:
            blank_run = 0
            cleaned_lines.append(line.strip())
    return "\n".join(cleaned_lines).strip()


def _detect_chapter_heading(text: str) -> Tuple[int, str, bool] | None:
    """Inspect the opening lines of a page for a chapter heading."""
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    for idx, line in enumerate(lines[:5]):
        match = CHAPTER_HEADING_RE.match(line)
        if match:
            num = int(match.group(1))
            title = match.group(2).strip()
            return num, title, True
        bare = BARE_CHAPTER_RE.match(line)
        if bare:
            num = int(bare.group(1))
            title = lines[idx + 1] if idx + 1 < len(lines) else f"Chapter {num}"
            return num, title.strip(), True
    return None


def extract_pdf_pages(pdf_path: Path) -> Tuple[List[ExtractedPage], str]:
    """Extract text page by page from a PDF while preserving chapter & page metadata.

    Returns:
        Tuple of (list of ExtractedPage, sha256 file hash).

    Raises:
        PDFExtractionError: If the file cannot be read, is invalid, or contains no text.
    """
    path = Path(pdf_path)
    if not path.exists():
        raise PDFExtractionError(f"PDF file not found: {path}")
    if not path.is_file():
        raise PDFExtractionError(f"PDF path is not a file: {path}")
    if path.stat().st_size == 0:
        raise PDFExtractionError(f"PDF file is empty (0 bytes): {path}")

    file_hash = compute_file_sha256(path)

    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:
        raise PDFExtractionError(f"Failed to open PDF (possibly corrupted): {exc}") from exc

    try:
        if doc.needs_pass:
            raise PDFExtractionError("PDF is password-protected and cannot be extracted.")
        if doc.page_count == 0:
            raise PDFExtractionError("PDF contains zero pages.")

        pages: List[ExtractedPage] = []
        current_chapter_num = 0
        current_chapter_name = "Front Matter"
        current_section_type = "front_matter"
        total_chars = 0

        for page_index in range(doc.page_count):
            page_number = page_index + 1
            try:
                page = doc.load_page(page_index)
                raw_text = page.get_text("text") or ""
            except Exception as exc:
                raise PDFExtractionError(
                    f"Failed to extract text from page {page_number}: {exc}"
                ) from exc

            cleaned = normalize_text(raw_text)
            total_chars += len(cleaned)

            if not cleaned:
                logger.warning("Page %d of %s contains no extractable text.", page_number, path.name)
                continue

            is_chapter_start = False
            heading = _detect_chapter_heading(cleaned)

            if heading is not None:
                current_chapter_num, current_chapter_name, is_chapter_start = heading
                current_section_type = "chapter"
            elif page_number == 1 and current_chapter_num == 0:
                current_chapter_name = "Title Page"
                current_section_type = "title"
                is_chapter_start = True
            elif EPILOGUE_HEADING_RE.match(cleaned.split("\n", 1)[0]):
                current_chapter_num = 0
                current_chapter_name = "Epilogue & Author's Note"
                current_section_type = "epilogue"
                is_chapter_start = True

            pages.append(
                ExtractedPage(
                    page_number=page_number,
                    raw_text=raw_text,
                    cleaned_text=cleaned,
                    chapter_number=current_chapter_num,
                    chapter_name=current_chapter_name,
                    is_chapter_start=is_chapter_start,
                    section_type=current_section_type,
                    section_key=build_section_key(
                        current_chapter_num, current_section_type, current_chapter_name
                    ),
                )
            )

        if not pages or total_chars == 0:
            raise PDFExtractionError(
                f"PDF '{path.name}' contains no extractable text (possibly scanned images)."
            )

        logger.info(
            "Extracted %d text-bearing pages from '%s' (%d total PDF pages).",
            len(pages),
            path.name,
            doc.page_count,
        )
        return pages, file_hash
    finally:
        doc.close()

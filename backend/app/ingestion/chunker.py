"""Structure-aware overlapping text chunker preserving chapter and page metadata."""

from __future__ import annotations

import hashlib
import re
from typing import List

from app.models.document import DocumentChunk, ExtractedPage

CHUNKER_VERSION = "2"
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?\"”])\s+(?=[A-Z\"“'0-9])")


def _reflow_lines(text: str) -> str:
    """Reflow hard-wrapped PDF lines into clean readable paragraphs.

    Preserves chapter headings and dialogue lines while joining mid-sentence line breaks.
    """
    raw_lines = [line.strip() for line in text.split("\n")]
    paragraphs: List[str] = []
    buffer: List[str] = []

    def flush() -> None:
        if buffer:
            paragraphs.append(" ".join(buffer))
            buffer.clear()

    for line in raw_lines:
        if not line:
            flush()
            continue

        if line == "---":
            flush()
            continue

        # Keep chapter title, "THE END", and author's note on their own paragraphs
        is_heading = bool(
            re.match(r"^Chapter\s+\d+\s*[:\-–—]", line, re.IGNORECASE)
            or re.match(r"^THE\s+END$", line, re.IGNORECASE)
        )
        if is_heading:
            flush()
            paragraphs.append(line)
            continue

        # Start a new paragraph for lines opening dialogue quotes if the previous line ended a sentence
        if buffer and line.startswith(('"', "“")):
            prev = buffer[-1]
            if prev.endswith((".", "!", "?", '"', "”", "—")):
                flush()

        buffer.append(line)

        # If a line ends with sentence-closing punctuation followed by a closing quote,
        # keep checking naturally rather than forcing breaks inside paragraphs.
    flush()
    return "\n\n".join(paragraphs).strip()


def _split_long_unit(text: str, chunk_size: int) -> List[str]:
    """Split an oversized paragraph by sentences, then words if necessary."""
    if len(text) <= chunk_size:
        return [text]

    sentences = SENTENCE_SPLIT_RE.split(text)
    if len(sentences) == 1:
        # Fallback: word-based split
        words = text.split()
        units: List[str] = []
        current: List[str] = []
        current_len = 0
        for word in words:
            add_len = len(word) + (1 if current else 0)
            if current and current_len + add_len > chunk_size:
                units.append(" ".join(current))
                current = [word]
                current_len = len(word)
            else:
                current.append(word)
                current_len += add_len
        if current:
            units.append(" ".join(current))
        return units

    return [s.strip() for s in sentences if s.strip()]


def _tail_overlap(text: str, overlap_chars: int) -> str:
    """Take approximately overlap_chars from the end of text aligned to a word boundary."""
    if overlap_chars <= 0 or not text:
        return ""
    if len(text) <= overlap_chars:
        return text
    snippet = text[-overlap_chars:]
    space_idx = snippet.find(" ")
    if 0 < space_idx < len(snippet) - 1:
        return snippet[space_idx + 1 :].strip()
    return snippet.strip()


def chunk_pages(
    pages: List[ExtractedPage],
    document_name: str,
    chunk_size: int = 700,
    chunk_overlap: int = 120,
) -> List[DocumentChunk]:
    """Chunk extracted PDF pages into overlapping semantic units with full metadata.

    Each chunk stays anchored to its page and chapter so citations always point to
    the exact chapter and page number.
    """
    if chunk_size < 100:
        raise ValueError("chunk_size must be at least 100 characters.")
    if chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be non-negative and smaller than chunk_size.")

    chunks: List[DocumentChunk] = []
    global_index = 0

    for page in pages:
        reflowed = _reflow_lines(page.cleaned_text)
        if not reflowed:
            continue

        # Build atomic paragraph / sentence units
        raw_paragraphs = [p.strip() for p in reflowed.split("\n\n") if p.strip()]
        units: List[str] = []
        for para in raw_paragraphs:
            if len(para) <= chunk_size:
                units.append(para)
            else:
                units.extend(_split_long_unit(para, chunk_size))

        # Preserve chapter heading prefix for every chunk in a chapter so retrieval
        # always knows the chapter context even on continuation chunks.
        chapter_prefix = ""
        if page.chapter_number > 0:
            chapter_prefix = f"Chapter {page.chapter_number}: {page.chapter_name}"

        page_texts: List[str] = []
        current_text = ""

        for unit in units:
            candidate = f"{current_text}\n\n{unit}".strip() if current_text else unit
            if len(candidate) <= chunk_size:
                current_text = candidate
                continue

            if current_text:
                page_texts.append(current_text)
                overlap = _tail_overlap(current_text, chunk_overlap)
                # Only prepend overlap if it leaves meaningful room for the new unit
                if overlap and len(overlap) + 2 + len(unit) <= chunk_size:
                    current_text = f"{overlap}\n\n{unit}"
                else:
                    current_text = unit
            else:
                page_texts.append(unit)
                current_text = ""

        if current_text:
            page_texts.append(current_text)

        # Merge tiny trailing fragments into the preceding chunk on the same page
        if len(page_texts) > 1 and len(page_texts[-1]) < max(120, chunk_overlap):
            last = page_texts.pop()
            if len(page_texts[-1]) + 2 + len(last) <= int(chunk_size * 1.35):
                page_texts[-1] = f"{page_texts[-1]}\n\n{last}"
            else:
                page_texts.append(last)

        for local_idx, raw_chunk_text in enumerate(page_texts):
            # Ensure chapter heading context is embedded in chunk text for stronger retrieval
            chunk_text = raw_chunk_text.strip()
            if (
                chapter_prefix
                and not chunk_text.lower().startswith(f"chapter {page.chapter_number}")
            ):
                chunk_text = f"{chapter_prefix}\n{chunk_text}"

            content_hash = hashlib.sha256(
                f"{document_name}|p{page.page_number}|c{page.chapter_number}|{chunk_text}".encode(
                    "utf-8"
                )
            ).hexdigest()[:16]

            chunk_id = f"ch{page.chapter_number:02d}_p{page.page_number:02d}_{local_idx:02d}"

            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    text=chunk_text,
                    document_name=document_name,
                    chapter_number=page.chapter_number,
                    chapter_name=page.chapter_name,
                    page_number=page.page_number,
                    chunk_index=global_index,
                    char_count=len(chunk_text),
                    word_count=len(chunk_text.split()),
                    content_hash=content_hash,
                    section_type=page.section_type,
                    section_key=page.section_key,
                )
            )
            global_index += 1

    return chunks

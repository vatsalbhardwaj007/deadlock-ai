"""Models describing extracted PDF content, chunks, chapters, and ingestion status."""

from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


def build_section_key(chapter_number: int, section_type: str, chapter_name: str) -> str:
    """Build a stable, unique section identifier used for filtering and UI selection."""
    if section_type == "title":
        return "title_page"
    if section_type == "epilogue":
        return "epilogue"
    if chapter_number > 0:
        return f"chapter:{chapter_number}"
    normalized = "_".join(
        part for part in "".join(ch if ch.isalnum() else " " for ch in chapter_name.lower()).split()
    )
    return f"{section_type or 'section'}:{normalized or 'untitled'}"


class ExtractedPage(BaseModel):
    """Text and chapter metadata extracted from a single PDF page."""

    page_number: int = Field(..., ge=1)
    raw_text: str
    cleaned_text: str
    chapter_number: int = Field(..., ge=0, description="0 for front/back matter")
    chapter_name: str = Field(..., min_length=1)
    is_chapter_start: bool = False
    section_type: str = Field(
        default="chapter",
        description="One of: title, chapter, epilogue, front_matter, back_matter",
    )
    section_key: str = Field(default="", description="Stable unique section identifier")


class DocumentChunk(BaseModel):
    """A retrievable text chunk with rich source metadata."""

    chunk_id: str
    text: str
    document_name: str
    chapter_number: int
    chapter_name: str
    page_number: int
    chunk_index: int
    char_count: int
    word_count: int
    content_hash: str
    section_type: str = "chapter"
    section_key: str = ""

    def to_chroma_metadata(self) -> Dict[str, str | int]:
        """Serialize chunk metadata into ChromaDB-compatible flat primitives."""
        return {
            "document_name": self.document_name,
            "chapter_number": self.chapter_number,
            "chapter_name": self.chapter_name,
            "page_number": self.page_number,
            "chunk_id": self.chunk_id,
            "chunk_index": self.chunk_index,
            "word_count": self.word_count,
            "content_hash": self.content_hash,
            "section_type": self.section_type,
            "section_key": self.section_key,
        }


class ChapterInfo(BaseModel):
    """Summary metadata for a single chapter in the Chapter Explorer."""

    chapter_number: int
    chapter_name: str
    display_title: str
    page_numbers: List[int]
    chunk_count: int
    word_count: int
    preview: str
    section_type: str = "chapter"
    section_key: str = ""


class IngestionState(str, Enum):
    IDLE = "idle"
    RUNNING = "running"
    READY = "ready"
    FAILED = "failed"


class IngestionStatus(BaseModel):
    """Observable status of the document ingestion pipeline."""

    state: IngestionState = IngestionState.IDLE
    document_name: str
    pdf_path: str
    document_hash: Optional[str] = None
    total_pages: int = 0
    total_chapters: int = 0
    total_chunks: int = 0
    last_ingested_at: Optional[datetime] = None
    skipped_duplicate: bool = False
    error: Optional[str] = None
    message: str = "Not yet ingested."


class DocumentInfoResponse(BaseModel):
    """Public metadata returned by GET /api/document."""

    document_name: str
    file_name: str
    file_exists: bool
    file_size_bytes: int = 0
    total_pages: int = 0
    total_chapters: int = 0
    total_chunks: int = 0
    embedding_model: str
    collection_name: str
    ingestion_status: IngestionStatus
    chapters: List[ChapterInfo] = Field(default_factory=list)

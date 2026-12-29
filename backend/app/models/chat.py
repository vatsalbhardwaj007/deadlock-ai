"""Models for chat turns, retrieval results, citations, and WebSocket protocol."""

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class MessageRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class SourceCitation(BaseModel):
    """Source attribution attached to grounded answers."""

    chunk_id: str
    document_name: str
    chapter_number: int
    chapter_name: str
    page_number: int
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    excerpt: str
    label: str = Field(..., description="Formatted citation label")
    section_key: str = ""


class RetrievedChunk(BaseModel):
    """Internal representation of a retrieved chunk with similarity score."""

    chunk_id: str
    text: str
    document_name: str
    chapter_number: int
    chapter_name: str
    page_number: int
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    distance: float = Field(..., ge=0.0)
    section_type: str = "chapter"
    section_key: str = ""

    def to_citation(self, max_excerpt_len: int = 240) -> SourceCitation:
        snippet = " ".join(self.text.split())
        if len(snippet) > max_excerpt_len:
            snippet = snippet[: max_excerpt_len - 1].rstrip() + "…"

        if self.chapter_number > 0:
            label = f"Chapter {self.chapter_number} — {self.chapter_name} | Page {self.page_number}"
        elif self.section_type == "title":
            label = f"Title Page | Page {self.page_number}"
        elif self.section_type == "epilogue":
            label = f"Epilogue & Author's Note | Page {self.page_number}"
        else:
            label = f"{self.chapter_name} | Page {self.page_number}"

        return SourceCitation(
            chunk_id=self.chunk_id,
            document_name=self.document_name,
            chapter_number=self.chapter_number,
            chapter_name=self.chapter_name,
            page_number=self.page_number,
            similarity_score=round(self.similarity_score, 4),
            excerpt=snippet,
            label=label,
            section_key=self.section_key,
        )


class ChatMessage(BaseModel):
    """A single message stored in conversation history."""

    role: MessageRole
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    sources: List[SourceCitation] = Field(default_factory=list)
    chapter_filter: Optional[int] = None
    section_filter: Optional[str] = None


class ClientChatEvent(BaseModel):
    """Incoming WebSocket payload sent by the client."""

    type: Literal["message", "ping", "clear_conversation"]
    conversation_id: Optional[str] = Field(default=None, max_length=128)
    message_id: Optional[str] = Field(default=None, max_length=128)
    content: Optional[str] = Field(default=None, max_length=10000)
    chapter_filter: Optional[int] = Field(default=None, ge=0, le=999)
    section_filter: Optional[str] = Field(default=None, max_length=128)
    # Optional client-supplied history fallback when reconnecting after server restart
    history: Optional[List[Dict[str, str]]] = None

    def effective_section_filter(self) -> Optional[str]:
        """Resolve the stable section filter, accepting legacy numeric chapter filters."""
        if self.section_filter:
            cleaned = self.section_filter.strip()
            if cleaned:
                return cleaned
        if self.chapter_filter is not None:
            if self.chapter_filter == 0:
                return "title_page"
            return f"chapter:{self.chapter_filter}"
        return None


class ServerEventType(str, Enum):
    CONNECTED = "connected"
    PONG = "pong"
    STATUS = "status"
    TOKEN = "token"
    SOURCES = "sources"
    COMPLETE = "complete"
    ERROR = "error"
    CLEARED = "cleared"


class ServerEvent(BaseModel):
    """Outgoing WebSocket JSON event envelope."""

    type: ServerEventType
    conversation_id: Optional[str] = None
    message_id: Optional[str] = None
    content: Optional[str] = None
    stage: Optional[str] = None
    sources: Optional[List[SourceCitation]] = None
    metadata: Optional[Dict[str, Any]] = None
    error_code: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

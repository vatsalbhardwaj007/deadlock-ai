"""End-to-end RAG orchestration engine combining retrieval, guardrails, streaming, and citations."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import AsyncIterator, List, Optional

from app.conversations.manager import ConversationManager
from app.llm.groq_service import StreamingLLMProvider
from app.models.chat import SourceCitation
from app.rag.context_builder import (
    build_llm_messages,
    build_retrieval_query,
    deduplicate_citations,
    normalize_section_key,
    section_label,
)
from app.rag.retriever import SemanticRetriever

logger = logging.getLogger(__name__)


@dataclass
class RAGStreamEvent:
    """Internal event emitted by RAGEngine.answer_stream."""

    kind: str  # "status" | "token" | "sources" | "complete"
    content: str = ""
    stage: str = ""
    sources: Optional[List[SourceCitation]] = None
    best_score: float = 0.0
    insufficient_context: bool = False


class RAGEngine:
    """Coordinates query contextualization, retrieval thresholding, LLM streaming, and history."""

    def __init__(
        self,
        retriever: SemanticRetriever,
        llm_service: StreamingLLMProvider,
        conversation_manager: ConversationManager,
        max_history_turns: int = 6,
    ) -> None:
        self._retriever = retriever
        self._llm = llm_service
        self._conversations = conversation_manager
        self._max_history_turns = max_history_turns

    def _insufficient_message(
        self,
        section_key: Optional[str],
        chapter_filter: Optional[int],
        best_score: float,
    ) -> str:
        label = section_label(section_key, chapter_filter)
        if label:
            return (
                f"I couldn't find sufficiently relevant information in **{label}** "
                "of *The Digital Deadlock* to answer that question reliably. "
                "Try switching the Chapter Explorer back to **All Chapters** or asking about an event, "
                "character, or concept covered in this section."
            )
        return (
            "I couldn't find enough relevant information in *The Digital Deadlock* to answer that "
            "question accurately. DEADLOCK AI only answers from the story itself and won't speculate "
            "beyond the text. Try asking about the characters (Satyam, Shashwat, Kunal, KC, Vashu, "
            "Detective Sharma), Digital Dominion, TechFusion, or specific chapters."
        )

    async def answer_stream(
        self,
        conversation_id: str,
        user_query: str,
        chapter_filter: Optional[int] = None,
        section_key: Optional[str] = None,
    ) -> AsyncIterator[RAGStreamEvent]:
        """Execute the full RAG question-answering pipeline as an async event stream."""
        cleaned_query = user_query.strip()
        history = self._conversations.get_history(conversation_id)
        resolved_section = normalize_section_key(section_key)
        if resolved_section is None and chapter_filter is not None:
            resolved_section = f"chapter:{chapter_filter}" if chapter_filter > 0 else "title_page"

        active_label = section_label(resolved_section, chapter_filter)
        yield RAGStreamEvent(
            kind="status",
            stage="retrieving",
            content=(
                f"Searching {active_label}…"
                if active_label
                else "Searching The Digital Deadlock…"
            ),
        )

        retrieval_query = build_retrieval_query(cleaned_query, history)
        # SentenceTransformer encoding and Chroma queries are synchronous/CPU-bound;
        # keep them off the asyncio event loop.
        chunks, best_score = await asyncio.to_thread(
            self._retriever.retrieve,
            query=retrieval_query,
            chapter_filter=None,
            section_key=resolved_section,
        )

        if not chunks:
            fallback = self._insufficient_message(resolved_section, chapter_filter, best_score)
            self._conversations.append_user_message(
                conversation_id,
                cleaned_query,
                chapter_filter=chapter_filter,
                section_filter=resolved_section,
            )
            self._conversations.append_assistant_message(
                conversation_id,
                fallback,
                sources=[],
                chapter_filter=chapter_filter,
                section_filter=resolved_section,
            )
            yield RAGStreamEvent(
                kind="token",
                content=fallback,
                best_score=best_score,
                insufficient_context=True,
            )
            yield RAGStreamEvent(
                kind="sources",
                sources=[],
                best_score=best_score,
                insufficient_context=True,
            )
            yield RAGStreamEvent(
                kind="complete",
                content=fallback,
                sources=[],
                best_score=best_score,
                insufficient_context=True,
            )
            return

        citations = deduplicate_citations(chunks, max_citations=5)
        messages = build_llm_messages(
            user_query=cleaned_query,
            chunks=chunks,
            history=history,
            max_history_turns=self._max_history_turns,
            chapter_filter=chapter_filter,
            section_key=resolved_section,
        )

        yield RAGStreamEvent(
            kind="status",
            stage="generating",
            content="Synthesizing grounded answer…",
            best_score=best_score,
        )

        collected: List[str] = []
        async for delta in self._llm.stream_chat(messages):
            collected.append(delta)
            yield RAGStreamEvent(kind="token", content=delta, best_score=best_score)

        full_answer = "".join(collected).strip()
        if not full_answer:
            full_answer = self._insufficient_message(resolved_section, chapter_filter, best_score)
            yield RAGStreamEvent(kind="token", content=full_answer, best_score=best_score)

        self._conversations.append_user_message(
            conversation_id,
            cleaned_query,
            chapter_filter=chapter_filter,
            section_filter=resolved_section,
        )
        self._conversations.append_assistant_message(
            conversation_id,
            full_answer,
            sources=citations,
            chapter_filter=chapter_filter,
            section_filter=resolved_section,
        )

        yield RAGStreamEvent(
            kind="sources",
            sources=citations,
            best_score=best_score,
            insufficient_context=False,
        )
        yield RAGStreamEvent(
            kind="complete",
            content=full_answer,
            sources=citations,
            best_score=best_score,
            insufficient_context=False,
        )

"""Tests for RAG retrieval, grounding, multi-chapter queries, follow-ups, and thresholds."""

from __future__ import annotations

import pytest

from app.llm.groq_service import LLMServiceError
from app.models.chat import ChatMessage, MessageRole
from app.rag.context_builder import build_retrieval_query, is_likely_follow_up
from tests.conftest import MockStreamingLLM


@pytest.mark.asyncio
async def test_factual_question_streams_and_cites(indexed_store, make_rag_engine) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(tokens=["Satyam ", "is a developer ", "at TechFusion."])
    engine = make_rag_engine(store, llm, threshold=0.10)

    events = [
        e async for e in engine.answer_stream("conv-factual", "Who is Satyam at TechFusion?")
    ]
    kinds = [e.kind for e in events]
    assert "status" in kinds
    assert "token" in kinds
    assert "sources" in kinds
    assert kinds[-1] == "complete"

    complete = events[-1]
    assert complete.content == "Satyam is a developer at TechFusion."
    assert complete.insufficient_context is False
    assert complete.sources and len(complete.sources) >= 1
    assert any("Chapter" in s.label for s in complete.sources)


@pytest.mark.asyncio
async def test_multi_chapter_question_retrieves_multiple_chapters(indexed_store, make_rag_engine) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(tokens=["KC betrayed TechFusion for Digital Dominion."])
    engine = make_rag_engine(store, llm, threshold=0.05)

    events = [
        e
        async for e in engine.answer_stream(
            "conv-multi",
            "How does KC betrayal connect to Digital Dominion and Detective Sharma?",
        )
    ]
    complete = events[-1]
    chapters_cited = {s.chapter_number for s in (complete.sources or [])}
    assert len(chapters_cited) >= 2


@pytest.mark.asyncio
async def test_follow_up_question_uses_recent_context(indexed_store, make_rag_engine) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(tokens=["First answer."])
    engine = make_rag_engine(store, llm, threshold=0.05)

    # First turn
    _ = [e async for e in engine.answer_stream("conv-follow", "Who is Satyam at TechFusion?")]
    # Follow-up turn
    llm._tokens = ["He pulled the power plug."]
    _ = [e async for e in engine.answer_stream("conv-follow", "How did he stop it?")]

    # Second prompt passed to LLM must include previous turn history
    assert len(llm.received_messages) == 2
    second_prompt_roles = [m["role"] for m in llm.received_messages[1]]
    assert second_prompt_roles.count("user") >= 2
    assert second_prompt_roles.count("assistant") >= 1


@pytest.mark.asyncio
async def test_insufficient_retrieval_does_not_call_llm(indexed_store, make_rag_engine) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(tokens=["Should never be emitted."])
    # Very high threshold simulates completely irrelevant / out-of-scope query
    engine = make_rag_engine(store, llm, threshold=0.99)

    events = [
        e
        async for e in engine.answer_stream(
            "conv-unknown",
            "What is the capital of Mars in year 3000?",
        )
    ]
    complete = events[-1]
    assert complete.insufficient_context is True
    assert complete.sources == []
    assert "couldn't find" in complete.content.lower()
    assert len(llm.received_messages) == 0, "LLM must not be called when retrieval is insufficient"


@pytest.mark.asyncio
async def test_llm_error_propagates_without_polluting_history(indexed_store, make_rag_engine) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(error=LLMServiceError("Rate limited", error_code="groq_rate_limit"))
    engine = make_rag_engine(store, llm, threshold=0.05)

    with pytest.raises(LLMServiceError):
        _ = [e async for e in engine.answer_stream("conv-err", "Who is Satyam?")]

    assert engine._conversations.get_history("conv-err") == []


def test_follow_up_detection_and_query_contextualization() -> None:
    assert is_likely_follow_up("Why did he do it?") is True
    history = [
        ChatMessage(role=MessageRole.USER, content="Why did KC betray TechFusion?"),
        ChatMessage(role=MessageRole.ASSISTANT, content="He wanted power over human behavior."),
    ]
    augmented = build_retrieval_query("Why did he do that?", history)
    assert "KC betray TechFusion" in augmented

    # Unrelated long standalone question should not be contaminated
    standalone = "Explain the Nokia 3310 blackout strategy in the TechFusion server room"
    assert build_retrieval_query(standalone, history) == standalone

"""Regression tests for distinct title-page and epilogue section filtering."""

from __future__ import annotations

import pytest

from tests.conftest import MockStreamingLLM


def test_title_epilogue_and_chapters_have_distinct_section_keys(indexed_store) -> None:
    store, chunks = indexed_store
    title_chunks = [c for c in chunks if c.chapter_name == "Title Page"]
    epilogue_chunks = [c for c in chunks if c.chapter_name == "Epilogue & Author's Note"]
    chapter_chunks = [c for c in chunks if c.chapter_number == 4]

    assert title_chunks and all(c.section_key == "title_page" for c in title_chunks)
    assert epilogue_chunks and all(c.section_key == "epilogue" for c in epilogue_chunks)
    assert chapter_chunks and all(c.section_key == "chapter:4" for c in chapter_chunks)

    sections = {c.section_key for c in store.list_chapters()}
    assert {"title_page", "epilogue", "chapter:1", "chapter:4", "chapter:10"} <= sections


def test_query_filters_title_page_and_epilogue_separately(indexed_store, embedder) -> None:
    store, _ = indexed_store
    query_embedding = embedder.embed_query("The Digital Deadlock epilogue author's note")

    title_results = store.query(query_embedding, top_k=5, section_key="title_page")
    epilogue_results = store.query(query_embedding, top_k=5, section_key="epilogue")

    assert title_results and all(r.section_key == "title_page" for r in title_results)
    assert epilogue_results and all(r.section_key == "epilogue" for r in epilogue_results)
    assert all(r.chapter_name != "Epilogue & Author's Note" for r in title_results)
    assert all(r.chapter_name != "Title Page" for r in epilogue_results)


@pytest.mark.asyncio
async def test_rag_engine_uses_only_selected_section(indexed_store, make_rag_engine) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(tokens=["Grounded answer."])
    engine = make_rag_engine(store, llm, threshold=0.0)

    events = [
        e
        async for e in engine.answer_stream(
            "conv-section",
            "What is the epilogue?",
            section_key="epilogue",
        )
    ]
    complete = events[-1]
    assert complete.sources
    assert all(src.section_key == "epilogue" for src in complete.sources)
    assert all(src.chapter_number == 0 for src in complete.sources)


@pytest.mark.asyncio
async def test_rag_insufficient_message_mentions_selected_section(indexed_store, make_rag_engine) -> None:
    store, _ = indexed_store
    llm = MockStreamingLLM(tokens=["Should not run."])
    engine = make_rag_engine(store, llm, threshold=0.99)

    events = [
        e
        async for e in engine.answer_stream(
            "conv-title-empty",
            "What happens in the final battle?",
            section_key="title_page",
        )
    ]
    complete = events[-1]
    assert complete.insufficient_context is True
    assert "Title Page" in complete.content

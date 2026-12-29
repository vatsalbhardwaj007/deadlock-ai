"""Shared test fixtures with deterministic fake embeddings and mocked streaming LLM."""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import AsyncIterator, Dict, List, Sequence

import pytest

from app.config import PROJECT_ROOT, Settings
from app.conversations.manager import ConversationManager
from app.ingestion.chunker import chunk_pages
from app.ingestion.pdf_extractor import extract_pdf_pages
from app.llm.groq_service import LLMServiceError
from app.rag.engine import RAGEngine
from app.rag.retriever import SemanticRetriever
from app.vectorstore.chroma_store import ChromaVectorStore


class DeterministicEmbeddingService:
    """Fast, deterministic bag-of-words hashed embedding service for unit/integration tests."""

    def __init__(self, dim: int = 128) -> None:
        self._dim = dim
        self._model_name = "deterministic-test-embedder"

    @property
    def model_name(self) -> str:
        return self._model_name

    def _encode(self, text: str) -> List[float]:
        vec = [0.0] * self._dim
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        if not tokens:
            vec[0] = 1.0
            return vec
        for tok in tokens:
            digest = hashlib.sha256(tok.encode("utf-8")).digest()
            idx = int.from_bytes(digest[:2], "big") % self._dim
            sign = 1.0 if digest[2] % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        return [self._encode(t) for t in texts]

    def embed_query(self, query: str) -> List[float]:
        return self._encode(query)


class MockStreamingLLM:
    """Mock async streaming LLM returning configurable tokens or raising controlled errors."""

    def __init__(
        self,
        tokens: Sequence[str] | None = None,
        error: LLMServiceError | None = None,
        model: str = "mock-groq-model",
    ) -> None:
        self._tokens = list(tokens) if tokens is not None else ["Satyam ", "stopped ", "the transfer."]
        self._error = error
        self._model = model
        self.received_messages: List[List[Dict[str, str]]] = []

    @property
    def model(self) -> str:
        return self._model

    @property
    def is_configured(self) -> bool:
        return True

    async def stream_chat(self, messages: List[Dict[str, str]]) -> AsyncIterator[str]:
        self.received_messages.append(messages)
        if self._error is not None:
            raise self._error
        for tok in self._tokens:
            yield tok


@pytest.fixture
def pdf_path() -> Path:
    path = PROJECT_ROOT / "the-digital-deadlock.pdf"
    assert path.exists(), f"Expected PDF at {path}"
    return path


@pytest.fixture
def embedder() -> DeterministicEmbeddingService:
    return DeterministicEmbeddingService(dim=128)


@pytest.fixture
def temp_vector_store(tmp_path: Path) -> ChromaVectorStore:
    return ChromaVectorStore(
        persist_dir=tmp_path / "chroma",
        collection_name="test_deadlock",
    )


@pytest.fixture
def indexed_store(pdf_path: Path, embedder: DeterministicEmbeddingService, temp_vector_store: ChromaVectorStore):
    pages, _ = extract_pdf_pages(pdf_path)
    chunks = chunk_pages(pages, document_name="The Digital Deadlock", chunk_size=700, chunk_overlap=120)
    embeddings = embedder.embed_documents([c.text for c in chunks])
    temp_vector_store.upsert_chunks(chunks, embeddings)
    return temp_vector_store, chunks


@pytest.fixture
def test_settings(tmp_path: Path, pdf_path: Path) -> Settings:
    return Settings(
        groq_api_key="test-key-not-real",
        groq_model="mock-groq-model",
        pdf_path=str(pdf_path),
        chroma_persist_dir=str(tmp_path / "app_chroma"),
        chroma_collection_name="test_app_collection",
        auto_ingest_on_startup=False,
        retrieval_similarity_threshold=0.15,
        retrieval_top_k=5,
        max_message_length=500,
    )


@pytest.fixture
def make_rag_engine(embedder: DeterministicEmbeddingService):
    def _factory(store: ChromaVectorStore, llm: MockStreamingLLM, threshold: float = 0.15) -> RAGEngine:
        retriever = SemanticRetriever(
            embedding_service=embedder,
            vector_store=store,
            top_k=5,
            similarity_threshold=threshold,
        )
        return RAGEngine(
            retriever=retriever,
            llm_service=llm,
            conversation_manager=ConversationManager(),
            max_history_turns=6,
        )

    return _factory

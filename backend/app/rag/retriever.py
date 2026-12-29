"""Semantic retriever with relevance thresholding and optional chapter filtering."""

from __future__ import annotations

import logging
from typing import List, Optional, Tuple

from app.embeddings.service import EmbeddingProvider
from app.models.chat import RetrievedChunk
from app.vectorstore.chroma_store import ChromaVectorStore

logger = logging.getLogger(__name__)


class SemanticRetriever:
    """Retrieves the most relevant chunks from ChromaDB above a similarity threshold."""

    def __init__(
        self,
        embedding_service: EmbeddingProvider,
        vector_store: ChromaVectorStore,
        top_k: int = 6,
        similarity_threshold: float = 0.28,
    ) -> None:
        self._embedding_service = embedding_service
        self._vector_store = vector_store
        self._top_k = top_k
        self._similarity_threshold = similarity_threshold

    @property
    def top_k(self) -> int:
        return self._top_k

    @property
    def similarity_threshold(self) -> float:
        return self._similarity_threshold

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        chapter_filter: Optional[int] = None,
        similarity_threshold: Optional[float] = None,
        section_key: Optional[str] = None,
    ) -> Tuple[List[RetrievedChunk], float]:
        """Search ChromaDB for chunks relevant to `query`.

        Returns:
            Tuple of (filtered_chunks_above_threshold, best_raw_similarity_score).
        """
        cleaned = query.strip()
        if not cleaned:
            return [], 0.0

        k = top_k if top_k is not None else self._top_k
        threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else self._similarity_threshold
        )

        query_embedding = self._embedding_service.embed_query(cleaned)
        candidates = self._vector_store.query(
            query_embedding=query_embedding,
            top_k=k,
            chapter_number=chapter_filter,
            section_key=section_key,
        )

        if not candidates:
            return [], 0.0

        best_score = max(c.similarity_score for c in candidates)
        accepted = [c for c in candidates if c.similarity_score >= threshold]

        logger.debug(
            "Retrieval for %r (section=%s): %d/%d chunks >= threshold %.2f (best=%.3f).",
            cleaned[:60],
            section_key or chapter_filter,
            len(accepted),
            len(candidates),
            threshold,
            best_score,
        )
        return accepted, best_score

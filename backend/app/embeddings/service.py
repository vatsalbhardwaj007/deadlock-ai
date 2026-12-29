"""Sentence-Transformers embedding service with lazy model loading."""

from __future__ import annotations

import logging
import threading
from typing import List, Protocol, Sequence

logger = logging.getLogger(__name__)


class EmbeddingProvider(Protocol):
    """Protocol for embedding providers (enables clean mocking in tests)."""

    @property
    def model_name(self) -> str: ...

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]: ...

    def embed_query(self, query: str) -> List[float]: ...


class SentenceTransformerService:
    """Thread-safe wrapper around SentenceTransformers `all-MiniLM-L6-v2`."""

    def __init__(self, model_name: str = "all-MiniLM-L6-v2", device: str = "cpu") -> None:
        self._model_name = model_name
        self._device = device
        self._model = None
        self._lock = threading.Lock()
        self._encode_lock = threading.Lock()

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def ensure_loaded(self) -> None:
        """Eagerly load the model (call from a worker thread at startup)."""
        self._get_model()

    def _get_model(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    logger.info(
                        "Loading embedding model '%s' on device '%s'…",
                        self._model_name,
                        self._device,
                    )
                    from sentence_transformers import SentenceTransformer

                    try:
                        self._model = SentenceTransformer(
                            self._model_name,
                            device=self._device,
                            local_files_only=True,
                        )
                    except Exception:
                        logger.info(
                            "Model '%s' not found in local cache; downloading from Hugging Face Hub…",
                            self._model_name,
                        )
                        self._model = SentenceTransformer(
                            self._model_name,
                            device=self._device,
                        )
                    logger.info("Embedding model '%s' loaded successfully.", self._model_name)
        return self._model

    def embed_documents(self, texts: Sequence[str]) -> List[List[float]]:
        """Embed a batch of document texts into normalized float vectors."""
        if not texts:
            return []
        model = self._get_model()
        with self._encode_lock:
            vectors = model.encode(
                list(texts),
                batch_size=32,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
        return [vec.tolist() for vec in vectors]

    def embed_query(self, query: str) -> List[float]:
        """Embed a single user query into a normalized float vector."""
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Cannot embed an empty query.")
        model = self._get_model()
        with self._encode_lock:
            vector = model.encode(
                [cleaned],
                normalize_embeddings=True,
                show_progress_bar=False,
            )[0]
        return vector.tolist()

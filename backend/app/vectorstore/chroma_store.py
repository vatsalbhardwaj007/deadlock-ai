"""Persistent ChromaDB vector store with metadata filtering and deduplication."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.models.chat import RetrievedChunk
from app.models.document import ChapterInfo, DocumentChunk, build_section_key

logger = logging.getLogger(__name__)


class ChromaVectorStore:
    """Manages a persistent ChromaDB collection using cosine distance."""

    def __init__(
        self,
        persist_dir: Path,
        collection_name: str = "the_digital_deadlock",
    ) -> None:
        self._persist_dir = Path(persist_dir)
        self._collection_name = collection_name
        self._persist_dir.mkdir(parents=True, exist_ok=True)
        self._client = chromadb.PersistentClient(
            path=str(self._persist_dir),
            settings=ChromaSettings(anonymized_telemetry=False),
        )
        self._collection = self._get_or_create_collection()

    @property
    def collection_name(self) -> str:
        return self._collection_name

    @property
    def persist_dir(self) -> Path:
        return self._persist_dir

    def _get_or_create_collection(self):
        return self._client.get_or_create_collection(
            name=self._collection_name,
            metadata={"hnsw:space": "cosine"},
        )

    def count(self) -> int:
        """Return the number of stored chunks."""
        return self._collection.count()

    def get_collection_metadata(self) -> Dict[str, Any]:
        """Return collection-level metadata (e.g., stored document_hash)."""
        return dict(self._collection.metadata or {})

    def get_stored_document_hash(self) -> Optional[str]:
        """Return the SHA-256 hash of the currently ingested document, if recorded."""
        meta = self.get_collection_metadata()
        val = meta.get("document_hash")
        return str(val) if val else None

    def set_ingestion_metadata(
        self,
        document_name: str,
        document_hash: str,
        total_pages: int,
        total_chapters: int,
        total_chunks: int,
        ingested_at: str,
        extra_metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Persist ingestion metadata on the ChromaDB collection."""
        # Do not pass hnsw:space in modify(); ChromaDB forbids modifying distance config after creation.
        updated = dict(self._collection.metadata or {})
        updated.pop("hnsw:space", None)
        updated.update(
            {
                "document_name": document_name,
                "document_hash": document_hash,
                "total_pages": total_pages,
                "total_chapters": total_chapters,
                "total_chunks": total_chunks,
                "ingested_at": ingested_at,
            }
        )
        if extra_metadata:
            updated.update({k: v for k, v in extra_metadata.items() if v is not None})
        self._collection.modify(metadata=updated)

    def reset(self) -> None:
        """Delete and recreate the collection cleanly for full rebuilds."""
        existing_names = {getattr(col, "name", str(col)) for col in self._client.list_collections()}
        if self._collection_name in existing_names:
            self._client.delete_collection(name=self._collection_name)
            logger.info("Deleted Chroma collection '%s' for rebuild.", self._collection_name)
        self._collection = self._get_or_create_collection()

    def upsert_chunks(
        self,
        chunks: Sequence[DocumentChunk],
        embeddings: Sequence[Sequence[float]],
    ) -> int:
        """Idempotently insert or update chunks keyed by chunk_id.

        Prevents duplicate ingestion when called repeatedly with the same chunks.
        """
        if len(chunks) != len(embeddings):
            raise ValueError("Number of chunks and embeddings must match.")
        if not chunks:
            return 0

        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas = [c.to_chroma_metadata() for c in chunks]

        # Batch upserts in groups of 100
        batch_size = 100
        for start in range(0, len(chunks), batch_size):
            end = start + batch_size
            self._collection.upsert(
                ids=ids[start:end],
                documents=documents[start:end],
                embeddings=[list(e) for e in embeddings[start:end]],
                metadatas=metadatas[start:end],
            )
        return len(chunks)

    def query(
        self,
        query_embedding: Sequence[float],
        top_k: int = 6,
        chapter_number: Optional[int] = None,
        section_key: Optional[str] = None,
    ) -> List[RetrievedChunk]:
        """Perform cosine similarity search with optional stable section metadata filtering."""
        total = self.count()
        if total == 0:
            return []

        where_filter: Optional[Dict[str, Any]] = None
        if section_key:
            where_filter = {"section_key": str(section_key)}
        elif chapter_number is not None:
            where_filter = {"chapter_number": int(chapter_number)}

        n_results = min(max(1, top_k), total)
        raw = self._collection.query(
            query_embeddings=[list(query_embedding)],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas", "distances"],
        )

        ids = (raw.get("ids") or [[]])[0]
        docs = (raw.get("documents") or [[]])[0]
        metas = (raw.get("metadatas") or [[]])[0]
        dists = (raw.get("distances") or [[]])[0]

        results: List[RetrievedChunk] = []
        for cid, doc_text, meta, dist in zip(ids, docs, metas, dists):
            distance = max(0.0, float(dist))
            # ChromaDB cosine distance is in [0, 2]; convert to similarity in [0, 1]
            similarity = max(0.0, min(1.0, 1.0 - distance))
            meta_dict = meta or {}
            ch_num = int(meta_dict.get("chapter_number", 0))
            sec_type = str(meta_dict.get("section_type", "chapter"))
            sec_key = str(meta_dict.get("section_key") or "") or build_section_key(
                ch_num, sec_type, str(meta_dict.get("chapter_name", "Unknown"))
            )
            results.append(
                RetrievedChunk(
                    chunk_id=str(meta_dict.get("chunk_id", cid)),
                    text=str(doc_text),
                    document_name=str(meta_dict.get("document_name", "The Digital Deadlock")),
                    chapter_number=ch_num,
                    chapter_name=str(meta_dict.get("chapter_name", "Unknown")),
                    page_number=int(meta_dict.get("page_number", 0)),
                    similarity_score=similarity,
                    distance=distance,
                    section_type=sec_type,
                    section_key=sec_key,
                )
            )
        results.sort(key=lambda r: r.similarity_score, reverse=True)
        return results

    def list_chapters(self) -> List[ChapterInfo]:
        """Aggregate chapter summaries directly from stored chunk metadata."""
        if self.count() == 0:
            return []

        raw = self._collection.get(include=["documents", "metadatas"])
        docs = raw.get("documents") or []
        metas = raw.get("metadatas") or []

        buckets: Dict[str, Dict[str, Any]] = {}
        for doc_text, meta in zip(docs, metas):
            if not meta:
                continue
            ch_num = int(meta.get("chapter_number", 0))
            ch_name = str(meta.get("chapter_name", "Unknown"))
            section_type = str(meta.get("section_type", "chapter"))
            section_key = str(meta.get("section_key") or "") or build_section_key(
                ch_num, section_type, ch_name
            )
            page_num = int(meta.get("page_number", 0))
            word_count = int(meta.get("word_count", len(str(doc_text).split())))
            chunk_index = int(meta.get("chunk_index", 0))

            if section_key not in buckets:
                buckets[section_key] = {
                    "chapter_number": ch_num,
                    "chapter_name": ch_name,
                    "section_type": section_type,
                    "section_key": section_key,
                    "pages": set(),
                    "chunk_count": 0,
                    "word_count": 0,
                    "first_index": chunk_index,
                    "preview": str(doc_text),
                }
            bucket = buckets[section_key]
            bucket["pages"].add(page_num)
            bucket["chunk_count"] += 1
            bucket["word_count"] += word_count
            if chunk_index < bucket["first_index"]:
                bucket["first_index"] = chunk_index
                bucket["preview"] = str(doc_text)

        chapters: List[ChapterInfo] = []
        # Sort: numbered chapters ascending first, then title/epilogue by first page
        sorted_buckets = sorted(
            buckets.values(),
            key=lambda b: (0 if b["chapter_number"] > 0 else 1, b["chapter_number"], min(b["pages"])),
        )
        for b in sorted_buckets:
            ch_num = b["chapter_number"]
            ch_name = b["chapter_name"]
            display_title = f"Chapter {ch_num}: {ch_name}" if ch_num > 0 else ch_name
            preview_text = " ".join(b["preview"].split())
            if preview_text.lower().startswith(f"chapter {ch_num}:"):
                colon_idx = preview_text.find(":")
                if colon_idx != -1:
                    after = preview_text[colon_idx + 1 :].strip()
                    if after.lower().startswith(ch_name.lower()):
                        preview_text = after[len(ch_name) :].strip()
            if len(preview_text) > 180:
                preview_text = preview_text[:179].rstrip() + "…"

            chapters.append(
                ChapterInfo(
                    chapter_number=ch_num,
                    chapter_name=ch_name,
                    display_title=display_title,
                    page_numbers=sorted(b["pages"]),
                    chunk_count=b["chunk_count"],
                    word_count=b["word_count"],
                    preview=preview_text,
                    section_type=b["section_type"],
                    section_key=b["section_key"],
                )
            )
        return chapters

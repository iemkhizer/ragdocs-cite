"""Qdrant vector store.

Thin wrapper around the Qdrant client that owns collection lifecycle and chunk
upserts during ingestion. Similarity search is added in Phase 2; the same client
and collection are reused there.

Qdrant is the default (free, self-hosted via Docker). The wrapper is intentionally
small so an alternative backend (e.g. Chroma) could implement the same surface.
"""

from __future__ import annotations

import logging

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.config import get_settings
from app.models.schemas import Chunk, RetrievedChunk, SourceType

logger = logging.getLogger("ragdocs.vector_store")


class VectorStore:
    """Manages the chunk collection in Qdrant."""

    def __init__(self) -> None:
        settings = get_settings()
        self.collection = settings.qdrant_collection
        self.dim = settings.embedding_dim
        # ":memory:" uses Qdrant's embedded in-memory mode (handy for tests/CI).
        if settings.qdrant_url == ":memory:":
            self._client = QdrantClient(location=":memory:")
        else:
            self._client = QdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key or None,
            )

    @property
    def client(self) -> QdrantClient:
        return self._client

    def collection_exists(self) -> bool:
        try:
            return self._client.collection_exists(self.collection)
        except Exception:  # pragma: no cover - network/version differences
            existing = {c.name for c in self._client.get_collections().collections}
            return self.collection in existing

    def ensure_collection(self) -> None:
        """Create the collection if it does not already exist."""

        if not self.collection_exists():
            self._create()

    def reset_collection(self) -> None:
        """Drop and recreate the collection (used for a clean re-index)."""

        if self.collection_exists():
            self._client.delete_collection(self.collection)
            logger.info("Dropped collection '%s'", self.collection)
        self._create()

    def _create(self) -> None:
        self._client.create_collection(
            collection_name=self.collection,
            vectors_config=qmodels.VectorParams(
                size=self.dim,
                distance=qmodels.Distance.COSINE,
            ),
        )
        # Payload indexes speed up source-scoped filtering.
        for field in ("source_type", "source_name"):
            try:
                self._client.create_payload_index(
                    collection_name=self.collection,
                    field_name=field,
                    field_schema=qmodels.PayloadSchemaType.KEYWORD,
                )
            except Exception:  # pragma: no cover - index may already exist
                pass
        logger.info("Created collection '%s' (dim=%d, cosine)", self.collection, self.dim)

    @staticmethod
    def _payload(chunk: Chunk) -> dict:
        return {
            "chunk_id": chunk.chunk_id,
            "source_type": chunk.source_type.value,
            "source_name": chunk.source_name,
            "section_title": chunk.section_title,
            "url_or_page": chunk.url_or_page,
            "text": chunk.text,
            "position": chunk.position,
            "extra": chunk.extra,
        }

    def upsert_chunks(self, chunks: list[Chunk], vectors: list[list[float]]) -> int:
        """Upsert chunks with their vectors and metadata payloads."""

        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors length mismatch")
        if not chunks:
            return 0

        points = [
            qmodels.PointStruct(id=chunk.chunk_id, vector=vector, payload=self._payload(chunk))
            for chunk, vector in zip(chunks, vectors)
        ]
        self._client.upsert(collection_name=self.collection, points=points)
        logger.info("Upserted %d chunks into '%s'", len(points), self.collection)
        return len(points)

    def search(
        self,
        query_vector: list[float],
        top_k: int,
        source_types: list[SourceType] | None = None,
    ) -> list[RetrievedChunk]:
        """Return the `top_k` most similar chunks, optionally scoped to source types.

        Searches across all sources by default (multi-source retrieval); a single
        query can therefore pull relevant chunks from docs, PDF, and API reference
        simultaneously.
        """

        query_filter = None
        if source_types:
            query_filter = qmodels.Filter(
                must=[
                    qmodels.FieldCondition(
                        key="source_type",
                        match=qmodels.MatchAny(any=[s.value for s in source_types]),
                    )
                ]
            )

        response = self._client.query_points(
            collection_name=self.collection,
            query=query_vector,
            limit=top_k,
            with_payload=True,
            query_filter=query_filter,
        )

        results: list[RetrievedChunk] = []
        for point in response.points:
            payload = point.payload or {}
            results.append(
                RetrievedChunk(
                    chunk_id=str(payload.get("chunk_id", point.id)),
                    source_type=payload.get("source_type", SourceType.pdf),
                    source_name=payload.get("source_name", ""),
                    section_title=payload.get("section_title", ""),
                    url_or_page=payload.get("url_or_page", ""),
                    text=payload.get("text", ""),
                    position=payload.get("position", 0),
                    extra=payload.get("extra", {}) or {},
                    vector_score=point.score,
                )
            )
        return results

    def count(self) -> int:
        """Total number of stored points."""

        try:
            return self._client.count(self.collection, exact=True).count
        except Exception:
            return 0

    def list_sources(self) -> list[dict]:
        """Aggregate distinct sources (type + name) with chunk counts."""

        sources: dict[tuple[str, str], int] = {}
        next_page = None
        while True:
            records, next_page = self._client.scroll(
                collection_name=self.collection,
                with_payload=["source_type", "source_name"],
                with_vectors=False,
                limit=256,
                offset=next_page,
            )
            for record in records:
                payload = record.payload or {}
                key = (payload.get("source_type", ""), payload.get("source_name", ""))
                sources[key] = sources.get(key, 0) + 1
            if next_page is None:
                break
        return [
            {"source_type": stype, "source_name": sname, "chunks": count}
            for (stype, sname), count in sorted(sources.items())
        ]

    def sample_sections(self, limit: int = 40) -> list[dict]:
        """Sample distinct (source_type, source_name, section_title) triples.

        Used to build content-aware chat suggestions from the ingested corpus.
        """

        seen: set[tuple[str, str, str]] = set()
        out: list[dict] = []
        try:
            records, _ = self._client.scroll(
                collection_name=self.collection,
                with_payload=["source_type", "source_name", "section_title"],
                with_vectors=False,
                limit=max(limit * 6, 60),
            )
        except Exception:
            return out
        for record in records:
            payload = record.payload or {}
            section = (payload.get("section_title") or "").strip()
            if not section:
                continue
            key = (
                payload.get("source_type", ""),
                payload.get("source_name", ""),
                section.lower(),
            )
            if key in seen:
                continue
            seen.add(key)
            out.append(
                {
                    "source_type": payload.get("source_type", ""),
                    "source_name": payload.get("source_name", ""),
                    "section_title": section,
                }
            )
            if len(out) >= limit:
                break
        return out


_store: VectorStore | None = None


def get_vector_store() -> VectorStore:
    """Return a process-wide `VectorStore` singleton."""

    global _store
    if _store is None:
        _store = VectorStore()
    return _store

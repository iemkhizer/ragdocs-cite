"""Retriever.

Embeds a user question with the same embedding model used at ingestion time,
then performs a multi-source vector similarity search over the Qdrant index.
"""

from __future__ import annotations

import logging

from app.config import get_settings
from app.ingestion.embedder import embed_query
from app.models.schemas import RetrievedChunk, SourceType
from app.retrieval.vector_store import get_vector_store

logger = logging.getLogger("ragdocs.retriever")


def retrieve(
    query: str,
    top_k: int | None = None,
    source_types: list[SourceType] | None = None,
) -> list[RetrievedChunk]:
    """Embed `query` and return the top-k most similar chunks across all sources."""

    settings = get_settings()
    k = top_k or settings.top_k

    query_vector = embed_query(query)
    store = get_vector_store()
    results = store.search(query_vector, top_k=k, source_types=source_types)
    logger.info("Retrieved %d chunk(s) for query: %s", len(results), query[:80])
    return results

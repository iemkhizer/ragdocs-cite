"""Embedding client.

Wraps the OpenAI embeddings API (`text-embedding-3-small` by default), batching
requests and retrying transient failures. Used to embed chunks during ingestion
and, in later phases, to embed user queries at search time.
"""

from __future__ import annotations

import logging

from tenacity import retry, stop_after_attempt, wait_exponential

from app.clients import get_openai_client
from app.config import get_settings
from app.models.schemas import Chunk

logger = logging.getLogger("ragdocs.embedder")


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, min=1, max=20))
def _embed_batch(texts: list[str]) -> list[list[float]]:
    settings = get_settings()
    response = get_openai_client().embeddings.create(
        model=settings.embedding_model, input=texts
    )
    # Preserve request order.
    return [item.embedding for item in sorted(response.data, key=lambda d: d.index)]


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts, batching per `EMBED_BATCH_SIZE`."""

    if not texts:
        return []
    settings = get_settings()
    batch_size = max(1, settings.embed_batch_size)
    vectors: list[list[float]] = []
    for start in range(0, len(texts), batch_size):
        batch = texts[start : start + batch_size]
        logger.info("Embedding batch %d-%d of %d", start, start + len(batch), len(texts))
        vectors.extend(_embed_batch(batch))
    return vectors


def embed_query(text: str) -> list[float]:
    """Embed a single query string."""

    return _embed_batch([text])[0]


def embed_chunks(chunks: list[Chunk]) -> list[list[float]]:
    """Embed the text of each chunk, returning vectors aligned to `chunks`."""

    return embed_texts([chunk.text for chunk in chunks])

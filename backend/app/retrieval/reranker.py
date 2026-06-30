"""Cross-encoder re-ranker (PREMIUM).

A secondary relevance pass over the vector-retrieved chunks. A local cross-encoder
(default ``BAAI/bge-reranker-v2-m3``) scores each (question, chunk) pair jointly,
which is more accurate than raw vector-similarity ordering. Runs locally, so it
adds no per-query API cost.

The model is loaded lazily and cached, so importing this module is cheap and does
not require torch to be present until re-ranking actually runs.
"""

from __future__ import annotations

import logging
import math
from functools import lru_cache

from app.config import get_settings
from app.models.schemas import RetrievedChunk

logger = logging.getLogger("ragdocs.reranker")


@lru_cache
def _model():
    """Load and cache the cross-encoder model (imports torch lazily)."""

    from sentence_transformers import CrossEncoder

    settings = get_settings()
    logger.info("Loading cross-encoder reranker: %s", settings.rerank_model)
    return CrossEncoder(settings.rerank_model)


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _normalize(scores: list[float]) -> list[float]:
    """Map raw scores into [0, 1].

    bge-style rerankers emit logits; if any value lies outside [0, 1] we apply a
    sigmoid. Models that already output probabilities are passed through unchanged.
    """

    if any(s < 0.0 or s > 1.0 for s in scores):
        return [_sigmoid(s) for s in scores]
    return scores


def rerank(
    query: str,
    chunks: list[RetrievedChunk],
    top_n: int | None = None,
) -> list[RetrievedChunk]:
    """Re-score chunks against the query and return the top-N by relevance.

    Side effect: sets ``rerank_score`` on every input chunk (so the full set can
    still be shown in the retrieval trace), then returns the highest-scoring N.
    """

    settings = get_settings()
    n = top_n or settings.rerank_top_n
    if not chunks:
        return []

    pairs = [(query, chunk.text) for chunk in chunks]
    raw_scores = [float(s) for s in _model().predict(pairs)]
    scores = _normalize(raw_scores)

    for chunk, score in zip(chunks, scores):
        chunk.rerank_score = score

    ranked = sorted(chunks, key=lambda c: c.rerank_score or 0.0, reverse=True)
    logger.info(
        "Re-ranked %d chunk(s); top score=%.3f",
        len(chunks),
        ranked[0].rerank_score or 0.0,
    )
    return ranked[:n]

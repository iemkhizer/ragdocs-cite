"""Confidence + honest-refusal logic.

The central trust behaviour of the system: if the best re-ranked chunk does not
clear the relevance threshold, we refuse to answer instead of letting the model
guess. We also derive a human-facing confidence label from the top score.
"""

from __future__ import annotations

from app.config import get_settings
from app.models.schemas import RetrievedChunk

# Shown to the user when nothing relevant enough was found.
REFUSAL_MESSAGE = (
    "I couldn't find anything about that in the documentation I have access to, "
    "so I can't answer confidently. This topic does not appear to be covered."
)


def top_score(chunks: list[RetrievedChunk]) -> float:
    """Highest available relevance score (rerank score preferred, else vector score)."""

    if not chunks:
        return 0.0
    best = chunks[0]
    return best.rerank_score if best.rerank_score is not None else best.vector_score


def should_refuse(chunks: list[RetrievedChunk]) -> bool:
    """True when no chunk is relevant enough to support a grounded answer."""

    settings = get_settings()
    if not chunks:
        return True
    return top_score(chunks) < settings.relevance_threshold


def confidence_label(score: float) -> str:
    """Map a relevance score in [0, 1] to a coarse confidence band."""

    settings = get_settings()
    if score < settings.relevance_threshold:
        return "none"
    if score >= 0.7:
        return "high"
    if score >= 0.5:
        return "medium"
    return "low"

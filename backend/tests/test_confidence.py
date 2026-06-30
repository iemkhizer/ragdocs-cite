"""Tests for the confidence + honest-refusal gate."""

from app.generation.confidence import (
    REFUSAL_MESSAGE,
    confidence_label,
    should_refuse,
    top_score,
)
from app.models.schemas import RetrievedChunk, SourceType


def _chunk(rerank: float | None, vector: float = 0.5) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id="x", source_type=SourceType.web, source_name="d",
        text="t", vector_score=vector, rerank_score=rerank,
    )


def test_refuse_when_no_chunks(settings_env):
    assert should_refuse([]) is True
    assert top_score([]) == 0.0


def test_refuse_below_threshold(settings_env):
    # Default RELEVANCE_THRESHOLD is 0.3.
    assert should_refuse([_chunk(0.1)]) is True
    assert should_refuse([_chunk(0.9)]) is False


def test_confidence_labels(settings_env):
    assert confidence_label(0.05) == "none"
    assert confidence_label(0.4) == "low"
    assert confidence_label(0.55) == "medium"
    assert confidence_label(0.85) == "high"


def test_top_score_prefers_rerank(settings_env):
    assert top_score([_chunk(0.8, vector=0.2)]) == 0.8
    # Falls back to vector score when rerank is missing.
    assert top_score([_chunk(None, vector=0.42)]) == 0.42


def test_refusal_message_is_clear():
    assert "covered" in REFUSAL_MESSAGE.lower()

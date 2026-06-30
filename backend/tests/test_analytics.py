"""Tests for the analytics store + aggregations (offline SQLite)."""

from app.analytics.store import get_analytics, init_db, log_query
from app.models.schemas import RetrievedChunk, SourceType


def _chunk(name: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"{name}-id", source_type=SourceType.web, source_name=name,
        text="t", vector_score=0.9, rerank_score=0.8,
    )


def test_aggregations(settings_env):
    init_db()
    log_query("How do I rotate my API key?", False, 0.9, "high", [_chunk("API"), _chunk("Docs")])
    log_query("how do I rotate my API key?", False, 0.9, "high", [_chunk("API")])
    log_query("Do you support Klingon?", True, 0.1, "none", [])
    log_query("do you support klingon?", True, 0.05, "none", [])
    log_query("What is the meaning of life?", True, 0.0, "none", [])

    data = get_analytics(limit=10)
    assert data.total_queries == 5
    assert data.answered == 2
    assert data.refused == 3
    assert data.refusal_rate == round(3 / 5, 4)

    # Case-insensitive grouping: the rotate question counted twice.
    rotate = [q for q in data.top_questions if "rotate" in q.question.lower()]
    assert rotate and rotate[0].count == 2

    # Unanswered list contains only refused questions.
    assert all("rotate" not in q.question.lower() for q in data.unanswered_questions)
    klingon = [q for q in data.unanswered_questions if "klingon" in q.question.lower()]
    assert klingon and klingon[0].count == 2

    # Source usage aggregated from answered queries.
    sources = {s.source_name: s.count for s in data.top_sources}
    assert sources.get("API") == 2
    assert "Docs" in sources


def test_empty_analytics(settings_env):
    init_db()
    data = get_analytics()
    assert data.total_queries == 0
    assert data.refusal_rate == 0.0
    assert data.top_questions == []

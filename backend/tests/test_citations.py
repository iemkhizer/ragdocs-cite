"""Tests for citation building."""

from app.generation.answer import build_citations
from app.models.schemas import RetrievedChunk, SourceType


def _rc(name: str, marker_text: str, loc: str) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=f"id-{name}", source_type=SourceType.openapi, source_name=name,
        section_title="Rotate an API key", url_or_page=loc,
        text=marker_text, vector_score=0.9, rerank_score=0.88,
    )


def test_build_citations_numbering_and_fields():
    chunks = [
        _rc("Acme Cloud API", "POST /api-keys/{id}/rotate ...", "POST /api-keys/{id}/rotate"),
        _rc("Acme Cloud Docs", "Rotate from the dashboard ...", "https://docs/api-keys"),
    ]
    citations = build_citations(chunks)
    assert [c.marker for c in citations] == [1, 2]
    assert citations[0].source_name == "Acme Cloud API"
    assert citations[0].url_or_page == "POST /api-keys/{id}/rotate"
    assert citations[0].score == 0.88
    assert citations[0].chunk_id == "id-Acme Cloud API"


def test_snippet_truncation():
    long_text = "word " * 200
    citations = build_citations([_rc("API", long_text, "loc")])
    assert citations[0].snippet.endswith("...")
    assert len(citations[0].snippet) <= 210

"""Shared test fixtures.

Configures an isolated environment (in-memory Qdrant, temp analytics DB, dummy
OpenAI key) so the offline tests need no external services.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app.retrieval.vector_store as vector_store_mod  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.models.schemas import Chunk, RetrievedChunk, SourceType  # noqa: E402


@pytest.fixture
def settings_env(tmp_path, monkeypatch):
    """Isolated settings: in-memory Qdrant, temp analytics DB, dummy key."""

    monkeypatch.setenv("QDRANT_URL", ":memory:")
    monkeypatch.setenv("OPENAI_API_KEY", "test-dummy")
    monkeypatch.setenv("ANALYTICS_DB_PATH", str(tmp_path / "analytics.db"))
    get_settings.cache_clear()
    vector_store_mod._store = None
    yield get_settings()
    get_settings.cache_clear()
    vector_store_mod._store = None


@pytest.fixture
def unit_vec(settings_env):
    """Factory producing a unit vector (correct embedding dim) at index i."""

    dim = settings_env.embedding_dim

    def _make(i: int) -> list[float]:
        v = [0.0] * dim
        v[i % dim] = 1.0
        return v

    return _make


@pytest.fixture
def make_chunk():
    """Factory for Chunk objects with sensible defaults."""

    counter = {"n": 0}

    def _make(
        text: str,
        source_name: str = "doc",
        source_type: SourceType = SourceType.web,
        section_title: str = "Section",
        url_or_page: str = "https://docs.example.com/x",
    ) -> Chunk:
        counter["n"] += 1
        return Chunk(
            chunk_id=f"{counter['n']:08d}-0000-5000-8000-000000000000",
            source_type=source_type,
            source_name=source_name,
            section_title=section_title,
            url_or_page=url_or_page,
            text=text,
            position=0,
        )

    return _make


class FakeReranker:
    """Query-aware stand-in for a cross-encoder: scores by token overlap.

    Returns logits (outside [0, 1]) so the reranker's sigmoid normalization runs.
    """

    _STOP = {"how", "do", "i", "my", "the", "a", "an", "is", "of", "what", "to", "from", "you"}

    def predict(self, pairs):
        scores = []
        for query, text in pairs:
            q = {w.strip("?.,") for w in query.lower().split()} - self._STOP
            t = set(text.lower().replace("/", " ").replace("{", " ").replace("}", " ").split())
            overlap = len(q & t)
            scores.append(4.0 if overlap >= 2 else (-1.0 if overlap == 1 else -3.0))
        return scores


@pytest.fixture
def fake_reranker():
    return FakeReranker()


def as_retrieved(chunk: Chunk, vector_score: float = 0.9) -> RetrievedChunk:
    """Promote a Chunk to a RetrievedChunk with a vector score."""

    return RetrievedChunk(**chunk.model_dump(), vector_score=vector_score)

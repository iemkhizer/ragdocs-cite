"""End-to-end RAG eval (real embeddings, vector DB, reranker, generation).

This is the live "citation eval + refusal" test. It is opt-in: it runs only when
a real OPENAI_API_KEY is set and a Qdrant instance is reachable. Otherwise it is
skipped, so the offline suite stays green in CI/sandbox.

Run it with:
    docker compose up -d qdrant
    OPENAI_API_KEY=sk-... pytest -m integration tests/test_integration_rag.py
(First run downloads the cross-encoder reranker weights.)
"""

from __future__ import annotations

import os
import socket
from urllib.parse import urlparse

import pytest

pytestmark = pytest.mark.integration

SAMPLE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sample_data")


def _has_real_key() -> bool:
    key = os.getenv("OPENAI_API_KEY", "")
    return bool(key) and key not in {"test-dummy", "dummy"}


def _qdrant_reachable() -> bool:
    url = os.getenv("QDRANT_URL", "http://localhost:6333")
    if url == ":memory:":
        return True
    parsed = urlparse(url)
    host = parsed.hostname or "localhost"
    port = parsed.port or 6333
    try:
        with socket.create_connection((host, port), timeout=1.5):
            return True
    except OSError:
        return False


pytest_skip_reason = None
if not _has_real_key():
    pytest_skip_reason = "OPENAI_API_KEY not set (integration test)"
elif not _qdrant_reachable():
    pytest_skip_reason = "Qdrant not reachable (integration test)"

if pytest_skip_reason:
    pytest.skip(pytest_skip_reason, allow_module_level=True)


@pytest.fixture(scope="module")
def seeded():
    """Ingest the sample PDF + OpenAPI spec into the index once for the module."""

    from app.config import get_settings
    import app.retrieval.vector_store as vs

    get_settings.cache_clear()
    vs._store = None

    from app.ingestion.pipeline import ingest
    from app.models.schemas import IngestRequest, IngestSource, SourceType

    result = ingest(
        IngestRequest(
            reset=True,
            sources=[
                IngestSource(type=SourceType.pdf, path=os.path.join(SAMPLE_DIR, "changelog.pdf"),
                             name="Acme Cloud Changelog"),
                IngestSource(type=SourceType.openapi, path=os.path.join(SAMPLE_DIR, "openapi.yaml"),
                             name="Acme Cloud API"),
            ],
        )
    )
    assert result.total_embedded > 0
    return result


def test_answerable_question_is_grounded_and_cited(seeded):
    from app.generation.answer import generate_chat_response
    from app.models.schemas import ChatRequest

    res = generate_chat_response(ChatRequest(question="How do I rotate my API key?"))

    assert res.refused is False
    assert res.citations, "expected at least one citation"
    # The answer should cite a source about API keys (OpenAPI rotate endpoint or changelog).
    cited = " ".join(f"{c.source_name} {c.section_title} {c.url_or_page}" for c in res.citations).lower()
    assert "key" in cited or "rotate" in cited
    # Inline citation markers present in the answer text.
    assert "[1]" in res.answer


def test_offtopic_question_is_refused(seeded):
    from app.generation.answer import generate_chat_response
    from app.models.schemas import ChatRequest

    res = generate_chat_response(
        ChatRequest(question="What is the airspeed velocity of an unladen swallow?")
    )
    assert res.refused is True
    assert res.citations == []

"""API tests via TestClient with stubbed pipeline + generator (offline)."""

import json

import pytest
from fastapi.testclient import TestClient

import app.generation.answer as answer
from app.config import get_settings
from app.models.schemas import QueryResult, RetrievedChunk, SourceType, TraceStep


def _result(refused: bool) -> QueryResult:
    chunk = RetrievedChunk(
        chunk_id="aaaaaaaa-aaaa-5aaa-8aaa-aaaaaaaaaaaa",
        source_type=SourceType.openapi, source_name="Acme Cloud API",
        section_title="Rotate an API key", url_or_page="POST /api-keys/{keyId}/rotate",
        text="Call rotate to rotate your API key.", vector_score=0.99, rerank_score=0.95,
    )
    return QueryResult(
        query="q", refused=refused,
        confidence=0.0 if refused else 0.95,
        confidence_label="none" if refused else "high",
        context_chunks=[] if refused else [chunk],
        retrieved_chunks=[chunk],
        trace=[TraceStep(step="embed"), TraceStep(step="retrieve"),
               TraceStep(step="rerank"), TraceStep(step="gate")],
    )


@pytest.fixture
def client(settings_env, monkeypatch):
    monkeypatch.setattr(answer, "stream_answer", lambda q, chunks: iter(["You ", "can [1]."]))
    from app.main import app

    return TestClient(app)


def _parse_sse(text: str):
    events = []
    for block in text.strip().split("\n\n"):
        ev, data = None, None
        for line in block.splitlines():
            if line.startswith("event:"):
                ev = line[6:].strip()
            elif line.startswith("data:"):
                data = json.loads(line[5:].strip())
        if ev:
            events.append((ev, data))
    return events


def test_chat_sse_streams_tokens_then_done(client, monkeypatch):
    monkeypatch.setattr(answer, "run_query_pipeline", lambda q, **kw: _result(False))
    r = client.post("/chat", json={"question": "how do I rotate my api key?"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")

    events = _parse_sse(r.text)
    kinds = [e for e, _ in events]
    assert kinds[-1] == "done"
    tokens = "".join(d["text"] for e, d in events if e == "token")
    assert tokens == "You can [1]."

    done = next(d for e, d in events if e == "done")
    assert done["refused"] is False
    assert done["confidence_label"] == "high"
    assert len(done["citations"]) == 1
    assert done["citations"][0]["url_or_page"] == "POST /api-keys/{keyId}/rotate"
    assert [s["step"] for s in done["trace"]] == ["embed", "retrieve", "rerank", "gate"]


def test_api_chat_json(client, monkeypatch):
    monkeypatch.setattr(answer, "run_query_pipeline", lambda q, **kw: _result(False))
    r = client.post("/api/chat", json={"question": "rotate key"})
    assert r.status_code == 200
    body = r.json()
    assert body["answer"] == "You can [1]."
    assert body["citations"][0]["source_name"] == "Acme Cloud API"


def test_refusal_path(client, monkeypatch):
    monkeypatch.setattr(answer, "run_query_pipeline", lambda q, **kw: _result(True))
    body = client.post("/api/chat", json={"question": "meaning of life"}).json()
    assert body["refused"] is True
    assert body["citations"] == []
    assert "covered" in body["answer"].lower()


def test_api_key_gating(client, monkeypatch):
    monkeypatch.setattr(answer, "run_query_pipeline", lambda q, **kw: _result(False))
    monkeypatch.setenv("PUBLIC_API_KEY", "secret-123")
    get_settings.cache_clear()

    assert client.post("/api/chat", json={"question": "x"}).status_code == 401
    assert client.post("/api/chat", json={"question": "x"},
                       headers={"X-API-Key": "wrong"}).status_code == 401
    assert client.post("/api/chat", json={"question": "x"},
                       headers={"X-API-Key": "secret-123"}).status_code == 200
    # SSE chat stays open (not behind the public key).
    assert client.post("/chat", json={"question": "x"}).status_code == 200


def test_health_endpoint(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert "generation_model" in body

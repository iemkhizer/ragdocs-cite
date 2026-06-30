"""End-to-end pipeline tests with stubbed embeddings + reranker (offline).

Exercises the real LangGraph pipeline, vector search (in-memory Qdrant), the
reranker flow, and the honest-refusal gate -- without OpenAI or HF weights.
"""

import app.generation.graph as graph_mod
import app.retrieval.reranker as reranker_mod
from app.generation.graph import run_query_pipeline
from app.models.schemas import SourceType
from app.retrieval.vector_store import get_vector_store


def _seed(store, unit_vec, make_chunk):
    chunks = [
        make_chunk("Rotate your API key from Settings.", source_name="Acme Cloud API",
                   source_type=SourceType.openapi, section_title="Rotate an API key",
                   url_or_page="POST /api-keys/{keyId}/rotate"),
        make_chunk("Billing is processed monthly via invoices.", source_name="Acme Cloud Docs",
                   source_type=SourceType.web, section_title="Billing"),
        make_chunk("Added streaming responses to the chat endpoint.",
                   source_name="changelog.pdf", source_type=SourceType.pdf,
                   section_title="Release 2.4"),
    ]
    store.upsert_chunks(chunks, [unit_vec(0), unit_vec(1), unit_vec(2)])
    return chunks


def test_pipeline_answerable_not_refused(settings_env, unit_vec, make_chunk, fake_reranker, monkeypatch):
    store = get_vector_store()
    store.reset_collection()
    _seed(store, unit_vec, make_chunk)

    monkeypatch.setattr(graph_mod, "embed_query", lambda q: unit_vec(0))
    monkeypatch.setattr(reranker_mod, "_model", lambda: fake_reranker)

    result = run_query_pipeline("how do I rotate my api key?")

    assert result.refused is False
    assert result.confidence_label in {"high", "medium", "low"}
    assert result.context_chunks
    assert result.context_chunks[0].section_title == "Rotate an API key"
    # Full trace captured in order.
    assert [s.step for s in result.trace] == ["embed", "retrieve", "rerank", "gate"]
    assert len(result.retrieved_chunks) == 3


def test_pipeline_offtopic_is_refused(settings_env, unit_vec, make_chunk, fake_reranker, monkeypatch):
    store = get_vector_store()
    store.reset_collection()
    _seed(store, unit_vec, make_chunk)

    # Query embeds to an unrelated direction; reranker finds no overlap.
    monkeypatch.setattr(graph_mod, "embed_query", lambda q: unit_vec(7))
    monkeypatch.setattr(reranker_mod, "_model", lambda: fake_reranker)

    result = run_query_pipeline("what is the meaning of life?")

    assert result.refused is True
    assert result.confidence_label == "none"

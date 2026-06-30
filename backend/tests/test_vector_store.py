"""Vector store tests using in-memory Qdrant (offline)."""

from app.models.schemas import SourceType
from app.retrieval.vector_store import get_vector_store
from tests.conftest import as_retrieved  # noqa: F401  (ensures importability)


def test_upsert_search_count_and_sources(settings_env, unit_vec, make_chunk):
    store = get_vector_store()
    store.reset_collection()

    chunks = [
        make_chunk("Rotate your API key.", source_name="API", source_type=SourceType.openapi),
        make_chunk("Billing is monthly.", source_name="Docs", source_type=SourceType.web),
        make_chunk("Streaming added.", source_name="changelog.pdf", source_type=SourceType.pdf),
    ]
    vectors = [unit_vec(0), unit_vec(1), unit_vec(2)]
    assert store.upsert_chunks(chunks, vectors) == 3
    assert store.count() == 3

    # Query closest to the first chunk's vector.
    results = store.search(unit_vec(0), top_k=3)
    assert results[0].chunk_id == chunks[0].chunk_id
    assert results[0].vector_score > results[1].vector_score

    # Multi-source: all three source types represented.
    assert {r.source_type for r in results} == {
        SourceType.openapi,
        SourceType.web,
        SourceType.pdf,
    }

    sources = {s["source_name"]: s["chunks"] for s in store.list_sources()}
    assert sources == {"API": 1, "Docs": 1, "changelog.pdf": 1}


def test_source_type_filter(settings_env, unit_vec, make_chunk):
    store = get_vector_store()
    store.reset_collection()
    chunks = [
        make_chunk("a", source_type=SourceType.openapi),
        make_chunk("b", source_type=SourceType.web),
    ]
    store.upsert_chunks(chunks, [unit_vec(0), unit_vec(1)])

    only_api = store.search(unit_vec(0), top_k=5, source_types=[SourceType.openapi])
    assert only_api and all(r.source_type == SourceType.openapi for r in only_api)


def test_idempotent_upsert(settings_env, unit_vec, make_chunk):
    store = get_vector_store()
    store.reset_collection()
    chunk = make_chunk("x")
    store.upsert_chunks([chunk], [unit_vec(0)])
    store.upsert_chunks([chunk], [unit_vec(0)])  # same id -> update, not duplicate
    assert store.count() == 1

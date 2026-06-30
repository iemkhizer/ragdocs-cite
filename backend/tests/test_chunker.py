"""Unit tests for the semantic chunker."""

from app.ingestion.chunker import chunk_document, chunk_documents
from app.models.schemas import Document, SourceType


def _doc(text: str) -> Document:
    return Document(
        source_type=SourceType.pdf,
        source_name="changelog.pdf",
        section_title="Release 2.0",
        url_or_page="p.1",
        text=text,
    )


def test_short_document_single_chunk():
    chunks = chunk_document(_doc("A short paragraph about rotating API keys."))
    assert len(chunks) == 1
    assert chunks[0].source_name == "changelog.pdf"
    assert chunks[0].section_title == "Release 2.0"
    assert chunks[0].url_or_page == "p.1"


def test_long_document_splits_into_multiple_chunks():
    paragraph = "This sentence describes a feature in detail. " * 20
    text = "\n\n".join([paragraph] * 6)
    chunks = chunk_document(_doc(text))
    assert len(chunks) > 1
    # Positions are sequential.
    assert [c.position for c in chunks] == list(range(len(chunks)))


def test_chunk_ids_are_deterministic_and_unique():
    doc = _doc("\n\n".join(["Paragraph number {}.".format(i) * 10 for i in range(8)]))
    first = chunk_documents([doc])
    second = chunk_documents([doc])
    ids = [c.chunk_id for c in first]
    assert ids == [c.chunk_id for c in second]  # deterministic
    assert len(ids) == len(set(ids))  # unique


def test_empty_document_yields_no_chunks():
    assert chunk_document(_doc("   \n  \n ")) == []

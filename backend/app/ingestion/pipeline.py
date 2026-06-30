"""Ingestion pipeline orchestrator.

Coordinates the full offline ingestion flow for one or more sources in a single
run: parse -> chunk -> embed -> store. Multiple source types (PDF, docs site,
OpenAPI spec) can be ingested together into the same vector collection, and the
run returns per-source counts.
"""

from __future__ import annotations

import logging

from app.ingestion.chunker import chunk_documents
from app.ingestion.embedder import embed_chunks
from app.ingestion.loaders.openapi_loader import load_openapi
from app.ingestion.loaders.pdf_loader import load_pdf
from app.ingestion.loaders.web_loader import load_web
from app.models.schemas import (
    Document,
    IngestRequest,
    IngestResult,
    IngestSource,
    SourceIngestReport,
    SourceType,
)
from app.retrieval.vector_store import get_vector_store

logger = logging.getLogger("ragdocs.pipeline")


def load_source(source: IngestSource) -> list[Document]:
    """Dispatch a single source to the appropriate loader."""

    if source.type == SourceType.pdf:
        return load_pdf(source.path, source_name=source.name)
    if source.type == SourceType.web:
        return load_web(source.path, source_name=source.name)
    if source.type == SourceType.openapi:
        return load_openapi(source.path, source_name=source.name)
    raise ValueError(f"Unsupported source type: {source.type}")


def ingest(request: IngestRequest) -> IngestResult:
    """Run ingestion for all sources in `request` and persist to the vector store."""

    store = get_vector_store()
    if request.reset:
        store.reset_collection()
    else:
        store.ensure_collection()

    reports: list[SourceIngestReport] = []
    total_documents = total_chunks = total_embedded = 0

    for source in request.sources:
        display_name = source.name or source.path
        report = SourceIngestReport(
            type=source.type, name=display_name, path=source.path
        )
        try:
            documents = load_source(source)
            report.documents = len(documents)

            chunks = chunk_documents(documents)
            report.chunks = len(chunks)

            if chunks:
                vectors = embed_chunks(chunks)
                report.embedded = store.upsert_chunks(chunks, vectors)

            total_documents += report.documents
            total_chunks += report.chunks
            total_embedded += report.embedded
            logger.info(
                "Ingested source '%s': %d docs, %d chunks, %d embedded",
                display_name,
                report.documents,
                report.chunks,
                report.embedded,
            )
        except Exception as exc:  # keep going so one bad source doesn't abort the run
            report.error = str(exc)
            logger.exception("Failed to ingest source '%s'", display_name)

        reports.append(report)

    return IngestResult(
        collection=store.collection,
        reset=request.reset,
        total_documents=total_documents,
        total_chunks=total_chunks,
        total_embedded=total_embedded,
        sources=reports,
    )

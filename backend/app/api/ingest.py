"""Ingestion API router.

Exposes `POST /ingest` to (re)build the vector index from one or more sources,
and `GET /sources` to list what has been ingested so far.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException

from app.ingestion.pipeline import ingest as run_ingest
from app.models.schemas import IngestRequest, IngestResult
from app.retrieval.vector_store import get_vector_store

logger = logging.getLogger("ragdocs.api.ingest")

router = APIRouter(tags=["ingestion"])


@router.post("/ingest", response_model=IngestResult)
def ingest_sources(request: IngestRequest) -> IngestResult:
    """Parse, chunk, embed, and store one or more documentation sources."""

    try:
        return run_ingest(request)
    except Exception as exc:  # surface configuration/runtime errors to the caller
        logger.exception("Ingestion failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/sources")
def list_sources() -> dict:
    """List distinct ingested sources with their chunk counts."""

    store = get_vector_store()
    try:
        if not store.collection_exists():
            return {"collection": store.collection, "total_chunks": 0, "sources": []}
        return {
            "collection": store.collection,
            "total_chunks": store.count(),
            "sources": store.list_sources(),
        }
    except Exception as exc:
        logger.exception("Failed to list sources")
        raise HTTPException(status_code=503, detail=f"Vector store unavailable: {exc}") from exc

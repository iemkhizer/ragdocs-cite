"""LangGraph query pipeline (trace-aware).

Orchestrates the per-question retrieval flow as an explicit node graph:

    embed -> retrieve -> rerank -> gate

Each node records a `TraceStep`, so the API can expose exactly what happened
(which chunks were found, their vector and re-rank scores, and the refusal
decision) as the visible retrieval trace. Using LangGraph here -- rather than a
plain function chain -- is deliberate: the graph structure makes these
intermediate reasoning steps first-class and easy to surface.

Final answer *generation* is performed downstream by `generator.py` (so tokens
can be streamed over SSE) using the `QueryResult` this pipeline produces.
"""

from __future__ import annotations

import logging
import operator
import time
from functools import lru_cache
from typing import Annotated, TypedDict

from langgraph.graph import END, StateGraph

from app.config import get_settings
from app.generation.confidence import confidence_label, should_refuse, top_score
from app.ingestion.embedder import embed_query
from app.models.schemas import QueryResult, RetrievedChunk, SourceType, TraceStep
from app.retrieval.reranker import rerank
from app.retrieval.vector_store import get_vector_store

logger = logging.getLogger("ragdocs.graph")


class QueryState(TypedDict, total=False):
    """Mutable state threaded through the pipeline nodes."""

    query: str
    top_k: int
    source_types: list[SourceType] | None
    query_vector: list[float]
    retrieved: list[RetrievedChunk]
    reranked: list[RetrievedChunk]
    refused: bool
    confidence: float
    confidence_label: str
    # `trace` accumulates across nodes via the add reducer.
    trace: Annotated[list[TraceStep], operator.add]


def _embed_node(state: QueryState) -> dict:
    start = time.perf_counter()
    vector = embed_query(state["query"])
    elapsed = round((time.perf_counter() - start) * 1000, 1)
    return {
        "query_vector": vector,
        "trace": [TraceStep(step="embed", info={"dim": len(vector), "elapsed_ms": elapsed})],
    }


def _retrieve_node(state: QueryState) -> dict:
    start = time.perf_counter()
    store = get_vector_store()
    results = store.search(
        state["query_vector"],
        top_k=state.get("top_k") or get_settings().top_k,
        source_types=state.get("source_types"),
    )
    elapsed = round((time.perf_counter() - start) * 1000, 1)
    return {
        "retrieved": results,
        "trace": [
            TraceStep(
                step="retrieve",
                info={
                    "count": len(results),
                    "top_vector_score": round(results[0].vector_score, 4) if results else 0.0,
                    "elapsed_ms": elapsed,
                },
            )
        ],
    }


def _rerank_node(state: QueryState) -> dict:
    retrieved = state.get("retrieved", [])
    if not retrieved:
        return {
            "reranked": [],
            "trace": [TraceStep(step="rerank", info={"count": 0, "skipped": True})],
        }
    start = time.perf_counter()
    settings = get_settings()
    reranked = rerank(state["query"], retrieved, top_n=settings.rerank_top_n)
    elapsed = round((time.perf_counter() - start) * 1000, 1)
    return {
        "reranked": reranked,
        # `retrieved` chunks now carry rerank_score (rerank mutates them in place).
        "retrieved": retrieved,
        "trace": [
            TraceStep(
                step="rerank",
                info={
                    "model": settings.rerank_model,
                    "kept": len(reranked),
                    "top_rerank_score": round(reranked[0].rerank_score or 0.0, 4),
                    "elapsed_ms": elapsed,
                },
            )
        ],
    }


def _gate_node(state: QueryState) -> dict:
    settings = get_settings()
    reranked = state.get("reranked", [])
    score = top_score(reranked)
    refused = should_refuse(reranked)
    label = confidence_label(score)
    return {
        "refused": refused,
        "confidence": round(score, 4),
        "confidence_label": label,
        "trace": [
            TraceStep(
                step="gate",
                info={
                    "threshold": settings.relevance_threshold,
                    "top_score": round(score, 4),
                    "refused": refused,
                    "confidence": label,
                },
            )
        ],
    }


@lru_cache
def get_graph():
    """Build and cache the compiled LangGraph pipeline."""

    builder = StateGraph(QueryState)
    builder.add_node("embed", _embed_node)
    builder.add_node("retrieve", _retrieve_node)
    builder.add_node("rerank", _rerank_node)
    builder.add_node("gate", _gate_node)

    builder.set_entry_point("embed")
    builder.add_edge("embed", "retrieve")
    builder.add_edge("retrieve", "rerank")
    builder.add_edge("rerank", "gate")
    builder.add_edge("gate", END)

    return builder.compile()


def run_query_pipeline(
    query: str,
    top_k: int | None = None,
    source_types: list[SourceType] | None = None,
) -> QueryResult:
    """Run embed -> retrieve -> rerank -> gate and return a structured result."""

    initial: QueryState = {
        "query": query,
        "top_k": top_k or get_settings().top_k,
        "source_types": source_types,
        "trace": [],
    }
    final = get_graph().invoke(initial)

    return QueryResult(
        query=query,
        refused=final.get("refused", True),
        confidence=final.get("confidence", 0.0),
        confidence_label=final.get("confidence_label", "none"),
        context_chunks=final.get("reranked", []),
        retrieved_chunks=final.get("retrieved", []),
        trace=final.get("trace", []),
    )

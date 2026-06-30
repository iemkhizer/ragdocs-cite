"""Answer orchestration for the chat API.

Ties the Phase 2 pipeline (retrieve -> rerank -> gate) to generation and shapes
the result for clients: builds chunk-level citations for inline [n] markers,
produces a complete JSON response, and emits a Server-Sent-Events stream
(answer tokens first, then a final payload with citations, trace, and confidence).
"""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator

from app.analytics.store import log_query
from app.generation.confidence import REFUSAL_MESSAGE
from app.generation.generator import stream_answer
from app.generation.graph import run_query_pipeline
from app.models.schemas import (
    ChatRequest,
    ChatResponse,
    Citation,
    QueryResult,
    RetrievedChunk,
)

logger = logging.getLogger("ragdocs.answer")

_SNIPPET_CHARS = 200


def build_citations(context_chunks: list[RetrievedChunk]) -> list[Citation]:
    """Map each context chunk to a numbered, chunk-level citation.

    The numbering matches the [n] markers the model is instructed to use, since
    the same ordered `context_chunks` produced the numbered context block.
    """

    citations: list[Citation] = []
    for index, chunk in enumerate(context_chunks, start=1):
        snippet = chunk.text.strip().replace("\n", " ")
        if len(snippet) > _SNIPPET_CHARS:
            snippet = snippet[:_SNIPPET_CHARS].rstrip() + "..."
        citations.append(
            Citation(
                marker=index,
                chunk_id=chunk.chunk_id,
                source_type=chunk.source_type,
                source_name=chunk.source_name,
                section_title=chunk.section_title,
                url_or_page=chunk.url_or_page,
                score=chunk.rerank_score,
                snippet=snippet,
            )
        )
    return citations


def _log(question: str, result: QueryResult) -> None:
    """Record the query for usage analytics (best-effort)."""

    log_query(
        question=question,
        refused=result.refused,
        confidence=result.confidence,
        confidence_label=result.confidence_label,
        retrieved_chunks=result.retrieved_chunks,
    )


def _result_to_response(question: str, result: QueryResult, answer: str) -> ChatResponse:
    citations = [] if result.refused else build_citations(result.context_chunks)
    return ChatResponse(
        question=question,
        answer=answer,
        refused=result.refused,
        confidence=result.confidence,
        confidence_label=result.confidence_label,
        citations=citations,
        retrieved_chunks=result.retrieved_chunks,
        trace=result.trace,
    )


def generate_chat_response(request: ChatRequest) -> ChatResponse:
    """Run the full pipeline and generate a complete (non-streaming) answer."""

    result = run_query_pipeline(
        request.question, top_k=request.top_k, source_types=request.source_types
    )
    _log(request.question, result)
    if result.refused:
        return _result_to_response(request.question, result, REFUSAL_MESSAGE)

    answer = "".join(stream_answer(request.question, result.context_chunks))
    return _result_to_response(request.question, result, answer)


def _sse(event: str, data: dict) -> str:
    """Format a single Server-Sent Event frame."""

    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


def stream_chat_events(request: ChatRequest) -> Iterator[str]:
    """Yield SSE frames: answer tokens, then a final 'done' frame with metadata.

    Frames:
      - event: token  -> {"text": "<partial answer>"}
      - event: done   -> full ChatResponse (citations, trace, confidence, ...)
      - event: error  -> {"detail": "..."} if generation fails mid-stream
    """

    try:
        result = run_query_pipeline(
            request.question, top_k=request.top_k, source_types=request.source_types
        )
    except Exception as exc:  # pipeline/embedding/vector-store failure
        logger.exception("Pipeline failed")
        yield _sse("error", {"detail": str(exc)})
        return

    _log(request.question, result)
    answer_parts: list[str] = []

    if result.refused:
        answer_parts.append(REFUSAL_MESSAGE)
        yield _sse("token", {"text": REFUSAL_MESSAGE})
    else:
        try:
            for token in stream_answer(request.question, result.context_chunks):
                answer_parts.append(token)
                yield _sse("token", {"text": token})
        except Exception as exc:  # generation failure after retrieval
            logger.exception("Generation failed")
            yield _sse("error", {"detail": str(exc)})
            return

    response = _result_to_response(request.question, result, "".join(answer_parts))
    yield _sse("done", response.model_dump())

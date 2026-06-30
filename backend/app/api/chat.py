"""Chat API router.

Endpoints:
  - POST /chat       -> SSE stream (answer tokens, then a 'done' frame). Used by
                        the React app for the live streaming experience.
  - POST /api/chat   -> single JSON `ChatResponse`. A stable contract for the
                        embeddable widget and external integrations, optionally
                        guarded by an API key.

Both return inline + chunk-level citations, the full retrieval trace, and a
confidence indicator. Honest refusals come back with `refused=true`.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.deps import require_api_key
from app.generation.answer import generate_chat_response, stream_chat_events
from app.models.schemas import ChatRequest, ChatResponse

logger = logging.getLogger("ragdocs.api.chat")

router = APIRouter(tags=["chat"])

_SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",  # disable proxy buffering so tokens flush promptly
}


@router.post("/chat")
def chat_stream(request: ChatRequest) -> StreamingResponse:
    """Stream a grounded answer over Server-Sent Events."""

    return StreamingResponse(
        stream_chat_events(request),
        media_type="text/event-stream",
        headers=_SSE_HEADERS,
    )


@router.post("/api/chat", response_model=ChatResponse, dependencies=[Depends(require_api_key)])
def chat_json(request: ChatRequest) -> ChatResponse:
    """Return a complete grounded answer as JSON (stable public contract)."""

    return generate_chat_response(request)

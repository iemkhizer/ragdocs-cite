"""Answer generator.

Turns a question plus re-ranked context chunks into a grounded answer using the
configured OpenAI chat model (default ``gpt-5-mini``). Supports both streaming
(token-by-token, for SSE) and non-streaming generation.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator

from app.clients import get_openai_client
from app.config import get_settings
from app.generation.prompts import SYSTEM_PROMPT, build_user_prompt
from app.models.schemas import RetrievedChunk

logger = logging.getLogger("ragdocs.generator")


def build_messages(question: str, chunks: list[RetrievedChunk]) -> list[dict]:
    """Build the chat messages (system + user) for a grounded answer.

    Pure function (no network), so it can be unit-tested without an API key.
    """

    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(question, chunks)},
    ]


def stream_answer(question: str, chunks: list[RetrievedChunk]) -> Iterator[str]:
    """Yield answer text incrementally as it is generated."""

    settings = get_settings()
    messages = build_messages(question, chunks)
    stream = get_openai_client().chat.completions.create(
        model=settings.generation_model,
        messages=messages,
        stream=True,
    )
    for event in stream:
        if not event.choices:
            continue
        delta = event.choices[0].delta
        token = getattr(delta, "content", None)
        if token:
            yield token


def generate_answer(question: str, chunks: list[RetrievedChunk]) -> str:
    """Generate a complete grounded answer (non-streaming)."""

    settings = get_settings()
    messages = build_messages(question, chunks)
    response = get_openai_client().chat.completions.create(
        model=settings.generation_model,
        messages=messages,
    )
    return response.choices[0].message.content or ""

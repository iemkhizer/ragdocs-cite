"""Shared external clients.

Centralizes the OpenAI client so embeddings (ingestion + query) and generation
share a single, lazily-created, cached instance.
"""

from __future__ import annotations

from functools import lru_cache

from openai import OpenAI

from app.config import get_settings


@lru_cache
def get_openai_client() -> OpenAI:
    """Return a cached OpenAI client, validating that an API key is configured."""

    settings = get_settings()
    if not settings.openai_api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Add it to your .env before ingesting/querying."
        )
    return OpenAI(api_key=settings.openai_api_key)

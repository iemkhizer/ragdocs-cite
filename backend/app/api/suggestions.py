"""Dynamic, content-aware chat suggestions.

Suggestions are derived in priority order:
  1. Real usage  -> the most-asked questions from analytics.
  2. Ingested content -> section titles / sources from the vector store.
  3. Default      -> generic starters when nothing has been ingested yet.

This keeps the empty chat screen reflective of *this* deployment's docs and
real traffic rather than a hardcoded list.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter

from app.analytics.store import get_analytics
from app.models.schemas import Suggestion, SuggestionsResponse, SourceType
from app.retrieval.vector_store import get_vector_store

logger = logging.getLogger("ragdocs.api.suggestions")

router = APIRouter(tags=["suggestions"])

_ICON_BY_TYPE = {
    SourceType.pdf: "sparkle",
    SourceType.web: "lock",
    SourceType.openapi: "key",
}

_DEFAULTS = [
    Suggestion(title="Rotate an API key", question="How do I rotate my API key?", icon="key"),
    Suggestion(title="Latest release", question="What changed in the latest release?", icon="sparkle"),
    Suggestion(
        title="Authentication",
        question="Which endpoints require authentication?",
        icon="lock",
    ),
    Suggestion(
        title="List projects",
        question="How do I list projects with pagination?",
        icon="list",
    ),
]


def _from_usage(limit: int) -> list[Suggestion]:
    try:
        data = get_analytics(limit=limit)
    except Exception:
        return []
    return [
        Suggestion(title="Popular question", question=q.question, icon="message")
        for q in data.top_questions[:limit]
    ]


def _from_content(limit: int) -> list[Suggestion]:
    store = get_vector_store()
    try:
        if not store.collection_exists():
            return []
        sections = store.sample_sections(limit=limit * 3)
    except Exception:
        return []

    out: list[Suggestion] = []
    for s in sections:
        title = s["section_title"]
        if len(title) > 48:
            title = title[:45] + "…"
        try:
            stype = SourceType(s["source_type"])
        except ValueError:
            stype = None
        out.append(
            Suggestion(
                title=title,
                question=f"Tell me about {s['section_title']}.",
                icon=_ICON_BY_TYPE.get(stype, "message") if stype else "message",
                source_type=stype,
            )
        )
        if len(out) >= limit:
            break
    return out


@router.get("/suggestions", response_model=SuggestionsResponse)
def suggestions(limit: int = 4) -> SuggestionsResponse:
    """Return up to `limit` dynamic starter prompts for the empty chat screen."""

    usage = _from_usage(limit)
    if usage:
        return SuggestionsResponse(suggestions=usage[:limit], origin="usage")

    content = _from_content(limit)
    if content:
        return SuggestionsResponse(suggestions=content[:limit], origin="sources")

    return SuggestionsResponse(suggestions=_DEFAULTS[:limit], origin="default")

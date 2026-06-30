"""Shared data models for the RAG pipeline.

These types flow across phases:
  loaders -> `Document` -> chunker -> `Chunk` -> embedder/vector store.
The ingestion API uses `IngestRequest` / `IngestResult`.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    """The kind of source a piece of content was ingested from."""

    pdf = "pdf"
    web = "web"
    openapi = "openapi"


class Document(BaseModel):
    """A parsed, cleaned unit of content from a source, prior to chunking.

    A single source (one PDF, one docs site, one API spec) yields many
    `Document` objects -- typically one per section/page/endpoint.
    """

    source_type: SourceType
    source_name: str = Field(description="Human-readable source identifier, e.g. 'changelog.pdf'.")
    section_title: str = Field(default="", description="Heading/section/endpoint title.")
    url_or_page: str = Field(
        default="",
        description="Locator: page number (PDF), URL (web), or 'METHOD /path' (OpenAPI).",
    )
    text: str = Field(description="Clean, extracted text for this section.")
    extra: dict = Field(default_factory=dict, description="Optional source-specific metadata.")


class Chunk(BaseModel):
    """An embeddable slice of a `Document`, carrying full source-aware metadata.

    Every chunk remembers exactly which document, section, and location it came
    from so answers can be cited at the chunk level.
    """

    chunk_id: str = Field(description="Stable unique id for this chunk.")
    source_type: SourceType
    source_name: str
    section_title: str = ""
    url_or_page: str = ""
    text: str
    position: int = Field(default=0, description="Order of this chunk within its document.")
    extra: dict = Field(default_factory=dict)

    def citation_label(self) -> str:
        """A short human-readable label for inline citations."""

        loc = f" ({self.url_or_page})" if self.url_or_page else ""
        if self.section_title:
            return f"{self.source_name} - {self.section_title}{loc}"
        return f"{self.source_name}{loc}"


# --------------------------------------------------------------------------- #
# Retrieval / query models (Phase 2)
# --------------------------------------------------------------------------- #
class RetrievedChunk(Chunk):
    """A chunk returned from retrieval, annotated with relevance scores."""

    vector_score: float = Field(default=0.0, description="Raw vector similarity score.")
    rerank_score: float | None = Field(
        default=None, description="Cross-encoder relevance score in [0, 1] after re-ranking."
    )


class TraceStep(BaseModel):
    """One step in the retrieval pipeline, captured for the visible trace."""

    step: str = Field(description="Pipeline stage name, e.g. 'retrieve' or 'rerank'.")
    info: dict = Field(default_factory=dict, description="Stage details (counts, scores, timing).")


class Citation(BaseModel):
    """A chunk-level source reference for an inline [n] marker in the answer."""

    marker: int = Field(description="The inline citation number used in the answer, e.g. 1 for [1].")
    chunk_id: str
    source_type: SourceType
    source_name: str
    section_title: str = ""
    url_or_page: str = ""
    score: float | None = Field(default=None, description="Re-rank relevance score in [0, 1].")
    snippet: str = Field(default="", description="Short excerpt of the cited chunk.")


class QueryResult(BaseModel):
    """Structured output of the retrieval pipeline, prior to/independent of generation.

    Holds everything the API needs to render an answer with citations, a
    confidence indicator, and a full retrieval trace.
    """

    query: str
    refused: bool = False
    confidence: float = Field(default=0.0, description="Top relevance score in [0, 1].")
    confidence_label: str = Field(default="low", description="high | medium | low | none.")
    context_chunks: list[RetrievedChunk] = Field(
        default_factory=list, description="Top chunks passed to the generator."
    )
    retrieved_chunks: list[RetrievedChunk] = Field(
        default_factory=list, description="All retrieved chunks (for the trace panel)."
    )
    trace: list[TraceStep] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Chat API contracts (Phase 3)
# --------------------------------------------------------------------------- #
class ChatRequest(BaseModel):
    """Request body for `POST /chat` and `POST /api/chat`."""

    question: str = Field(min_length=1)
    top_k: int | None = Field(default=None, description="Override the number of chunks retrieved.")
    source_types: list[SourceType] | None = Field(
        default=None, description="Restrict retrieval to these source types (default: all)."
    )


class ChatResponse(BaseModel):
    """Complete answer payload (used by the JSON `/api/chat` endpoint and the SSE 'done' event)."""

    question: str
    answer: str
    refused: bool
    confidence: float
    confidence_label: str
    citations: list[Citation] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunk] = Field(
        default_factory=list, description="Every retrieved chunk with scores, for the trace panel."
    )
    trace: list[TraceStep] = Field(default_factory=list)


# --------------------------------------------------------------------------- #
# Analytics contracts (Phase 5)
# --------------------------------------------------------------------------- #
class QuestionCount(BaseModel):
    """A question grouped with how often it was asked."""

    question: str
    count: int


class SourceCount(BaseModel):
    """A source grouped with how often it contributed to answers."""

    source_name: str
    count: int


class DailyCount(BaseModel):
    """Per-day query volume, split by answered vs. refused."""

    date: str = Field(description="Calendar day, YYYY-MM-DD (UTC).")
    answered: int = 0
    refused: int = 0
    total: int = 0


class AnalyticsResponse(BaseModel):
    """Aggregated usage analytics for `GET /analytics`."""

    total_queries: int = 0
    answered: int = 0
    refused: int = 0
    refusal_rate: float = 0.0
    top_questions: list[QuestionCount] = Field(default_factory=list)
    unanswered_questions: list[QuestionCount] = Field(
        default_factory=list, description="Questions the bot could not answer (documentation gaps)."
    )
    top_sources: list[SourceCount] = Field(default_factory=list)
    over_time: list[DailyCount] = Field(
        default_factory=list, description="Daily query volume (answered vs. refused), oldest first."
    )


# --------------------------------------------------------------------------- #
# Ingestion API contracts
# --------------------------------------------------------------------------- #
class IngestSource(BaseModel):
    """One source to ingest in an ingestion request."""

    type: SourceType
    path: str = Field(description="File path (pdf/openapi) or URL (web sitemap / remote spec).")
    name: str | None = Field(default=None, description="Optional display name override.")


class IngestRequest(BaseModel):
    """Request body for `POST /ingest`: ingest one or more sources together."""

    sources: list[IngestSource] = Field(min_length=1)
    reset: bool = Field(
        default=False,
        description="If true, drop and recreate the vector collection before ingesting.",
    )


class SourceIngestReport(BaseModel):
    """Per-source outcome within an ingestion run."""

    type: SourceType
    name: str
    path: str
    documents: int = 0
    chunks: int = 0
    embedded: int = 0
    error: str | None = None


class IngestResult(BaseModel):
    """Response for `POST /ingest`."""

    collection: str
    reset: bool
    total_documents: int
    total_chunks: int
    total_embedded: int
    sources: list[SourceIngestReport]


# --------------------------------------------------------------------------- #
# Users / accounts / settings
# --------------------------------------------------------------------------- #
class UserSettings(BaseModel):
    """Per-user UI preferences ('other settings')."""

    show_citations: bool = True
    show_trace: bool = True
    stream_responses: bool = True
    compact_density: bool = False


class LoginRequest(BaseModel):
    """Lightweight sign-in / registration payload (no password)."""

    email: str = Field(min_length=3, max_length=320)
    name: str = Field(min_length=1, max_length=120)
    plan: str | None = Field(default=None, description="Selected plan; defaults to Free.")


class UserUpdate(BaseModel):
    """Partial update for a user's profile and settings."""

    name: str | None = Field(default=None, max_length=120)
    plan: str | None = Field(default=None, max_length=40)
    theme: str | None = Field(default=None, pattern="^(light|dark)$")
    settings: UserSettings | None = None


class UserOut(BaseModel):
    """User as returned to the client."""

    id: int
    email: str
    name: str
    plan: str
    theme: str
    settings: UserSettings


# --------------------------------------------------------------------------- #
# Dynamic chat suggestions
# --------------------------------------------------------------------------- #
class Suggestion(BaseModel):
    """A starter prompt shown on the empty chat screen."""

    title: str
    question: str
    icon: str = Field(default="message", description="Icon key resolved by the frontend.")
    source_type: SourceType | None = None


class SuggestionsResponse(BaseModel):
    """Dynamic, content-aware chat suggestions."""

    suggestions: list[Suggestion] = Field(default_factory=list)
    origin: str = Field(
        default="default",
        description="Where suggestions came from: 'usage', 'sources', or 'default'.",
    )

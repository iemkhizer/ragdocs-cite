"""Application configuration.

Centralizes all runtime configuration via environment variables so models,
thresholds, and infrastructure endpoints can be tuned without code changes.
Values are loaded from the process environment and an optional `.env` file.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings.

    All fields are overridable through environment variables (case-insensitive).
    See `.env.example` at the repository root for documentation of each value.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # --- App ---
    app_name: str = Field(default="RAG Citations Chatbot")
    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")

    # --- OpenAI ---
    openai_api_key: str = Field(default="")
    # Current-gen, cost-effective default. Fallback: gpt-4.1-mini.
    generation_model: str = Field(default="gpt-5-mini")
    embedding_model: str = Field(default="text-embedding-3-small")

    # --- Re-ranking (local cross-encoder; free, no per-query cost) ---
    rerank_model: str = Field(default="BAAI/bge-reranker-v2-m3")

    # --- Ingestion: chunking + embedding ---
    chunk_max_chars: int = Field(
        default=1200,
        description="Target maximum characters per chunk before a split is forced.",
    )
    chunk_overlap_chars: int = Field(
        default=150,
        description="Character overlap carried between adjacent chunks for context.",
    )
    chunk_min_chars: int = Field(
        default=80,
        description="Chunks shorter than this are merged into a neighbor or dropped.",
    )
    embed_batch_size: int = Field(
        default=64,
        description="Number of chunks embedded per OpenAI API request.",
    )
    embedding_dim: int = Field(
        default=1536,
        description="Vector dimensionality for text-embedding-3-small.",
    )
    web_crawl_max_pages: int = Field(
        default=100,
        description="Safety cap on pages pulled from a sitemap during a crawl.",
    )
    request_timeout_seconds: int = Field(
        default=20,
        description="HTTP timeout for fetching sitemaps, pages, and remote specs.",
    )

    # --- Retrieval / generation tuning ---
    top_k: int = Field(default=8, description="Chunks pulled from the vector DB.")
    rerank_top_n: int = Field(default=4, description="Chunks kept after re-ranking.")
    relevance_threshold: float = Field(
        default=0.3,
        description="Min re-rank score required to answer; below this -> honest refusal.",
    )

    # --- Qdrant vector database ---
    qdrant_url: str = Field(default="http://localhost:6333")
    qdrant_api_key: str = Field(default="")
    qdrant_collection: str = Field(default="ragdocs")

    # --- Public API access (embeddable widget / external integrations) ---
    public_api_key: str = Field(
        default="",
        description="Optional shared key required by the public /api/* endpoints.",
    )

    # --- CORS ---
    cors_allow_origins: list[str] = Field(default=["*"])

    # --- Analytics ---
    analytics_db_path: str = Field(default="./data/analytics.db")

    # --- User accounts / settings database ---
    # SQLAlchemy URL. Defaults to a zero-config local SQLite file. For production
    # use PostgreSQL, e.g. postgresql+psycopg://user:pass@host:5432/ragdocs
    database_url: str = Field(default="sqlite:///./data/app.db")
    default_plan: str = Field(default="Free")


@lru_cache
def get_settings() -> Settings:
    """Return a cached `Settings` instance (loaded once per process)."""

    return Settings()

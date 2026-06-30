"""FastAPI application entrypoint.

Phase 0 establishes the app, CORS, and a health endpoint. Subsequent phases
mount the ingestion, chat, sources, and analytics routers onto this app.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.analytics.store import init_db
from app.api.analytics import router as analytics_router
from app.api.chat import router as chat_router
from app.api.ingest import router as ingest_router
from app.api.suggestions import router as suggestions_router
from app.api.users import router as users_router
from app.config import get_settings
from app.db import init_db as init_user_db

settings = get_settings()

logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))
logger = logging.getLogger("ragdocs")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Application lifespan: eagerly initialize the analytics DB on startup."""

    try:
        init_db()
    except Exception:  # non-fatal; analytics is best-effort and also inits lazily
        logger.warning("Could not initialize analytics DB at startup", exc_info=True)
    try:
        init_user_db()
    except Exception:  # non-fatal; surfaced on first user request otherwise
        logger.warning("Could not initialize user database at startup", exc_info=True)
    yield


def create_app() -> FastAPI:
    """Application factory: build and configure the FastAPI instance."""

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description=(
            "Multi-source, citation-grounded RAG chatbot. Answers strictly from "
            "ingested documentation, cites the exact source chunk, and refuses "
            "honestly when nothing relevant is found."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allow_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health", tags=["system"])
    def health() -> dict:
        """Liveness/readiness probe and basic configuration echo."""

        return {
            "status": "ok",
            "app": settings.app_name,
            "version": __version__,
            "environment": settings.environment,
            "generation_model": settings.generation_model,
            "embedding_model": settings.embedding_model,
            "openai_key_configured": bool(settings.openai_api_key),
        }

    @app.get("/", tags=["system"])
    def root() -> dict:
        """Root endpoint with a pointer to the interactive API docs."""

        return {"name": settings.app_name, "version": __version__, "docs": "/docs"}

    # Phase 1: ingestion + sources endpoints.
    app.include_router(ingest_router)
    # Phase 3: chat (SSE) + public JSON chat endpoints.
    app.include_router(chat_router)
    # Phase 5: usage analytics (JSON + dashboard).
    app.include_router(analytics_router)
    # User accounts / settings + dynamic chat suggestions.
    app.include_router(users_router)
    app.include_router(suggestions_router)

    logger.info("%s v%s initialized (env=%s)", settings.app_name, __version__, settings.environment)
    return app


app = create_app()

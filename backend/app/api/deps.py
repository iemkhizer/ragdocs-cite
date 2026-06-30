"""Shared API dependencies."""

from __future__ import annotations

from fastapi import Header, HTTPException, status

from app.config import get_settings


def require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Guard public `/api/*` endpoints with an optional shared API key.

    If `PUBLIC_API_KEY` is unset, the endpoints are open (useful for local demos).
    If it is set, callers must send a matching `X-API-Key` header.
    """

    settings = get_settings()
    if not settings.public_api_key:
        return
    if x_api_key != settings.public_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Key header.",
        )

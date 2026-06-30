"""User accounts + settings API.

Lightweight, password-less identity keyed by email: `POST /auth/login` creates
the user on first sight (acting as registration) and returns them on subsequent
calls. Profile and preferences are updatable via `PATCH /users/{id}`.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_session
from app.models.db_models import User
from app.models.schemas import LoginRequest, UserOut, UserSettings, UserUpdate

router = APIRouter(tags=["users"])


def _to_out(user: User) -> UserOut:
    try:
        raw = json.loads(user.settings_json or "{}")
    except json.JSONDecodeError:
        raw = {}
    return UserOut(
        id=user.id,
        email=user.email,
        name=user.name,
        plan=user.plan,
        theme=user.theme,
        settings=UserSettings(**raw),
    )


def _get_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.post("/auth/login", response_model=UserOut)
def login(payload: LoginRequest, db: Session = Depends(get_session)) -> UserOut:
    """Sign in by email, creating the account on first use."""

    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            name=payload.name.strip(),
            plan=payload.plan or get_settings().default_plan,
        )
        db.add(user)
    else:
        # Returning user: refresh display name and (optionally) plan.
        user.name = payload.name.strip() or user.name
        if payload.plan:
            user.plan = payload.plan
    db.commit()
    db.refresh(user)
    return _to_out(user)


@router.get("/auth/me", response_model=UserOut)
def me(email: str, db: Session = Depends(get_session)) -> UserOut:
    """Look up a user by email (used to restore a session on reload)."""

    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return _to_out(user)


@router.get("/users/{user_id}", response_model=UserOut)
def get_user(user_id: int, db: Session = Depends(get_session)) -> UserOut:
    return _to_out(_get_or_404(db, user_id))


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(
    user_id: int, payload: UserUpdate, db: Session = Depends(get_session)
) -> UserOut:
    """Update profile (name/plan), theme, and/or settings."""

    user = _get_or_404(db, user_id)
    if payload.name is not None:
        user.name = payload.name.strip()
    if payload.plan is not None:
        user.plan = payload.plan
    if payload.theme is not None:
        user.theme = payload.theme
    if payload.settings is not None:
        user.settings_json = json.dumps(payload.settings.model_dump())
    db.commit()
    db.refresh(user)
    return _to_out(user)

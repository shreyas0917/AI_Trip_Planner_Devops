"""User CRUD operations."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trip_planner.database.models import User

DEFAULT_GUEST_EMAIL = "guest@tripplanner.local"
DEFAULT_GUEST_NAME = "Guest"


async def get_user_by_id(db: AsyncSession, user_id: uuid.UUID) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def get_user_by_email(db: AsyncSession, email: str) -> User | None:
    result = await db.execute(select(User).where(User.email == email))
    return result.scalar_one_or_none()


async def create_user(db: AsyncSession, *, name: str, email: str) -> User:
    user = User(name=name, email=email)
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def get_or_create_guest_user(db: AsyncSession) -> User:
    """Ensure a default guest user exists for unauthenticated trip planning."""
    existing = await get_user_by_email(db, DEFAULT_GUEST_EMAIL)
    if existing:
        return existing
    return await create_user(db, name=DEFAULT_GUEST_NAME, email=DEFAULT_GUEST_EMAIL)

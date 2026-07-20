"""Trip CRUD operations."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from trip_planner.database.models import Trip
from trip_planner.schemas import TripPlanPayload


async def create_trip(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    prompt: str,
    payload: TripPlanPayload,
) -> Trip:
    """Persist a full CrewAI trip payload into PostgreSQL JSONB columns."""
    full_plan: dict[str, Any] = payload.model_dump(mode="json")
    trip = Trip(
        user_id=user_id,
        prompt=prompt,
        destination=payload.destination or None,
        summary=payload.summary or None,
        plan=full_plan,
        budget=payload.budget.model_dump(mode="json"),
        locations=[loc.model_dump(mode="json") for loc in payload.locations],
        accommodation=[stay.model_dump(mode="json") for stay in payload.accommodation],
        tips=list(payload.tips_and_caveats),
        uncertainty_notes=payload.uncertainty_notes or None,
    )
    db.add(trip)
    await db.flush()
    await db.refresh(trip)
    return trip


async def get_trip_by_id(db: AsyncSession, trip_id: uuid.UUID) -> Trip | None:
    result = await db.execute(
        select(Trip)
        .where(Trip.id == trip_id)
        .options(selectinload(Trip.chat_history))
    )
    return result.scalar_one_or_none()


async def list_trips(
    db: AsyncSession,
    *,
    user_id: uuid.UUID | None = None,
    limit: int = 50,
    offset: int = 0,
) -> list[Trip]:
    stmt = select(Trip).order_by(Trip.created_at.desc()).offset(offset).limit(limit)
    if user_id is not None:
        stmt = stmt.where(Trip.user_id == user_id)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def list_recent_trips(
    db: AsyncSession,
    *,
    limit: int = 20,
    user_id: uuid.UUID | None = None,
) -> list[Trip]:
    return await list_trips(db, user_id=user_id, limit=limit, offset=0)


async def delete_trip(db: AsyncSession, trip_id: uuid.UUID) -> bool:
    result = await db.execute(delete(Trip).where(Trip.id == trip_id))
    return (result.rowcount or 0) > 0

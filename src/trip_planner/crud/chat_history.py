"""Chat history CRUD operations."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from trip_planner.database.models import ChatHistory


async def create_chat_entry(
    db: AsyncSession,
    *,
    trip_id: uuid.UUID,
    question: str,
    answer: str,
) -> ChatHistory:
    entry = ChatHistory(trip_id=trip_id, question=question, answer=answer)
    db.add(entry)
    await db.flush()
    await db.refresh(entry)
    return entry


async def list_chat_for_trip(
    db: AsyncSession,
    trip_id: uuid.UUID,
    *,
    limit: int = 100,
) -> list[ChatHistory]:
    result = await db.execute(
        select(ChatHistory)
        .where(ChatHistory.trip_id == trip_id)
        .order_by(ChatHistory.created_at.asc())
        .limit(limit)
    )
    return list(result.scalars().all())

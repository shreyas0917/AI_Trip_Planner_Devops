"""History routes for recent trips."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from trip_planner.crud import trips as trips_crud
from trip_planner.database.session import get_db
from trip_planner.schemas import TripSummaryResponse

router = APIRouter(prefix="/api/v1", tags=["history"])


@router.get("/history", response_model=list[TripSummaryResponse])
async def get_history(
    limit: int = Query(default=20, ge=1, le=100),
    user_id: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[TripSummaryResponse]:
    """Return the latest trips (newest first)."""
    trips = await trips_crud.list_recent_trips(db, limit=limit, user_id=user_id)
    results: list[TripSummaryResponse] = []
    for trip in trips:
        budget = trip.budget if isinstance(trip.budget, dict) else {}
        results.append(
            TripSummaryResponse(
                id=str(trip.id),
                destination=trip.destination or "",
                summary=trip.summary or "",
                prompt=trip.prompt or "",
                budget_total=float(budget.get("total") or 0),
                budget_currency=str(budget.get("currency") or "INR"),
                created_at=trip.created_at,
                updated_at=trip.updated_at,
            )
        )
    return results

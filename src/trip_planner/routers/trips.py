"""Trip planning and trip CRUD routes."""

from __future__ import annotations

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from trip_planner.crud import trips as trips_crud
from trip_planner.database.session import get_db
from trip_planner.schemas import PlanTripRequest, SavedTripResponse, TripSummaryResponse
from trip_planner.services.trip_service import generate_and_save_trip, trip_to_response

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/trips", tags=["trips"])


def _summary_from_trip(trip) -> TripSummaryResponse:
    budget = trip.budget if isinstance(trip.budget, dict) else {}
    return TripSummaryResponse(
        id=str(trip.id),
        destination=trip.destination or "",
        summary=trip.summary or "",
        prompt=trip.prompt or "",
        budget_total=float(budget.get("total") or 0),
        budget_currency=str(budget.get("currency") or "INR"),
        created_at=trip.created_at,
        updated_at=trip.updated_at,
    )


@router.post("/plan", response_model=SavedTripResponse)
async def plan_trip(
    body: PlanTripRequest,
    db: AsyncSession = Depends(get_db),
) -> SavedTripResponse:
    """Generate a trip with CrewAI, save to PostgreSQL, return the saved object."""
    return await generate_and_save_trip(
        db,
        trip_request=body.trip_request,
        user_id=body.user_id,
    )


@router.get("", response_model=list[TripSummaryResponse])
async def list_all_trips(
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    user_id: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
) -> list[TripSummaryResponse]:
    trips = await trips_crud.list_trips(db, user_id=user_id, limit=limit, offset=offset)
    return [_summary_from_trip(t) for t in trips]


@router.get("/{trip_id}", response_model=SavedTripResponse)
async def get_trip(
    trip_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> SavedTripResponse:
    trip = await trips_crud.get_trip_by_id(db, trip_id)
    if trip is None:
        raise HTTPException(status_code=404, detail="Trip not found")
    return trip_to_response(trip)


@router.delete("/{trip_id}", status_code=204, response_class=Response)
async def remove_trip(
    trip_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> Response:
    deleted = await trips_crud.delete_trip(db, trip_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Trip not found")
    return Response(status_code=204)
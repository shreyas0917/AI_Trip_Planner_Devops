"""Trip planning service: run CrewAI unchanged, then persist to PostgreSQL."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from trip_planner.crew_service import run_trip_crew
from trip_planner.crud import trips as trips_crud
from trip_planner.crud import users as users_crud
from trip_planner.database.models import Trip
from trip_planner.json_parse import extract_json_object
from trip_planner.schemas import SavedTripResponse, TripPlanPayload

logger = logging.getLogger(__name__)


def trip_to_response(trip: Trip) -> SavedTripResponse:
    """Rebuild the public API payload from a Trip ORM row."""
    plan = trip.plan if isinstance(trip.plan, dict) else {}

    # Prefer the complete stored CrewAI payload when present
    if plan.get("itinerary") is not None or plan.get("schema_version"):
        data: dict[str, Any] = dict(plan)
    else:
        data = {
            "schema_version": "1.0",
            "trip_request": trip.prompt,
            "destination": trip.destination or "",
            "summary": trip.summary or "",
            "itinerary": plan if isinstance(plan, list) else [],
            "budget": trip.budget or {},
            "locations": trip.locations or [],
            "accommodation": trip.accommodation or [],
            "tips_and_caveats": trip.tips or [],
            "uncertainty_notes": trip.uncertainty_notes or "",
        }

    data.setdefault("trip_request", trip.prompt)
    data.setdefault("destination", trip.destination or "")
    data.setdefault("summary", trip.summary or "")
    data.setdefault("uncertainty_notes", trip.uncertainty_notes or "")
    if trip.budget is not None:
        data.setdefault("budget", trip.budget)
    if trip.locations is not None:
        data.setdefault("locations", trip.locations)
    if trip.accommodation is not None:
        data.setdefault("accommodation", trip.accommodation)
    if trip.tips is not None:
        data.setdefault("tips_and_caveats", trip.tips)

    payload = TripPlanPayload.model_validate(data)
    return SavedTripResponse(
        **payload.model_dump(),
        id=str(trip.id),
        created_at=trip.created_at,
        updated_at=trip.updated_at,
    )


async def generate_and_save_trip(
    db: AsyncSession,
    *,
    trip_request: str,
    user_id: uuid.UUID | None = None,
) -> SavedTripResponse:
    """
    1. Run the existing CrewAI pipeline (unchanged).
    2. Validate JSON with TripPlanPayload.
    3. Persist to PostgreSQL.
    4. Return the saved object.
    """
    prompt = trip_request.strip()
    timeout = float(os.getenv("CREW_TIMEOUT_SECONDS", "300"))
    loop = asyncio.get_running_loop()

    try:
        raw = await asyncio.wait_for(
            loop.run_in_executor(None, lambda: run_trip_crew(prompt, verbose=False)),
            timeout=timeout,
        )
    except asyncio.TimeoutError as exc:
        logger.error("Trip planning timed out after %ss", timeout)
        raise HTTPException(
            status_code=504,
            detail="Trip planning timed out. Please try a simpler request.",
        ) from exc
    except Exception as exc:
        logger.exception("CrewAI planning failed")
        raise HTTPException(status_code=500, detail=f"Planning failed: {exc}") from exc

    try:
        data: dict[str, Any] = extract_json_object(raw)
    except (ValueError, json.JSONDecodeError) as exc:
        logger.error("Failed to parse CrewAI JSON output")
        raise HTTPException(
            status_code=422,
            detail="The planner did not return parseable JSON. Try rephrasing the request.",
        ) from exc

    try:
        payload = TripPlanPayload.model_validate(data)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail=exc.errors(include_url=False),
        ) from exc

    if payload.trip_request.strip() == "":
        payload.trip_request = prompt

    try:
        if user_id is not None:
            user = await users_crud.get_user_by_id(db, user_id)
            if user is None:
                raise HTTPException(status_code=404, detail="User not found")
        else:
            user = await users_crud.get_or_create_guest_user(db)

        trip = await trips_crud.create_trip(
            db,
            user_id=user.id,
            prompt=prompt,
            payload=payload,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("Failed to save trip to database")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to save trip: {exc}",
        ) from exc

    logger.info("Saved trip %s for user %s (%s)", trip.id, user.id, payload.destination)
    return trip_to_response(trip)

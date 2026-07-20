"""FastAPI application: CORS, health, and trip routers with PostgreSQL."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from trip_planner.routers import history, trips

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info("Trip Planner API starting (PostgreSQL-backed)")
    yield
    logger.info("Trip Planner API shutting down")
    try:
        from trip_planner.database.database import get_engine

        await get_engine().dispose()
    except Exception:
        logger.exception("Error disposing database engine")


app = FastAPI(
    title="Trip Planner API",
    version="0.2.0",
    description=(
        "Runs the CrewAI pipeline (LLM knowledge only; no live web search), "
        "persists trip plans to PostgreSQL, and returns validated JSON."
    ),
    lifespan=lifespan,
)

_raw_origins = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://localhost:3001")
_allowed_origins = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(trips.router)
app.include_router(history.router)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


def run_server() -> None:
    import uvicorn

    uvicorn.run(
        "trip_planner.api:app",
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
        reload=os.getenv("RELOAD", "true").lower() == "true",
        log_level=os.getenv("LOG_LEVEL", "info").lower(),
    )

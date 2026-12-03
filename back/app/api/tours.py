"""Read-only endpoint for authored self-guided tours."""
from collections.abc import AsyncGenerator
from typing import Literal

from fastapi import APIRouter, Depends, Query

from app.config import settings
from app.tour_repository import InMemoryTourRepository, PostgresTourRepository, TourRepository

router = APIRouter(prefix="/api/v1/tours", tags=["tours"])


async def get_tour_repository() -> AsyncGenerator[TourRepository, None]:
    """Use PostgreSQL in production; keep the empty adapter explicit for seed mode."""
    if settings.content_retrieval_backend == "seed":
        yield InMemoryTourRepository()
        return

    from app.db import get_db_session

    async for session in get_db_session():
        yield PostgresTourRepository(session)


@router.get("/health")
async def tours_health() -> dict[str, str]:
    """Health endpoint for tours router."""
    return {"status": "ok", "router": "tours"}


@router.get("")
async def list_tours(
    locale: Literal["en", "ar"] = Query(default="en"),
    repository: TourRepository = Depends(get_tour_repository),
) -> dict[str, object]:
    """Return authored tours with their duration, interests and ordered stops."""
    environment = "demo" if settings.content_environment == "demo" else "public"
    tours = await repository.list_tours(locale=locale, environment=environment)
    return {
        "tours": [
            {
                "tour_id": tour.tour_id,
                "name": tour.name,
                "duration_minutes": tour.duration_minutes,
                "interests": list(tour.interests),
                "stops": [
                    {"order": order, "place_id": stop.place_id, "name": stop.name}
                    for order, stop in enumerate(tour.stops, start=1)
                ],
            }
            for tour in tours
        ]
    }

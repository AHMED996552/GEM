"""API places router placeholder."""
from fastapi import APIRouter

router = APIRouter(prefix="/places", tags=["places"])


@router.get("/health")
async def places_health() -> dict[str, str]:
    """Health endpoint placeholder for places router."""
    return {"status": "ok", "router": "places"}

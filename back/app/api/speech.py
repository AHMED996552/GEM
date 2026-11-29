"""API speech router placeholder."""
from fastapi import APIRouter

router = APIRouter(prefix="/speech", tags=["speech"])


@router.get("/health")
async def speech_health() -> dict[str, str]:
    """Health endpoint placeholder for speech router."""
    return {"status": "ok", "router": "speech"}

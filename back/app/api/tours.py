"""API tours router placeholder."""
from fastapi import APIRouter

router = APIRouter(prefix="/tours", tags=["tours"])


@router.get("/health")
async def tours_health() -> dict[str, str]:
    """Health endpoint placeholder for tours router."""
    return {"status": "ok", "router": "tours"}

"""API auth router placeholder."""
from fastapi import APIRouter

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/health")
async def auth_health() -> dict[str, str]:
    """Health endpoint placeholder for auth router."""
    return {"status": "ok", "router": "auth"}

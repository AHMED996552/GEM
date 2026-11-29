"""API content router placeholder."""
from fastapi import APIRouter

router = APIRouter(prefix="/content", tags=["content"])


@router.get("/health")
async def content_health() -> dict[str, str]:
    """Health endpoint placeholder for content router."""
    return {"status": "ok", "router": "content"}

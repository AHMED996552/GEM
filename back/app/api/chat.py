"""API chat router placeholder."""
from fastapi import APIRouter

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/health")
async def chat_health() -> dict[str, str]:
    """Health endpoint placeholder for chat router."""
    return {"status": "ok", "router": "chat"}

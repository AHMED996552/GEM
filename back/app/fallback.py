"""Fallback placeholder."""
from typing import Any, Dict


class FallbackHandler:
    """Fallback handler placeholder when specialists or LLM fail."""

    async def handle_fallback(self, reason: str) -> Dict[str, Any]:
        """Return basic fallback response structure."""
        # TODO: Implement domain-specific fallback responses
        return {"status": "fallback", "message": "Fallback response placeholder."}

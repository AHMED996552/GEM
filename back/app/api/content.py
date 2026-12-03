"""Read-only, approved public content endpoints."""
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Query

router = APIRouter(tags=["content"])


HOME_CONTENT = {
    "en": {
        "story": {
            "title": "Grand Egyptian Museum",
            "text": "Discover the stories of ancient Egypt at the Grand Egyptian Museum.",
        },
        "featured_section": {
            "locale": "en",
            "title": "A museum beside the pyramids",
            "text": "The Grand Egyptian Museum welcomes visitors beside the Giza pyramids, connecting Egypt's ancient heritage with a new place to explore.",
            "locale_status": "available",
        },
        "main_image": {
            "url": "https://images.unsplash.com/photo-1568322445389-f64ac2515020?auto=format&fit=crop&w=1600&q=85",
            "alt": "The pyramids of Giza, near the Grand Egyptian Museum.",
        },
        "primary_action": {"label": "Explore the museum", "target": "/map"},
        "visit_info_url": "https://gem.eg/en/visit/",
    },
    "ar": {
        "story": {
            "title": "المتحف المصري الكبير",
            "text": "اكتشف حكايات مصر القديمة في المتحف المصري الكبير.",
        },
        "featured_section": {
            "locale": "en",
            "title": "A museum beside the pyramids",
            "text": "The Grand Egyptian Museum welcomes visitors beside the Giza pyramids, connecting Egypt's ancient heritage with a new place to explore.",
            "locale_status": "unavailable",
        },
        "main_image": {
            "url": "https://images.unsplash.com/photo-1568322445389-f64ac2515020?auto=format&fit=crop&w=1600&q=85",
            "alt": "أهرامات الجيزة بالقرب من المتحف المصري الكبير.",
        },
        "primary_action": {"label": "استكشف المتحف", "target": "/map"},
        "visit_info_url": "https://gem.eg/visit/",
    },
}


@router.get("/content/health")
async def content_health() -> dict[str, str]:
    """Health endpoint placeholder for content router."""
    return {"status": "ok", "router": "content"}


@router.get("/api/v1/home")
async def get_home(
    locale: Literal["en", "ar"] = Query(default="en"),
) -> dict[str, object]:
    """Return the localized, approved content for the GEM home page."""
    return {
        "contract_version": "1.0",
        "request_id": str(uuid4()),
        "requested_locale": locale,
        "locale": locale,
        "locale_status": "available",
        "home": HOME_CONTENT[locale],
    }

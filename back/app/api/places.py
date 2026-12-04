"""Read-only public place listing for the museum map."""
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Query
from sqlalchemy import text

from app.config import settings
from app.db import AsyncSessionLocal
from app.seed_places import approved_seed_places

router = APIRouter(prefix="/api/v1", tags=["places"])


@router.get("/places")
async def list_places(
    locale: Literal["en", "ar"] = Query(default="en"),
    category: str | None = Query(default=None),
    q: str | None = Query(default=None, max_length=200),
) -> dict[str, object]:
    """List only records exposed through the approval-filtered public views."""
    items: list[dict[str, object]] = []
    categories: list[str] = []
    if settings.content_retrieval_backend == "seed" and settings.content_environment == "demo":
        seeded = [place for place in approved_seed_places() if place.locale == locale]
        categories = sorted({"museum" if place.place_id == "khufus-boats-museum" else "gallery" for place in seeded})
        for place in seeded:
            place_category = "museum" if place.place_id == "khufus-boats-museum" else "gallery"
            if category and category != place_category:
                continue
            if q and q.casefold() not in place.name.casefold() and not any(q.casefold() in alias.casefold() for alias in place.aliases):
                continue
            items.append({
                "place_id": place.place_id, "name": place.name, "category": place_category,
                "area_id": None, "room_code": place.room_code,
                "description": None, "area_name": place.area_name,
                "map_position": {"status": "unavailable"}, "updated_at": None,
                "is_stale": False, "source_title": place.source_title, "source_url": place.source_url,
            })
    elif settings.content_retrieval_backend == "postgres":
        conditions = ["locale = :locale"]
        params: dict[str, object] = {"locale": locale}
        if category:
            conditions.append("category = :category")
            params["category"] = category
        if q:
            conditions.append("(name ILIKE :query OR COALESCE(description, '') ILIKE :query)")
            params["query"] = f"%{q}%"
        statement = text(
            "SELECT id::text AS place_id, name, category, area_id::text AS area_id, room_code, "
            "position_status, map_x, map_y, description, updated_at, is_stale "
            "FROM public_places WHERE " + " AND ".join(conditions) + " ORDER BY name"
        )
        async with AsyncSessionLocal() as session:
            category_result = await session.execute(
                text("SELECT DISTINCT slug FROM public_place_categories WHERE locale = :locale ORDER BY slug"),
                {"locale": locale},
            )
            categories = [row[0] for row in category_result.all()]
            result = await session.execute(statement, params)
            for row in result.mappings():
                position: dict[str, object] = {"status": row["position_status"]}
                if row["position_status"] == "approved":
                    position.update({"map_x": row["map_x"], "map_y": row["map_y"]})
                items.append({
                    "place_id": row["place_id"], "name": row["name"], "category": row["category"],
                    "area_id": row["area_id"], "room_code": row["room_code"],
                    "description": row["description"], "map_position": position,
                    "updated_at": row["updated_at"].isoformat() if row["updated_at"] else None,
                    "is_stale": row["is_stale"],
                })
    return {
        "contract_version": "1.0", "request_id": str(uuid4()), "requested_locale": locale,
        "locale": locale, "locale_status": "available", "items": items, "categories": categories,
    }

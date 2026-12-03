"""Internal contract for deterministic approved-place lookup."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

from app.contracts.retrieval import ApprovalStatus, Environment


class ApprovedPlace(BaseModel):
    """A read-only place record supplied by the places repository."""

    model_config = ConfigDict(frozen=True)

    place_id: str
    name: str
    aliases: tuple[str, ...] = ()
    locale: Literal["ar", "en"]
    approval_status: ApprovalStatus
    source_id: str
    source_title: str = "Approved place record"
    source_url: str = ""
    source_locale: Literal["ar", "en"] | None = None
    location: str | None = None
    nearby_place_ids: tuple[str, ...] = ()


class PlaceSummary(BaseModel):
    """A public-safe place identity with no inferred geometry."""

    model_config = ConfigDict(frozen=True)

    place_id: str
    name: str
    location_status: Literal["approved", "unavailable"] | None = None
    location: str | None = None


class MapExplorerResult(BaseModel):
    """Map Explorer result consumed later by Concierge and the Guard."""

    model_config = ConfigDict(frozen=True)

    status: Literal["ok", "ambiguous", "not_found"]
    match: Literal["exact", "ambiguous", "none"]
    place: PlaceSummary | None = None
    nearby: tuple[PlaceSummary, ...] = ()
    candidates: tuple[PlaceSummary, ...] = ()
    source_ids: tuple[str, ...] = ()
    source_title: str | None = None
    source_url: str | None = None
    source_locale: Literal["ar", "en"] | None = None

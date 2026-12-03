"""Deterministic approved-place lookup; it never estimates a location or route."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable

from app.contracts.map_explorer import ApprovedPlace, MapExplorerResult, PlaceSummary
from app.contracts.retrieval import Environment


class MapExplorer:
    """Read only approved places and stored neighbours from a supplied repository adapter."""

    def __init__(self, places: Iterable[ApprovedPlace] = (), *, max_nearby: int = 5) -> None:
        if max_nearby < 0:
            raise ValueError("max_nearby must not be negative")
        self._places = tuple(places)
        self._max_nearby = max_nearby

    @staticmethod
    def _normalise(value: str) -> str:
        """Normalize English and Arabic names without inventing aliases."""
        value = unicodedata.normalize("NFKD", value.casefold())
        value = "".join(character for character in value if not unicodedata.combining(character))
        value = value.translate(str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه"}))
        return " ".join(re.findall(r"[^\W_]+", value))

    @staticmethod
    def _is_visible(place: ApprovedPlace, environment: Environment) -> bool:
        return place.approval_status == "public_approved" or (
            environment == "demo" and place.approval_status == "demo_approved"
        )

    @staticmethod
    def _summary(place: ApprovedPlace, *, include_location: bool = False) -> PlaceSummary:
        if include_location:
            return PlaceSummary(
                place_id=place.place_id,
                name=place.name,
                location_status="approved" if place.location else "unavailable",
                location=place.location,
            )
        return PlaceSummary(place_id=place.place_id, name=place.name)

    async def find_place(
        self, place_query: str, *, locale: str, environment: Environment
    ) -> MapExplorerResult:
        """Resolve exact approved aliases, or expose ambiguity instead of guessing."""
        query = self._normalise(place_query)
        if not query:
            return MapExplorerResult(status="not_found", match="none")
        visible = tuple(
            place for place in self._places if place.locale == locale and self._is_visible(place, environment)
        )
        matches = tuple(
            place
            for place in visible
            if query in {self._normalise(name) for name in (place.name, *place.aliases)}
        )
        if not matches:
            return MapExplorerResult(status="not_found", match="none")
        if len(matches) > 1:
            return MapExplorerResult(
                status="ambiguous",
                match="ambiguous",
                candidates=tuple(self._summary(place) for place in matches),
            )

        place = matches[0]
        by_id = {candidate.place_id: candidate for candidate in visible}
        nearby = tuple(
            self._summary(by_id[place_id])
            for place_id in place.nearby_place_ids
            if place_id in by_id
        )[: self._max_nearby]
        return MapExplorerResult(
            status="ok",
            match="exact",
            place=self._summary(place, include_location=True),
            nearby=nearby,
            source_ids=(place.source_id,),
            source_title=place.source_title,
            source_url=place.source_url,
            source_locale=place.source_locale or place.locale,
        )

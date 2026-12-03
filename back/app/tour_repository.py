"""Read authored tours without giving the Planner database knowledge."""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Literal, Protocol

from sqlalchemy import text

from app.specialists.tour_planner import AuthoredStop, AuthoredTour

TourEnvironment = Literal["public", "demo"]


class TourRepository(Protocol):
    """Source of authored tours for the API and Concierge."""

    async def list_tours(
        self, *, locale: str, environment: TourEnvironment
    ) -> tuple[AuthoredTour, ...]:
        """Return tours with authored stops in their authored order."""

    async def location_statuses(
        self, place_ids: tuple[str, ...], *, locale: str, environment: str
    ) -> dict[str, str]:
        """Return only approved/unavailable statuses for authored stop places."""


class InMemoryTourRepository:
    """Explicit test/demo adapter; production uses ``PostgresTourRepository``."""

    def __init__(self, tours: Iterable[AuthoredTour] = (), *, location_statuses: dict[str, str] | None = None) -> None:
        self._tours = tuple(tours)
        self._location_statuses = location_statuses or {}

    async def list_tours(
        self, *, locale: str, environment: TourEnvironment
    ) -> tuple[AuthoredTour, ...]:
        del locale, environment
        # Test/demo fixtures represent an already-approved authored catalogue.
        return self._tours

    async def location_statuses(
        self, place_ids: tuple[str, ...], *, locale: str, environment: str
    ) -> dict[str, str]:
        del locale, environment
        return {place_id: self._location_statuses.get(place_id, "unavailable") for place_id in place_ids}


class PostgresTourRepository:
    """Load tours, interest vocabulary and ordered stops from the authored schema."""

    def __init__(self, session: Any) -> None:
        self._session = session

    async def list_tours(
        self, *, locale: str, environment: TourEnvironment
    ) -> tuple[AuthoredTour, ...]:
        result = await self._session.execute(
            text(
                """
                SELECT t.id::text AS tour_id,
                       tt.title AS tour_name,
                       t.duration_minutes,
                       COALESCE(
                           array_agg(DISTINCT i.slug) FILTER (WHERE i.slug IS NOT NULL),
                           ARRAY[]::text[]
                       ) AS interests,
                       COALESCE(
                           jsonb_agg(
                               jsonb_build_object(
                                   'place_id', ts.place_id::text,
                                   'name', pt.name
                               ) ORDER BY ts.stop_order
                           ) FILTER (WHERE ts.id IS NOT NULL),
                           '[]'::jsonb
                       ) AS stops
                FROM tours t
                JOIN approved_content ac
                  ON ac.ref_tour_id = t.id
                 AND (
                     ac.approval_status = 'public_approved'
                     OR (:environment = 'demo' AND ac.approval_status = 'demo_approved')
                 )
                JOIN tour_translations tt
                  ON tt.tour_id = t.id
                 AND tt.locale::text = :locale
                 AND tt.review_status = 'reviewed'
                LEFT JOIN tour_interests ti ON ti.tour_id = t.id
                LEFT JOIN interests i ON i.id = ti.interest_id
                LEFT JOIN tour_stops ts ON ts.tour_id = t.id
                LEFT JOIN place_translations pt
                  ON pt.place_id = ts.place_id
                 AND pt.locale::text = :locale
                GROUP BY t.id, tt.title, t.duration_minutes
                ORDER BY t.id
                """
            ),
            {"locale": locale, "environment": environment},
        )
        return tuple(self._to_tour(row) for row in result.mappings().all())

    async def location_statuses(
        self, place_ids: tuple[str, ...], *, locale: str, environment: str
    ) -> dict[str, str]:
        if not place_ids:
            return {}
        result = await self._session.execute(
            text(
                """
                SELECT p.id::text AS place_id,
                       CASE WHEN p.position_status = 'verified'
                                 AND ac.id IS NOT NULL THEN 'approved'
                            ELSE 'unavailable' END AS location_status
                FROM places p
                LEFT JOIN approved_content ac
                  ON ac.ref_place_id = p.id
                 AND (ac.approval_status = 'public_approved'
                      OR (:environment = 'demo' AND ac.approval_status = 'demo_approved'))
                WHERE p.id::text = ANY(:place_ids)
                """
            ),
            {"place_ids": list(place_ids), "locale": locale, "environment": environment},
        )
        statuses = {str(row["place_id"]): str(row["location_status"]) for row in result.mappings().all()}
        return {place_id: statuses.get(place_id, "unavailable") for place_id in place_ids}

    @staticmethod
    def _to_tour(row: Any) -> AuthoredTour:
        stops = tuple(
            AuthoredStop(
                place_id=str(stop["place_id"]),
                # The FK guarantees a place; a translation can be absent.
                # Never invent a name: expose its stable authored identifier.
                name=str(stop["name"] or stop["place_id"]),
            )
            for stop in row["stops"]
        )
        return AuthoredTour(
            tour_id=str(row["tour_id"]),
            name=str(row["tour_name"]),
            duration_minutes=int(row["duration_minutes"]),
            interests=tuple(str(interest) for interest in row["interests"]),
            stops=stops,
        )

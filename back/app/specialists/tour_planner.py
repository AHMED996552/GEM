"""Deterministic selection of authored self-guided tours.

This module deliberately has no database dependency. The API/repository layer
supplies authored tours, while this specialist applies UC-08's stable selection
rule to them.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Literal, Sequence


@dataclass(frozen=True)
class AuthoredStop:
    """A stop exactly as it appears in an authored tour."""

    place_id: str
    name: str


@dataclass(frozen=True)
class AuthoredTour:
    """A published tour eligible for selection by the planner."""

    tour_id: str
    name: str
    duration_minutes: int
    interests: tuple[str, ...]
    stops: tuple[AuthoredStop, ...]


@dataclass(frozen=True)
class ConversationMessage:
    """One prior message supplied by the Concierge, in chronological order.

    The planner consumes this read-only context; it never calls a specialist or
    chat service to retrieve more messages itself.
    """

    role: Literal["visitor", "concierge", "specialist"]
    content: str
    specialist: str | None = None


@dataclass(frozen=True)
class TourPlanningRequest:
    """The Concierge-to-Planner request for a self-guided tour.

    ``conversation`` includes relevant earlier chat and responses already
    collected by the Concierge. ``time_minutes`` and ``interests`` are the
    Concierge's structured extraction from that context/current visitor turn.
    A later extraction step can use the context when either is missing.
    """

    request_id: str
    trace_id: str
    locale: str
    time_minutes: int | None
    interests: tuple[str, ...]
    conversation: tuple[ConversationMessage, ...] = ()


@dataclass(frozen=True)
class PlannedStop:
    """A stop emitted by the Planner without altering the authored itinerary."""

    order: int
    place_id: str
    name: str
    reason: str | None = None
    evidence: tuple[object, ...] = ()


@dataclass(frozen=True)
class TourPlan:
    """The tour payload returned when an authored tour has been selected."""

    tour_id: str
    name: str
    stops: tuple[PlannedStop, ...]


@dataclass(frozen=True)
class TourPlanningResponse:
    """UC-08 response emitted by the Tour Planner.

    ``clarify_fields`` identifies exactly what the Concierge must ask for.
    ``available_durations`` is supplied when no authored tour fits the stated
    time, so the Concierge can explain the available alternatives.
    """

    contract_version: str
    request_id: str
    trace_id: str
    specialist: Literal["tour_planner"]
    status: Literal["ok", "clarify", "not_found"]
    message: str
    tour: TourPlan | None = None
    clarify_fields: tuple[Literal["time", "interest"], ...] = ()
    available_durations: tuple[int, ...] = ()


def _normalise_interest(value: str) -> str:
    return " ".join(value.casefold().split())


class TourPlanner:
    """Select authored tours without changing their stops or order."""

    @staticmethod
    def select_tour(
        tours: Iterable[AuthoredTour],
        *,
        time_minutes: int,
        interests: Sequence[str],
    ) -> AuthoredTour | None:
        """Return the UC-08 winner, or ``None`` when no tour matches.

        Tours must fit the visitor's available time and share at least one
        stated interest. Ties are resolved by interest-match count, longest
        fitting duration, and finally the lexicographically lowest ``tour_id``.
        """
        if time_minutes < 0:
            raise ValueError("time_minutes must not be negative")

        visitor_interests = {
            _normalise_interest(interest)
            for interest in interests
            if _normalise_interest(interest)
        }
        if not visitor_interests:
            return None

        candidates: list[tuple[int, AuthoredTour]] = []
        for tour in tours:
            if tour.duration_minutes > time_minutes:
                continue
            tour_interests = {_normalise_interest(interest) for interest in tour.interests}
            interest_match = len(visitor_interests & tour_interests)
            if interest_match:
                candidates.append((interest_match, tour))

        if not candidates:
            return None

        return min(
            candidates,
            key=lambda candidate: (
                -candidate[0],
                -candidate[1].duration_minutes,
                candidate[1].tour_id,
            ),
        )[1]

    @classmethod
    def select_for_request(
        cls,
        tours: Iterable[AuthoredTour],
        request: TourPlanningRequest,
    ) -> AuthoredTour | None:
        """Select using Concierge-extracted criteria from a planner request.

        Incomplete criteria deliberately produce no selection. The Concierge
        uses that state to issue the UC-08 clarification for time or interest.
        """
        if request.time_minutes is None or not request.interests:
            return None
        return cls.select_tour(
            tours,
            time_minutes=request.time_minutes,
            interests=request.interests,
        )

    @classmethod
    def plan(
        cls,
        tours: Iterable[AuthoredTour],
        request: TourPlanningRequest,
    ) -> TourPlanningResponse:
        """Produce the Planner half of the UC-08 contract.

        Reasons and evidence remain empty at this stage; a subsequent approved
        content lookup enriches each ``PlannedStop`` without changing its order.
        """
        tours = tuple(tours)
        missing: list[Literal["time", "interest"]] = []
        if request.time_minutes is None:
            missing.append("time")
        if not request.interests:
            missing.append("interest")
        if missing:
            labels = " and ".join(
                "how much time you have" if field == "time" else "what interests you"
                for field in missing
            )
            return cls._response(
                request,
                status="clarify",
                message=f"Please tell me {labels}.",
                clarify_fields=tuple(missing),
            )

        if request.time_minutes < 0:
            raise ValueError("time_minutes must not be negative")

        selected = cls.select_for_request(tours, request)
        if selected is None:
            durations = tuple(sorted({tour.duration_minutes for tour in tours}))
            if not any(tour.duration_minutes <= request.time_minutes for tour in tours):
                message = "No authored tour fits the available time."
            else:
                message = "No authored tour matches the requested interests within the available time."
            return cls._response(
                request,
                status="not_found",
                message=message,
                available_durations=durations,
            )

        return cls._response(
            request,
            status="ok",
            message=f"Here is the {selected.name} tour.",
            tour=TourPlan(
                tour_id=selected.tour_id,
                name=selected.name,
                stops=tuple(
                    PlannedStop(order=index, place_id=stop.place_id, name=stop.name)
                    for index, stop in enumerate(selected.stops, start=1)
                ),
            ),
        )

    @staticmethod
    def _response(
        request: TourPlanningRequest,
        *,
        status: Literal["ok", "clarify", "not_found"],
        message: str,
        tour: TourPlan | None = None,
        clarify_fields: tuple[Literal["time", "interest"], ...] = (),
        available_durations: tuple[int, ...] = (),
    ) -> TourPlanningResponse:
        return TourPlanningResponse(
            contract_version="1.0",
            request_id=request.request_id,
            trace_id=request.trace_id,
            specialist="tour_planner",
            status=status,
            message=message,
            tour=tour,
            clarify_fields=clarify_fields,
            available_durations=available_durations,
        )

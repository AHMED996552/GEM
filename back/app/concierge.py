"""Central Concierge routing for the first history-only path."""
from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Literal

from app.composition import ComposedHistoryAnswer, compose_history_answer
from app.contracts.map_explorer import MapExplorerResult
from app.contracts.retrieval import Environment, EvidenceItem
from app.retrieval import RetrievalEngine
from app.specialists.era_historian import EraHistorian, HistoryRequest
from app.specialists.map_explorer import MapExplorer
from app.specialists.character_guide import CharacterGuide
from app.specialists.tour_planner import (
    AuthoredTour, ConversationMessage, TourPlanner, TourPlanningRequest, TourPlanningResponse,
)
from app.tour_repository import TourRepository


@dataclass(frozen=True)
class SpecialistPlanEntry:
    """One specialist call, safe to expose in the request trace."""

    specialist: Literal["era_historian", "map_explorer", "character_guide", "tour_planner"]
    status: Literal["ok", "not_found"]


@dataclass(frozen=True)
class ConciergeResult:
    """Temporary structured result before answer composition is introduced."""

    intent: Literal["history", "location", "history_and_location", "character_chat", "tour", "unclear"]
    status: Literal["ok", "not_found", "clarify"]
    evidence: tuple[EvidenceItem, ...] = ()
    other_locale: bool = False
    plan: tuple[SpecialistPlanEntry, ...] = ()
    answer: ComposedHistoryAnswer | None = None
    map_result: MapExplorerResult | None = None
    character_result: Any | None = None
    tour_result: TourPlanningResponse | None = None
    # For a tour clarification: what the visitor already gave and what is still missing.
    tour_known_time_minutes: int | None = None
    tour_known_interests: tuple[str, ...] = ()
    tour_missing: tuple[Literal["time", "interest"], ...] = ()


class Concierge:
    """Classify and route without giving specialists access to each other."""

    _HISTORY_TERMS = (
        "history", "era", "artefact", "artifact", "dynasty", "pharaoh", "king", "queen",
        "tell me about", "who was", "when was", "خوفو", "تاريخ", "عصر", "فرعون",
    )

    def __init__(
        self,
        era_historian: EraHistorian,
        map_explorer: MapExplorer | None = None,
        character_guide: CharacterGuide | None = None,
        tours: tuple[AuthoredTour, ...] = (),
        tour_retrieval: RetrievalEngine | None = None,
        tour_repository: TourRepository | None = None,
    ) -> None:
        self._era_historian = era_historian
        self._map_explorer = map_explorer or MapExplorer()
        self._character_guide = character_guide or CharacterGuide()
        self._tours = tours
        self._tour_retrieval = tour_retrieval
        self._tour_repository = tour_repository

    @classmethod
    def _is_history_question(cls, query: str) -> bool:
        normalized = " ".join(query.casefold().split())
        return any(term in normalized for term in cls._HISTORY_TERMS)

    _LOCATION_PREFIXES = (
        "give me directions to ",
        "where can i find ",
        "where do i find ",
        "where exactly is ",
        "how do i get to ",
        "how can i get to ",
        "how do we get to ",
        "how do i find ",
        "what is the way to ",
        "what's the way to ",
        "directions to ",
        "navigate to ",
        "route to ",
        "walk to ",
        "what is close to ",
        "what's close to ",
        "what is next to ",
        "what's next to ",
        "what is near ",
        "what's near ",
        "where are ",
        "where is ",
        "where's ",
    )
    _LOCATION_PREFIXES_AR = (
        "ما القريب من ",
        "ما القريب من ",
        "كيف أصل إلى ",
        "كيف اصل الى ",
        "أين يوجد ",
        "أين توجد ",
        "أين تقع ",
        "أين يقع ",
        "أين مكان ",
        "اين يوجد ",
        "اين توجد ",
        "أين ",
        "اين ",
    )

    @staticmethod
    def _trim_place(value: str) -> str | None:
        """Trim surrounding punctuation without altering the place name itself."""
        return value.strip().rstrip("؟?.!,: ").strip() or None

    @classmethod
    def _location_place_query(cls, query: str) -> str | None:
        """Extract the explicit place phrase from the deterministic location taxonomy."""
        normalized = " ".join(query.strip().split())
        lowered = normalized.casefold()
        for prefix in cls._LOCATION_PREFIXES:
            if lowered.startswith(prefix):
                return cls._trim_place(normalized[len(prefix):])
        for prefix in cls._LOCATION_PREFIXES_AR:
            if normalized.startswith(prefix):
                return cls._trim_place(normalized[len(prefix):])
        return None

    @staticmethod
    def _compound_place_query(query: str) -> str | None:
        """Extract a place from a combined history-and-location question."""
        normalized = " ".join(query.strip().split())
        lowered = normalized.casefold()
        for marker in (" where is ", " and where is "):
            if marker in lowered:
                return normalized[lowered.index(marker) + len(marker):].rstrip("?.! ") or None
        return None

    @staticmethod
    def _tour_criteria(
        query: str,
        *,
        interest_vocabulary: tuple[str, ...] = (),
        visitor_turns: tuple[str, ...] = (),
    ) -> tuple[int | None, tuple[str, ...]]:
        """Extract explicit criteria, including a bare reply matching tour interests."""
        normalized = " ".join(query.casefold().split())
        match = re.search(r"\b(\d+)\s*(minutes?|mins?|hours?|hrs?)\b", normalized)
        if match is None:
            minutes = None
        else:
            minutes = int(match.group(1)) * (60 if match.group(2).startswith(("hour", "hr")) else 1)
        interest_match = re.search(r"(?:interested in|interest(?:ed)? is)\s+(.+?)(?:[?.!]|$)", normalized)
        if interest_match is None:
            interests = ()
        else:
            interests = tuple(
                value.strip() for value in re.split(r",|\band\b", interest_match.group(1)) if value.strip()
            )
        if not interests and interest_vocabulary:
            known = {
                " ".join(value.casefold().replace("_", " ").replace("-", " ").split()): value
                for value in interest_vocabulary
            }
            for turn in reversed(visitor_turns or (query,)):
                candidate = " ".join(turn.casefold().strip().rstrip("?.!؟").split())
                candidate = candidate.removeprefix("i like ").removeprefix("i am interested in ")
                candidate = candidate.removeprefix("i'm interested in ").removeprefix("interested in ")
                candidate = " ".join(candidate.replace("_", " ").replace("-", " ").split())
                if candidate in known:
                    interests = (known[candidate],)
                    break
        return minutes, interests

    async def process_request(
        self,
        query: str,
        *,
        locale: str,
        environment: Environment,
        museum_scope: str = "gem",
        era_id: str | None = None,
        character_id: str | None = None,
        request_id: str = "concierge-routing",
        trace_id: str = "concierge-routing",
        conversation: tuple[ConversationMessage, ...] = (),
    ) -> ConciergeResult:
        """Route only the specialists prescribed by Appendix A.4; they never call one another."""
        if character_id is not None:
            character_result = await self._character_guide.answer(
                query, character_id=character_id, locale=locale, environment=environment
            )
            specialist_status: Literal["ok", "not_found"] = (
                "ok" if character_result.status in ("ok", "out_of_era") else "not_found"
            )
            return ConciergeResult(
                intent="character_chat",
                status="ok" if character_result.status in ("ok", "out_of_era") else "not_found",
                plan=(SpecialistPlanEntry(specialist="character_guide", status=specialist_status),),
                character_result=character_result,
            )

        normalized_query = " ".join(query.casefold().split())
        is_tour_clarification_reply = any(
            message.role == "concierge"
            and "tour" in message.content.casefold()
            and ("interest" in message.content.casefold() or "time" in message.content.casefold())
            for message in conversation
        )
        if "tour" in normalized_query or is_tour_clarification_reply:
            visitor_turns = tuple(
                message.content for message in conversation if message.role == "visitor"
            ) + (query,)
            tours = (
                await self._tour_repository.list_tours(locale=locale, environment=environment)
                if self._tour_repository is not None
                else self._tours
            )
            vocabulary = tuple(dict.fromkeys(
                interest for tour in tours for interest in tour.interests
            ))
            time_minutes, interests = self._tour_criteria(
                " ".join(visitor_turns),
                interest_vocabulary=vocabulary,
                visitor_turns=visitor_turns,
            )
            if time_minutes is None or not interests:
                missing: list[Literal["time", "interest"]] = []
                if time_minutes is None:
                    missing.append("time")
                if not interests:
                    missing.append("interest")
                return ConciergeResult(
                    intent="tour",
                    status="clarify",
                    tour_known_time_minutes=time_minutes,
                    tour_known_interests=interests,
                    tour_missing=tuple(missing),
                )
            tour_result = TourPlanner.plan(
                tours,
                TourPlanningRequest(
                    request_id=request_id,
                    trace_id=trace_id,
                    locale=locale,
                    time_minutes=time_minutes,
                    interests=interests,
                    conversation=conversation + (ConversationMessage("visitor", query),),
                ),
            )
            if self._tour_retrieval is not None:
                location_statuses = (
                    await self._tour_repository.location_statuses(
                        tuple(stop.place_id for stop in tour_result.tour.stops),
                        locale=locale,
                        environment=environment,
                    )
                    if self._tour_repository is not None and tour_result.tour is not None
                    else None
                )
                tour_result = await TourPlanner.enrich_stop_reasons(
                    tour_result,
                    retrieval=self._tour_retrieval,
                    locale=locale,
                    environment=environment,
                    location_statuses=location_statuses,
                )
            plan_status: Literal["ok", "not_found"] = "ok" if tour_result.status == "ok" else "not_found"
            return ConciergeResult(
                intent="tour",
                status="ok" if tour_result.status == "ok" else "not_found",
                plan=(SpecialistPlanEntry(specialist="tour_planner", status=plan_status),),
                tour_result=tour_result,
            )

        place_query = self._location_place_query(query)
        compound_place_query = self._compound_place_query(query)
        if compound_place_query is not None and self._is_history_question(query):
            history_result = await self._era_historian.retrieve_evidence(
                HistoryRequest(
                    query=query,
                    locale=locale,
                    environment=environment,
                    museum_scope=museum_scope,
                    era_id=era_id,
                )
            )
            map_result = await self._map_explorer.find_place(
                compound_place_query, locale=locale, environment=environment
            )
            history_status: Literal["ok", "not_found"] = "ok" if history_result.evidence else "not_found"
            map_status: Literal["ok", "not_found"] = (
                "not_found" if map_result.status == "not_found" else "ok"
            )
            if map_result.status == "ambiguous":
                overall_status: Literal["ok", "not_found", "clarify"] = "clarify"
            elif history_status == "not_found" and map_status == "not_found":
                overall_status = "not_found"
            else:
                overall_status = "ok"
            return ConciergeResult(
                intent="history_and_location",
                status=overall_status,
                evidence=history_result.evidence,
                other_locale=history_result.other_locale,
                plan=(
                    SpecialistPlanEntry(specialist="era_historian", status=history_status),
                    SpecialistPlanEntry(specialist="map_explorer", status=map_status),
                ),
                answer=compose_history_answer(history_result.evidence, locale=locale),
                map_result=map_result,
            )
        if place_query is not None:
            map_result = await self._map_explorer.find_place(
                place_query, locale=locale, environment=environment
            )
            if map_result.status == "ambiguous":
                result_status: Literal["ok", "not_found", "clarify"] = "clarify"
                specialist_status: Literal["ok", "not_found"] = "ok"
            elif map_result.status == "not_found":
                result_status = "not_found"
                specialist_status = "not_found"
            else:
                result_status = "ok"
                specialist_status = "ok"
            return ConciergeResult(
                intent="location",
                status=result_status,
                plan=(SpecialistPlanEntry(specialist="map_explorer", status=specialist_status),),
                map_result=map_result,
            )

        if not self._is_history_question(query):
            return ConciergeResult(intent="unclear", status="clarify")

        result = await self._era_historian.retrieve_evidence(
            HistoryRequest(
                query=query,
                locale=locale,
                environment=environment,
                museum_scope=museum_scope,
                era_id=era_id,
            )
        )
        specialist_status: Literal["ok", "not_found"] = "ok" if result.evidence else "not_found"
        return ConciergeResult(
            intent="history",
            status=specialist_status,
            evidence=result.evidence,
            other_locale=result.other_locale,
            plan=(SpecialistPlanEntry(specialist="era_historian", status=specialist_status),),
            answer=compose_history_answer(result.evidence, locale=locale),
        )

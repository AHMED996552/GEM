"""Public API boundary for Concierge chat requests."""
from collections.abc import AsyncGenerator

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import JSONResponse

from app.concierge import Concierge
from app.config import settings
from app.contracts.chat import ChatRequest, ErrorBody, ErrorResponse
from app.guard import Guard, InputGuardResult
from app.fallback import FallbackHandler
from app.idempotency import IdempotencyState, PostgresIdempotencyStore, StoredResponse
from app.logging import ChatTraceEvent, write_chat_trace
from app.retrieval import RetrievalEngine
from app.rate_limit import SlidingWindowRateLimiter
from app.seed_content import approved_seed_evidence
from app.specialists.era_historian import EraHistorian

router = APIRouter(prefix="/api/v1", tags=["chat"])
rate_limiter = SlidingWindowRateLimiter(limit=settings.chat_rate_limit_per_minute, window_seconds=60)


def get_concierge() -> Concierge:
    """Build the current Concierge adapter from the source-backed starter corpus."""
    return Concierge(EraHistorian(RetrievalEngine(approved_seed_evidence())))


def provider_is_available() -> bool:
    """Provider port seam; a real LLM adapter will own this health check later."""
    return True


async def get_idempotency_store() -> AsyncGenerator[PostgresIdempotencyStore, None]:
    """Use PostgreSQL so idempotency survives workers and process restarts."""
    from app.db import get_db_session

    async for session in get_db_session():
        yield PostgresIdempotencyStore(session, window_seconds=settings.idempotency_window_seconds)


@router.get("/health")
async def chat_health() -> dict[str, str]:
    """Health endpoint placeholder for chat router."""
    return {"status": "ok", "router": "chat"}


def _contract_error(
    request: ChatRequest,
    *,
    code: str,
    message: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=ErrorResponse(
            request_id=request.request_id,
            error=ErrorBody(code=code, message=message),
        ).model_dump(mode="json", exclude_none=True),
    )


def _error_content(request: ChatRequest, *, code: str, message: str) -> dict[str, object]:
    return ErrorResponse(
        request_id=request.request_id,
        error=ErrorBody(code=code, message=message),
    ).model_dump(mode="json", exclude_none=True)


def _rate_limit_key(request: Request) -> str:
    """Use session identity where available; otherwise include the caller's IP."""
    session_id = request.headers.get("x-session-id")
    client_ip = request.client.host if request.client else "unknown"
    return f"session:{session_id}:ip:{client_ip}" if session_id else f"ip:{client_ip}"


def _write_trace(request: ChatRequest, response: StoredResponse) -> None:
    """Write a single privacy-safe event from response metadata, never raw content."""
    payload = response.content
    guard = payload.get("guard") if isinstance(payload.get("guard"), dict) else {}
    trace = payload.get("trace") if isinstance(payload.get("trace"), dict) else {}
    plan = trace.get("plan") if isinstance(trace.get("plan"), list) else []
    error = payload.get("error") if isinstance(payload.get("error"), dict) else {}
    write_chat_trace(
        ChatTraceEvent(
            request_id=str(request.request_id),
            trace_id=str(payload.get("trace_id", request.request_id)),
            message_length=len(request.message),
            plan=tuple(
                {"specialist": str(item.get("specialist")), "status": str(item.get("status"))}
                for item in plan
                if isinstance(item, dict)
            ),
            guard_decision=guard.get("decision") if isinstance(guard, dict) else None,
            guard_reason_code=guard.get("reason_code") if isinstance(guard, dict) else None,
            status=payload.get("status") if isinstance(payload.get("status"), str) else None,
            error_code=error.get("code") if isinstance(error, dict) else None,
        )
    )


def _guard_response(request: ChatRequest, result: InputGuardResult) -> StoredResponse:
    """Build the public no-specialist response for an input Guard decision."""
    return StoredResponse(
        status_code=status.HTTP_200_OK,
        content={
            "contract_version": "1.0",
            "request_id": str(request.request_id),
            "trace_id": str(request.request_id),
            "status": "ok",
            "answer": {"text": result.answer, "locale": request.locale, "translation_status": "original"},
            "citations": [],
            "guard": {"decision": result.decision, "reason_code": result.reason_code},
            "trace": {"plan": []},
            "proposed_actions": [],
        },
    )


def _history_response(request: ChatRequest, result) -> StoredResponse:
    """Serialize the composed history result after its provenance check."""
    assert result.answer is not None
    safety = Guard.check_output_safety(result.answer.text)
    if safety.decision == "block":
        return _blocked_output_response(request, safety.reason_code)
    return StoredResponse(
        status_code=status.HTTP_200_OK,
        content={
            "contract_version": "1.0",
            "request_id": str(request.request_id),
            "trace_id": str(request.request_id),
            "status": "ok",
            "answer": {
                "text": result.answer.text,
                "locale": request.locale,
                "translation_status": result.answer.translation_status,
            },
            "citations": [
                {
                    "citation_id": citation.citation_id,
                    "title": citation.title,
                    "source_url": citation.source_url,
                    "locale": citation.locale,
                }
                for citation in result.answer.citations
            ],
            "guard": {
                "decision": result.answer.decision,
                "reason_code": result.answer.reason_code,
            },
            "trace": {
                "plan": [
                    {"specialist": entry.specialist, "status": entry.status} for entry in result.plan
                ]
            },
            "proposed_actions": [],
        },
    )


def _blocked_output_response(request: ChatRequest, reason_code: str) -> StoredResponse:
    """Return a fixed refusal instead of a failed output candidate."""
    return StoredResponse(
        status_code=status.HTTP_200_OK,
        content={
            "contract_version": "1.0",
            "request_id": str(request.request_id),
            "trace_id": str(request.request_id),
            "status": "ok",
            "answer": {
                "text": "I can’t help with that request.",
                "locale": request.locale,
                "translation_status": "original",
            },
            "citations": [],
            "guard": {"decision": "block", "reason_code": reason_code},
            "trace": {"plan": []},
            "proposed_actions": [],
        },
    )


def _degraded_history_response(request: ChatRequest, result) -> StoredResponse | None:
    """Serialize approved static history evidence with the required limitation notice."""
    if result.intent != "history" or result.answer is None or result.answer.decision != "allow":
        return None
    citations = [
        {
            "citation_id": citation.citation_id,
            "title": citation.title,
            "source_url": citation.source_url,
            "locale": citation.locale,
        }
        for citation in result.answer.citations
    ]
    return StoredResponse(
        status_code=status.HTTP_200_OK,
        content={
            "contract_version": "1.0",
            "request_id": str(request.request_id),
            "trace_id": str(request.request_id),
            "status": "degraded",
            "answer": {
                "text": f"{result.answer.text}\n\nThe Concierge is temporarily limited. Please try again.",
                "locale": request.locale,
                "translation_status": result.answer.translation_status,
            },
            "citations": citations,
            "guard": {"decision": "allow", "reason_code": "supported"},
            "trace": {"plan": [{"specialist": entry.specialist, "status": entry.status} for entry in result.plan]},
            "proposed_actions": [{"type": "retry"}],
        },
    )


def _location_response(request: ChatRequest, result) -> StoredResponse:
    """Serialize deterministic Map Explorer data without adding inferred location facts."""
    assert result.map_result is not None
    map_result = result.map_result
    if result.status == "clarify":
        choices = ", ".join(candidate.name for candidate in map_result.candidates)
        text = f"Please choose between: {choices}."
        decision, reason_code, citations = "clarify", "ambiguous_place", []
    elif result.status == "not_found":
        text = "The requested place is not available in approved content."
        decision, reason_code, citations = "qualify", "not_supported", []
    else:
        assert map_result.place is not None
        place = map_result.place
        if place.location_status == "unavailable":
            text = f"The location of {place.name} is not available in approved content."
            decision, reason_code = "qualify", "not_supported"
        else:
            nearby_names = ", ".join(nearby.name for nearby in map_result.nearby)
            text = f"{place.name} is located at {place.location}."
            if nearby_names:
                text += f" Nearby approved places: {nearby_names}."
            decision, reason_code = "allow", "supported"
        citations = [
            {
                "citation_id": "c1",
                "title": map_result.source_title,
                "source_url": map_result.source_url,
                "locale": map_result.source_locale,
            }
        ] if map_result.source_ids and map_result.source_title and map_result.source_url and map_result.source_locale else []

    safety = Guard.check_output_safety(text)
    if safety.decision == "block":
        return _blocked_output_response(request, safety.reason_code)
    return StoredResponse(
        status_code=status.HTTP_200_OK,
        content={
            "contract_version": "1.0",
            "request_id": str(request.request_id),
            "trace_id": str(request.request_id),
            "status": "ok",
            "answer": {"text": text, "locale": request.locale, "translation_status": "original"},
            "citations": citations,
            "guard": {"decision": decision, "reason_code": reason_code},
            "trace": {"plan": [{"specialist": entry.specialist, "status": entry.status} for entry in result.plan]},
            "proposed_actions": [],
        },
    )


def _compound_response(request: ChatRequest, result) -> StoredResponse:
    """Combine already-checked historical claims with deterministic place data."""
    assert result.answer is not None
    assert result.map_result is not None
    history = result.answer
    map_result = result.map_result
    citations = [
        {
            "citation_id": citation.citation_id,
            "title": citation.title,
            "source_url": citation.source_url,
            "locale": citation.locale,
        }
        for citation in history.citations
    ]
    if result.status == "clarify":
        choices = ", ".join(candidate.name for candidate in map_result.candidates)
        text = f"{history.text}\n\nPlease choose between: {choices}."
        decision, reason_code = "clarify", "ambiguous_place"
    elif map_result.place is None or map_result.place.location_status == "unavailable":
        location_text = "The requested location is not available in approved content."
        text = f"{history.text}\n\n{location_text}"
        decision = "qualify"
        reason_code = "not_supported"
    else:
        nearby_names = ", ".join(nearby.name for nearby in map_result.nearby)
        location_text = f"{map_result.place.name} is located at {map_result.place.location}."
        if nearby_names:
            location_text += f" Nearby approved places: {nearby_names}."
        text = f"{history.text}\n\n{location_text}"
        if map_result.source_ids and map_result.source_title and map_result.source_url and map_result.source_locale:
            citations.append(
                {
                    "citation_id": f"c{len(citations) + 1}",
                    "title": map_result.source_title,
                    "source_url": map_result.source_url,
                    "locale": map_result.source_locale,
                }
            )
        decision = "allow" if history.decision == "allow" else "qualify"
        reason_code = "supported" if decision == "allow" else "not_supported"

    safety = Guard.check_output_safety(text)
    if safety.decision == "block":
        return _blocked_output_response(request, safety.reason_code)
    return StoredResponse(
        status_code=status.HTTP_200_OK,
        content={
            "contract_version": "1.0",
            "request_id": str(request.request_id),
            "trace_id": str(request.request_id),
            "status": "ok",
            "answer": {
                "text": text,
                "locale": request.locale,
                "translation_status": history.translation_status,
            },
            "citations": citations,
            "guard": {"decision": decision, "reason_code": reason_code},
            "trace": {"plan": [{"specialist": entry.specialist, "status": entry.status} for entry in result.plan]},
            "proposed_actions": [],
        },
    )


def _tour_response(request: ChatRequest, result) -> StoredResponse:
    """Expose an authored itinerary without inventing the not-yet-built stop reasons."""
    if result.status == "clarify":
        text = "Please tell me how much time you have and what interests you for a tour."
        decision, reason_code, tour, response_status = "clarify", "needs_clarification", None, "ok"
    else:
        assert result.tour_result is not None
        planner_result = result.tour_result
        if planner_result.status == "not_found":
            durations = ", ".join(str(duration) for duration in planner_result.available_durations)
            text = planner_result.message + (f" Available durations: {durations} minutes." if durations else "")
            decision, reason_code, tour, response_status = "qualify", "not_supported", None, "ok"
        else:
            assert planner_result.tour is not None
            tour = {
                "tour_id": planner_result.tour.tour_id,
                "name": planner_result.tour.name,
                "stops": [
                    {"order": stop.order, "place_id": stop.place_id, "name": stop.name, "reason": None}
                    for stop in planner_result.tour.stops
                ],
            }
            text = (
                f"Here is the {planner_result.tour.name} tour. "
                "Approved descriptions for these stops are not available yet."
            )
            decision, reason_code, response_status = "qualify", "not_supported", "partial"

    return StoredResponse(
        status_code=status.HTTP_200_OK,
        content={
            "contract_version": "1.0",
            "request_id": str(request.request_id),
            "trace_id": str(request.request_id),
            "status": response_status,
            "answer": {"text": text, "locale": request.locale, "translation_status": "original"},
            "citations": [],
            "guard": {"decision": decision, "reason_code": reason_code},
            "trace": {"plan": [{"specialist": entry.specialist, "status": entry.status} for entry in result.plan]},
            "proposed_actions": [],
            "tour": tour,
        },
    )


@router.post("/chat", response_model=None)
async def post_chat(
    request: ChatRequest,
    raw_request: Request,
    concierge: Concierge = Depends(get_concierge),
    idempotency_store: PostgresIdempotencyStore = Depends(get_idempotency_store),
) -> JSONResponse:
    """Validate the public contract before later Concierge stages are added."""
    if not request.message.strip():
        return _contract_error(
            request,
            code="invalid_input",
            message="Message must not be empty.",
        )
    if len(request.message) > settings.max_chat_message_length:
        return _contract_error(
            request,
            code="message_too_long",
            message="Message exceeds the configured maximum length.",
        )
    retry_after = rate_limiter.check(_rate_limit_key(raw_request))
    if retry_after is not None:
        response = StoredResponse(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            content=ErrorResponse(
                request_id=request.request_id,
                error=ErrorBody(
                    code="rate_limited",
                    message="Too many requests. Try again later.",
                    retry_after_seconds=retry_after,
                ),
            ).model_dump(mode="json", exclude_none=True),
        )
        _write_trace(request, response)
        return JSONResponse(status_code=response.status_code, content=response.content)

    state, stored = await idempotency_store.reserve(request.request_id, request.message)
    if state is IdempotencyState.IN_PROGRESS:
        response = StoredResponse(
            status_code=status.HTTP_409_CONFLICT,
            content=_error_content(
                request,
                code="duplicate_in_progress",
                message="This request is already being processed.",
            ),
        )
        _write_trace(request, response)
        return JSONResponse(status_code=response.status_code, content=response.content)
    if state is IdempotencyState.REUSED:
        response = StoredResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=_error_content(
                request, code="request_id_reused", message="This request ID was already used with a different message."
            ),
        )
        _write_trace(request, response)
        return JSONResponse(status_code=response.status_code, content=response.content)
    if state is IdempotencyState.COMPLETED:
        assert stored is not None
        _write_trace(request, stored)
        return JSONResponse(status_code=stored.status_code, content=stored.content)

    guard_result = Guard.check_input(request.message, locale=request.locale)
    if guard_result.decision != "allow":
        response = _guard_response(request, guard_result)
        await idempotency_store.complete(request.request_id, response)
        _write_trace(request, response)
        return JSONResponse(status_code=response.status_code, content=response.content)

    environment = settings.content_environment if settings.content_environment == "demo" else "public"
    if not provider_is_available():
        fallback = await FallbackHandler(concierge).history_fallback(
            request.message, locale=request.locale, environment=environment
        )
        response = _degraded_history_response(request, fallback)
        if response is None:
            response = StoredResponse(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                content=_error_content(
                    request,
                    code="service_unavailable",
                    message="The Concierge is temporarily unavailable. Try again later.",
                ),
            )
        await idempotency_store.complete(request.request_id, response)
        _write_trace(request, response)
        return JSONResponse(status_code=response.status_code, content=response.content)
    result = await concierge.process_request(
        request.message,
        locale=request.locale,
        environment=environment,
    )
    if result.intent == "history":
        response = _history_response(request, result)
    elif result.intent == "location":
        response = _location_response(request, result)
    elif result.intent == "history_and_location":
        response = _compound_response(request, result)
    elif result.intent == "tour":
        response = _tour_response(request, result)
    else:
        response = _guard_response(
            request,
            InputGuardResult(
                decision="redirect",
                reason_code="out_of_scope",
                answer="I can help with GEM history and museum topics.",
            ),
        )
    await idempotency_store.complete(request.request_id, response)
    _write_trace(request, response)
    return JSONResponse(status_code=response.status_code, content=response.content)

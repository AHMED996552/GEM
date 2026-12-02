# UC-05 Implementation Status
(conierage)
## Scope

This report records the current implementation status of **UC-05 — Ask the Concierge a grounded question**. It distinguishes implemented behavior from temporary adapters and work that remains before production readiness.

## UC-05 Requirement and Scenario Status

| Requirement or scenario | Status | Current implementation |
|:--|:--|:--|
| `POST /api/v1/chat` contract | Done | Request validation and documented public error envelopes are implemented. |
| Empty message / unsupported locale | Done | Returns `422 invalid_input`. |
| Maximum message length | Done | Configurable, initially 1,000 characters; returns `422 message_too_long`. |
| Rate limit: 20 requests/minute | Partial | Implemented by an in-memory sliding-window limiter; it is not shared across app instances. |
| Duplicate request while in progress | Done in adapter | Returns `409 duplicate_in_progress`; PostgreSQL adapter is implemented but not verified against a live database. |
| Duplicate completed request | Done in adapter | Replays the cached first response during the 10-minute window. |
| Request ID reused with another message | Done in adapter | Returns `422 request_id_reused`. |
| Grounded history answer and citation | Done for starter corpus | Era Historian returns exact approved evidence; composition and provenance checks produce citations. |
| No approved source | Done | Guard returns `qualify`; no invented fact or citation is returned. |
| Public/demo visibility matrix | Done | Retrieval filters all six approval statuses in both environments; all 12 combinations are unit-tested. |
| Out-of-scope redirects | Done | Tickets, payments, directions and unrelated football requests are redirected before specialists run. |
| Prompt-injection protection | Done | English, Arabic and mixed-language examples are blocked before specialists run. |
| Unsafe generated candidate answer | Done | Output safety check blocks the candidate and displays a fixed refusal only. |
| Arabic answer from English-only approved content | Partial | Translation label and original-source citation are implemented only for the narrow starter translation mapping. |
| Original-language Arabic answer | Done for starter corpus | Returns `translation_status: original`. |
| Provider outage fallback | Partial | Static approved history fallback and retry action exist behind an injectable availability seam; no real provider is connected. |
| Structured logging and traces | Partial | Sanitized application log event exists; retention, secure sink and monitoring operations are not implemented. |
| Keyboard-only chat UI | Implemented, unverified | Semantic controls and visible focus styling are implemented; browser/a11y tests could not run because Node/npm is unavailable. |

## Concierge Routing — Appendix A.4

| Intent | Required specialist(s) | Status |
|:--|:--|:--|
| History, era and artefact facts | Era Historian | Done |
| Place location and nearby places | Map Explorer | Done |
| History and location together | Era Historian and Map Explorer | Done |
| Selected character | Character Guide | Routing done only; API response and character behavior are not implemented. |
| Tour request with explicit time and interest | Tour Planner | Routing and partial API response are done. |
| Missing tour time or interest | None | Done: Guard-equivalent clarify response with no specialist call. |
| Out of scope | None | Done: input Guard redirects. |
| Injection or unsafe input | None | Done: input Guard blocks. |

## Added Backend Files

| File | Purpose |
|:--|:--|
| `back/app/composition.py` | Builds evidence-only history claims and citations. |
| `back/app/idempotency.py` | In-memory test adapter and PostgreSQL idempotency adapter. |
| `back/app/rate_limit.py` | In-memory sliding-window rate limiter. |
| `back/app/seed_content.py` | Temporary bilingual approved Khufu starter corpus. |
| `back/app/translation.py` | Temporary narrow English/Arabic translation mapping. |
| `back/app/contracts/chat.py` | Public chat request and error DTOs. |
| `back/app/contracts/retrieval.py` | Approved-content evidence DTOs. |
| `back/app/contracts/map_explorer.py` | Approved-place and Map Explorer DTOs. |

## Changed Backend Files

| File | Change |
|:--|:--|
| `back/app/api/chat.py` | Chat validation, limits, Guard, routing, history/location/compound/tour responses, fallback, trace logging and PostgreSQL idempotency dependency. |
| `back/app/concierge.py` | Routing for Era Historian, Map Explorer, compound questions, Character Guide and Tour Planner. |
| `back/app/guard.py` | Input safety, provenance and output safety checks. |
| `back/app/retrieval.py` | In-memory approved-evidence retrieval and filtering. |
| `back/app/specialists/era_historian.py` | Era Historian evidence-retrieval boundary. |
| `back/app/specialists/map_explorer.py` | Approved place, location and nearby-place lookup. |
| `back/app/fallback.py` | Static approved-content fallback. |
| `back/app/logging.py` | Privacy-safe structured trace events. |
| `back/app/config.py` | UC-05 configuration values. |
| `back/app/main.py` | Chat request-validation error envelope. |
| `back/pyproject.toml`, `back/uv.lock` | Adds `greenlet` required by SQLAlchemy async sessions. |
| `back/tests/conftest.py` | Injects in-memory idempotency during isolated tests. |

## Added Backend Tests

| Test file | Coverage |
|:--|:--|
| `back/tests/test_chat_contract.py` | Request validation and public errors. |
| `back/tests/test_idempotency.py` | In-memory idempotency rules. |
| `back/tests/test_postgres_idempotency.py` | PostgreSQL adapter SQL contract through mocks. |
| `back/tests/test_rate_limit.py` | Rate-limit behavior. |
| `back/tests/test_guard_input.py` | Injection and redirect behavior. |
| `back/tests/test_guard_output.py` | Unsafe candidate answer blocking. |
| `back/tests/test_era_historian_retrieval.py` | Visibility, locale, scope and era filtering. |
| `back/tests/test_concierge_history.py` | Current Concierge routes. |
| `back/tests/test_provenance_composition.py` | Claim/evidence/citation provenance. |
| `back/tests/test_map_explorer.py` | Place lookup, ambiguity and no-guessing rules. |
| `back/tests/test_chat_guard_api.py` | Guard behavior at API boundary. |
| `back/tests/test_chat_history_api.py` | History, location, compound, fallback and tour API responses. |
| `back/tests/test_chat_logging.py` | Sensitive data exclusion from traces. |

## Frontend Changes

| File | Change |
|:--|:--|
| `front/src/api/client.ts` | Added HTTP `POST` support. |
| `front/src/app/App.tsx` | Replaced skeleton with chat screen. |
| `front/src/features/chat/index.ts` | Chat form, sending/retry states, citations and Guard/degraded/translation display. |
| `front/src/app/app.css` | Responsive chat styling and visible keyboard focus. |

## Uncompleted Work

### Backend

| Missing item | Current gap |
|:--|:--|
| Real LLM provider | `back/app/llm.py` remains a placeholder; there is no provider call or actual outage detection. |
| PostgreSQL content retrieval | `RetrievalEngine` reads temporary in-memory evidence, not `approved_content` and `content_chunks`. |
| PostgreSQL places and tours | Map Explorer and Tour Planner receive injected data rather than repository/database records. |
| Live PostgreSQL idempotency verification | PostgreSQL adapter is tested with mocks, not against a live database. |
| Shared rate limit | Limiter remains process-local in memory. |
| General translation provider | Only narrow Khufu starter mappings exist. |
| Character API response | Character routing exists, but Character Guide and `character` response serialization are unfinished. |
| Character era enforcement | In-era/out-of-era Character Guide behavior is unfinished. |
| Grounded tour stop reasons | Tours expose stops with `reason: null`; evidence-backed reasons and citations are unfinished. |
| Logging operations | No 30-day retention, protected sink or monitoring backend is implemented. |
| Conversation context | `conversation_id` is accepted but not implemented. |
| Distinct trace IDs | Current `trace_id` mirrors `request_id`. |

### Frontend

| Missing item | Current gap |
|:--|:--|
| Frontend build/test verification | Node/npm is unavailable in the execution environment. |
| Automated accessibility checks | No frontend test runner or a11y tool is configured. |
| Tour rendering | API response can contain `tour`, but the chat UI does not display tour stops. |
| Character rendering | Awaiting Character API response implementation. |
| Session/request persistence | Browser generates a new request ID per send and does not persist a session identity. |

## Verification

The backend was verified with:

```sh
DEBUG=false uv run pytest
```

Result at the time of this report: **85 tests passed**.

## Existing Unrelated Working-Tree Change

`back/.env.example` was already deleted before this implementation work and was not modified by the UC-05 work.

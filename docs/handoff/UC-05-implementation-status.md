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
| Rate limit: 20 requests/minute | Implemented, live DB unverified | PostgreSQL sliding-window limiter serializes each hashed visitor key across app instances; apply the new `chat_rate_limit_events` table from the database schema before enabling it. |
| Duplicate request while in progress | Done in adapter | Returns `409 duplicate_in_progress`; PostgreSQL adapter is implemented but not verified against a live database. |
| Duplicate completed request | Done in adapter | Replays the cached first response during the 10-minute window. |
| Request ID reused with another message | Done in adapter | Returns `422 request_id_reused`. |
| Grounded history answer and citation | Done for starter corpus | Era Historian returns exact approved evidence; composition and provenance checks produce citations. |
| No approved source | Done | Guard returns `qualify`; no invented fact or citation is returned. |
| Public/demo visibility matrix | Done | Retrieval filters all six approval statuses in both environments; all 12 combinations are unit-tested. |
| Out-of-scope redirects | Done | Tickets, payments, directions and unrelated football requests are redirected before specialists run. |
| Prompt-injection protection | Done | English, Arabic and mixed-language examples are blocked before specialists run. |
| Unsafe generated candidate answer | Done | Output safety check blocks the candidate and displays a fixed refusal only. |
| Arabic answer from English-only approved content | Partial | The app keeps narrow deterministic starter translations and can request an Arabic translation of approved English excerpts from the configured LLM when `LLM_TRANSLATION_ENABLED=true`. Translations retain the English citation, machine-translation label, provenance check and output-safety check. |
| Original-language Arabic answer | Done for starter corpus | Returns `translation_status: original`. |
| Provider outage fallback | Partial | Static approved history fallback and retry action exist behind an injectable availability seam; no real provider is connected. |
| Structured logging and traces | Partial | Sanitized application log event includes a server-generated `trace_id` distinct from `request_id`; retention, secure sink and monitoring operations are not implemented. |
| Keyboard-only chat UI | Implemented, unverified | Semantic controls and visible focus styling are implemented; browser/a11y tests could not run because Node/npm is unavailable. |

## Concierge Routing — Appendix A.4

| Intent | Required specialist(s) | Status |
|:--|:--|:--|
| History, era and artefact facts | Era Historian | Done |
| Place location and nearby places | Map Explorer | Done |
| History and location together | Era Historian and Map Explorer | Done |
| Selected character | Character Guide | Khufu, Ahmose I, and Cleopatra VII have in-era grounded and modern out-of-era paths. |
| Tour request with explicit time and interest | Tour Planner | Routing, grounded stop-reason lookup, citations, and `allow` when every stop is supported are done. Partial responses remain for missing stop evidence. |
| Missing tour time or interest | None | Done: Guard-equivalent clarify response with no specialist call. |
| Out of scope | None | Done: input Guard redirects. |
| Injection or unsafe input | None | Done: input Guard blocks. |

## Added Backend Files

| File | Purpose |
|:--|:--|
| `back/app/composition.py` | Builds evidence-only history claims and citations, including Guard-checked LLM translation of approved English excerpts into Arabic. |
| `back/app/idempotency.py` | In-memory test adapter and PostgreSQL idempotency adapter. |
| `back/app/rate_limit.py` | PostgreSQL-backed shared sliding-window limiter plus an in-memory test adapter. |
| `back/app/seed_content.py` | Temporary bilingual approved Khufu starter corpus. |
| `back/app/translation.py` | Temporary narrow English/Arabic translation mapping. |
| `back/app/contracts/chat.py` | Public chat request and error DTOs. |
| `back/app/contracts/retrieval.py` | Approved-content evidence DTOs. |
| `back/app/contracts/map_explorer.py` | Approved-place and Map Explorer DTOs. |

## Changed Backend Files

| File | Change |
|:--|:--|
| `back/app/api/chat.py` | Chat validation, PostgreSQL-backed limits, Guard, routing, history/location/compound/tour responses, fallback, distinct server-generated trace IDs in responses/logs and PostgreSQL idempotency dependency. Tour responses now expose approved reasons and citations. |
| `back/app/concierge.py` | Routing for Era Historian, Map Explorer, compound questions, Character Guide and Tour Planner, including approved evidence lookup for selected tour stops. |
| `back/app/guard.py` | Input safety, provenance and output safety checks. |
| `back/app/retrieval.py` | In-memory seed and PostgreSQL approved-evidence retrieval adapters. PostgreSQL era filtering now accepts Concierge era slugs and UUIDs, and returns the era slug in retrieved evidence. |
| `back/app/specialists/era_historian.py` | Era Historian evidence-retrieval boundary. |
| `back/app/specialists/map_explorer.py` | Approved place, location and nearby-place lookup. |
| `back/app/specialists/character_guide.py` | Approved, era-scoped evidence retrieval plus modern and explicit CE-year out-of-era detection for Khufu, Ahmose I, and Cleopatra VII. |
| `back/app/fallback.py` | Static approved-content fallback. |
| `back/app/logging.py` | Privacy-safe structured trace events. |
| `back/app/config.py` | UC-05 configuration values, including a separate opt-in LLM translation switch. |
| `back/app/main.py` | Chat request-validation error envelope with a distinct trace ID and privacy-safe validation trace event. |
| `back/pyproject.toml`, `back/uv.lock` | Adds `greenlet` required by SQLAlchemy async sessions. |
| `back/tests/conftest.py` | Injects in-memory idempotency and rate-limit adapters during isolated tests. |
| `docs/database/data_base.sql` | Adds the hashed visitor rate-limit event table and cleanup indexes. |

## Added Backend Tests

| Test file | Coverage |
|:--|:--|
| `back/tests/test_chat_contract.py` | Request validation and public errors. |
| `back/tests/test_idempotency.py` | In-memory idempotency rules. |
| `back/tests/test_postgres_idempotency.py` | PostgreSQL adapter SQL contract through mocks. |
| `back/tests/test_postgres_retrieval.py` | PostgreSQL retrieval query mapping and locale fallback through a fake async session. |
| `back/tests/test_rate_limit.py` | Rate-limit behavior. |
| `back/tests/test_guard_input.py` | Injection and redirect behavior. |
| `back/tests/test_guard_output.py` | Unsafe candidate answer blocking. |
| `back/tests/test_era_historian_retrieval.py` | Visibility, locale, scope and era filtering. |
| `back/tests/test_concierge_history.py` | Current Concierge routes. |
| `back/tests/test_provenance_composition.py` | Claim/evidence/citation provenance. |
| `back/tests/test_map_explorer.py` | Place lookup, ambiguity and no-guessing rules. |
| `back/tests/test_character_guide.py` | In-era evidence and out-of-era handling for Khufu, Ahmose I, and Cleopatra VII. |
| `back/tests/test_chat_guard_api.py` | Guard behavior at API boundary. |
| `back/tests/test_chat_history_api.py` | History, location, compound, fallback and tour API responses. |
| `back/tests/test_chat_logging.py` | Sensitive data exclusion from traces. |
| `back/tests/test_llm_composition.py` | Evidence-bound provider composition and Arabic translation validation, provenance, labels and citations. |

## Frontend Changes

| File | Change |
|:--|:--|
| `front/src/api/client.ts` | Added HTTP `POST` support and per-request custom headers. |
| `front/src/app/App.tsx` | Replaced skeleton with chat screen. |
| `front/src/features/chat/index.ts` | Chat form, optional Character Guide selector, sending/retry states, citations, structured character/tour rendering, and Guard/degraded/translation display. |
| `front/src/app/app.css` | Responsive chat styling and visible keyboard focus. |

## Uncompleted Work

### Backend

| Missing item | Current gap |
|:--|:--|
| Provider health and operational fallback | SovereignEG generation and translation are configuration-gated. Timeout and provider failures use deterministic approved content where available, with a limitation, retry action and sanitized logs. No remote health probe or monitoring backend exists. |
| PostgreSQL verification | Pending database-owner follow-up: this workspace has no reachable PostgreSQL instance. Apply the updated schema, verify retrieval for both an era slug (for example, `old-kingdom`) and its UUID, then verify rate-limit behavior across two app instances. The retrieval adapter is covered by mocks; live PostgreSQL behavior is unverified. Development defaults to the approved seed adapter. |
| Vector search | PostgreSQL adapter uses lexical matching; embedding generation and vector similarity search are not wired. The schema still marks the 1024-dimensional vector column as a placeholder pending selection of an Arabic/English embedding model. |
| PostgreSQL places and tours | Map Explorer and Tour Planner receive injected data rather than repository/database records. |
| Live PostgreSQL idempotency verification | PostgreSQL adapter is tested with mocks, not against a live database. |
| General translation provider | Provider-backed Arabic translation is opt-in through `LLM_TRANSLATION_ENABLED`, separate from general answer generation; broader language coverage and dedicated translation quality review are not implemented. |
| General character era enforcement | Modern markers and explicit CE/unmarked four-digit years are detected; BCE years are exempted from the modern-year rule. This remains a starter taxonomy, not a comprehensive temporal classifier. |
| Tour content source | The lookup is still the temporary in-memory approved-evidence adapter; authored tours are not yet stored or retrieved from PostgreSQL. |
| Logging operations | No 30-day retention, protected sink or monitoring backend is implemented. |
| Conversation context | `conversation_id` is accepted but not implemented. |

### Frontend

| Missing item | Current gap |
|:--|:--|
| Frontend build/test verification | Node/npm is unavailable in the execution environment. |
| Automated accessibility checks | No frontend test runner or a11y tool is configured. |
| Tour rendering | The chat UI renders the selected tour name, authored stop order, and approved stop reasons when supplied. |
| Character rendering | The chat UI visibly renders the API-provided role-play label and era for Khufu, Ahmose I, and Cleopatra VII. |
| Request persistence | Browser generates a new request ID per send; it now persists a browser session ID for the visitor-key rate limit, but does not retain chat history. |

## Verification

The backend was verified with:

```sh
DEBUG=true uv run pytest
```

Most recent full-suite run: **122 tests passed**. PostgreSQL retrieval adapter tests use a fake async session. Live PostgreSQL verification is pending the database owner; they should exercise both era-slug and era-UUID filters.

## Existing Unrelated Working-Tree Change

`back/.env.example` was already deleted before this implementation work and was not modified by the UC-05 work.

# UC-08 Tour Planner Handoff

## Scope

This report covers **UC-08 — Get a self-guided tour suggestion** only. It records the state visible on 2 December 2026 and distinguishes working code from remaining integration work.

## Requirement-by-requirement status

| UC-08 requirement / behavior | Status | What is present | What is missing |
|:--|:--|:--|:--|
| REQ8: Concierge routes a tour request only to Tour Planner | Partial | `Concierge` detects English messages containing `tour`, extracts explicit time/interests from visitor turns, and calls `TourPlanner`; Planner does not call another specialist. Chat forwards supplied conversation context and real request/trace IDs. | The API does not load account-owned saved turns because it has no authenticated account identity. The client must supply prior context; extraction remains English-only and narrow. |
| REQ12: select authored tour by time and interest | Done | Filters to tours fitting time and sharing an interest. Concierge loads authored tours through a repository in PostgreSQL mode. | The production query needs verification against a live schema/seed. |
| REQ12: deterministic tie-breaking | Done | Highest interest-match count, then longest fitting duration, then lexicographically lowest `tour_id`. | Nothing at the pure-selection layer. |
| REQ12/REQ19: no invented/reordered stops | Done | Planner copies only selected authored stops, preserving order; the PostgreSQL repository orders by `tour_stops.stop_order`. | Live database verification remains. |
| REQ12: missing time or interest | Partial | Planner contract returns `clarify`; chat response asks for both items. Follow-up replies can provide an explicit time or a bare interest matching the authored tour vocabulary. | Context is not loaded from saved account conversations by the server; supported interest parsing is English-only. |
| REQ12: no tour fits available time | Done at Planner unit level / partial API | Planner returns `not_found` and distinct authored durations; chat serializes them. | No database source; mismatching interests are not separately documented/tested at chat API level. |
| REQ12/REQ19: approved grounded reason and evidence per stop | Partial | Planner retrieves approved content explicitly by authored `place_id`, adds reason/evidence, and chat exposes evidence/citations. | Live PostgreSQL behavior needs integration testing; formal Planner response JSON is still incomplete. |
| REQ4/REQ12: unavailable location note | Partial | Repository exposes approved/unavailable location status; chat adds a per-stop `location_note` and visitor message when unavailable. | Live PostgreSQL behavior needs integration testing; a location coordinate/detail is deliberately not exposed here. |
| REQ18: pass generated answer through Guard | Partial | Tour text passes output safety and each stop reason/evidence pair passes `Guard.check_provenance`; unsupported reasons/evidence are removed and qualified. | Decision mapping still occurs at the chat boundary rather than a dedicated Guard response object. |
| REQ19: factual claims directly supported by approved source | Not started for tours | None. | No grounded claims/citations/provenance validation for tour text. |
| Section 10.2 Planner JSON contract | Partial | Request/response serializers emit version, IDs, locale, deadline, specialist, `data`, per-stop evidence, citations, provenance and error fields. | The service boundary does not yet expose the Planner contract independently, and approval-status wording needs live-data confirmation. |
| Section 10.4 `GET /api/v1/tours` | Done (adapter/live-schema verification pending) | `GET /api/v1/tours?locale=en|ar` returns authored tours, durations, interests and ordered stops; PostgreSQL repository reads the authored schema. | Validate against a seeded live PostgreSQL database. |
| Section 10.5 chat `tour` extension | Partial | `POST /api/v1/chat` emits `tour_id`, name and ordered stops. | Stops lack evidence/citations and real reasons; UI does not render tour stops. |

## Files added or changed for UC-08

| Folder | File | Status | UC-08 work in it |
|:--|:--|:--|:--|
| `back/app/specialists/` | `tour_planner.py` | Completed unit layer | Added authored-tour/stop models, Concierge context model, Planner request/response models, deterministic selection, clarification, no-fit durations, and ordered tour payload. |
| `back/tests/` | `test_tour_planner.py` | Completed unit coverage | Tests selection ranking, no-fit/mismatch exclusion, stop order, negative time, supplied context, clarification, durations, and Planner contract payload. |
| `back/notebooks/` | `tour_planner_testing.ipynb` | Completed test aid | Manual notebook examples for successful planning, ranking, clarification, no-fit and Concierge context. |
| `back/app/` | `concierge.py` | Partial integration | Adds detection and routing for tour queries; injects the current tour list into Planner. It does not forward real chat history, request IDs or trace IDs. |
| `back/app/` | `tour_repository.py` | Completed repository boundary | Added in-memory test adapter and PostgreSQL reader for `tours`, translations, interests and ordered stops. |
| `back/app/contracts/` | `chat.py` | Partial conversation context | Added optional, bounded prior conversation messages for visitor, Concierge, and specialist roles. |
| `back/app/` | `retrieval.py`, `contracts/retrieval.py` | Completed place-bound retrieval boundary | Added `retrieve_for_place()` and optional evidence `place_id`, including a direct `approved_content.ref_place_id` PostgreSQL query. |
| `back/app/api/` | `chat.py` | Partial integration | Serializes per-stop reason/evidence, unavailable-description/location notes, citations, and applies output safety to tour text. |
| `back/app/api/` | `tours.py` | Completed endpoint | Added `GET /api/v1/tours` and repository dependency; retained a health endpoint at `/api/v1/tours/health`. |
| `back/tests/` | `test_tour_repository.py` | Completed repository/API coverage | Tests endpoint serialization, locale validation and ordered PostgreSQL-row conversion. |
| `back/tests/` | `test_tour_stop_enrichment.py` | Completed response coverage | Tests per-stop missing-description and unavailable-location notes. |
| `front/src/features/chat/` | `index.ts` | Partial | Sends the last 20 visitor/Concierge turns as `conversation_context`; renders stop reasons, unavailable-description/location notes, and evidence IDs/locales. Citation source links remain in the shared Sources list. |
| `docs/use-cases/` | `UC-08-get-a-self-guided-tour-suggestion.md` | Source specification | Contains the user-added note that Planner should receive previous chat/agent context. It is not an implementation change. |

## Folder handoff

### `back/app/specialists/`

- Completed: deterministic, side-effect-free Planner in `tour_planner.py`.
- Completed: approved stop evidence is retrieved by place ID and preserves authored order.
- Do next: add a distinct Guard provenance decision for the assembled tour claims and verify database integration.

### `back/app/`

- Completed: Concierge invokes Planner without specialist-to-specialist calls and loads authored tours from the repository when configured.
- Do next: load conversation messages by `conversation_id`; extract current and prior criteria; provide real request/trace IDs and deadline; pass assembled evidence through the Guard provenance decision.

### `back/app/api/`

- Completed: chat has a partial tour serializer; the tours API exposes authored tours.
- Do next: replace manual tour decision mapping with a complete Guard provenance decision; serialize the documented Planner response shape exactly.

### `back/tests/`

- Completed: Planner and repository/API tests.
- Do next: add Tour Planner-to-Guard provenance integration tests, PostgreSQL integration tests, and contract-JSON tests.

### `back/notebooks/`

- Completed: interactive Planner testing notebook.
- Do next: add a repository-backed example only after approved-content/tours persistence exists.

### `front/`

- Partial for UC-08: sends locally held visitor/Concierge context with each chat request and renders per-stop reasons, availability notes and evidence references. Available-duration presentation can still be improved.

### `docs/handoff/`

- This file is the UC-08 implementation handoff. `UC-05-implementation-status.md` is a separate report and does not represent UC-08 completion.

## Verification completed

```sh
DEBUG=false uv run --project back --extra dev pytest back/tests/test_tour_repository.py back/tests/test_tour_planner.py back/tests/test_concierge_history.py
```

Result: **55 passed, 1 unrelated pre-existing provider test deselected**. The notebook JSON also validates with `python -m json.tool`.

## Recommended continuation order

1. Validate the PostgreSQL tour query against a seeded live database.
2. Add Guard provenance validation for assembled stop claims/evidence.
3. Make Planner output match Section 10.2 exactly, including citations/provenance/error.
4. Forward conversation context and real IDs from Concierge.
5. Route final tour text through Guard, then complete chat/UI rendering and end-to-end tests.

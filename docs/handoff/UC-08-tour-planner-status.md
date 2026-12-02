# UC-08 Tour Planner Handoff

## Scope

This report covers **UC-08 — Get a self-guided tour suggestion** only. It records the state visible on 2 December 2026 and distinguishes working code from remaining integration work.

## Requirement-by-requirement status

| UC-08 requirement / behavior | Status | What is present | What is missing |
|:--|:--|:--|:--|
| REQ8: Concierge routes a tour request only to Tour Planner | Partial | `Concierge` detects English messages containing `tour`, extracts explicit time/interests, and calls `TourPlanner`; Planner does not call another specialist. | Intent/criteria extraction is English-only and narrow. Conversation history is not passed from the chat API to the Concierge/Planner. |
| REQ12: select authored tour by time and interest | Done at Planner unit level | Filters to tours fitting time and sharing an interest. | Tours are injected tuples, not records read from the database. |
| REQ12: deterministic tie-breaking | Done | Highest interest-match count, then longest fitting duration, then lexicographically lowest `tour_id`. | Nothing at the pure-selection layer. |
| REQ12/REQ19: no invented/reordered stops | Done at Planner unit level | Planner copies only the selected authored stops, preserving order. | Database-authored itinerary integration remains unfinished. |
| REQ12: missing time or interest | Partial | Planner contract returns `clarify`; chat response asks for both items. | Chat does not preserve prior context, so a follow-up answer cannot complete the original request. |
| REQ12: no tour fits available time | Done at Planner unit level / partial API | Planner returns `not_found` and distinct authored durations; chat serializes them. | No database source; mismatching interests are not separately documented/tested at chat API level. |
| REQ12/REQ19: approved grounded reason and evidence per stop | Not started | `PlannedStop` reserves `reason` and `evidence` fields. | No approved-content lookup, reason writer, citation, evidence `{content_id, chunk_id, locale}`, or provenance. Current reasons are always `null`. |
| REQ4/REQ12: unavailable location note | Not started | None in tour flow. | No per-stop approved-location lookup or visitor note. |
| REQ18: pass generated answer through Guard | Not started for tours | Chat manually labels a partial response `qualify`. | Tour serialization does not call Guard output/provenance checks, so it does not implement the diagram's final Guard transition. |
| REQ19: factual claims directly supported by approved source | Not started for tours | None. | No grounded claims/citations/provenance validation for tour text. |
| Section 10.2 Planner JSON contract | Partial | Python request/response dataclasses include version, request ID, trace ID, locale, status, tour and stop fields. | Does not match the documented `data`, `citations`, `provenance`, `error`, `deadline_ms`, or evidence object shape exactly. |
| Section 10.4 `GET /api/v1/tours` | Not started | Health-only `/tours/health` router exists. | Public authored-tours endpoint is absent; current prefix also is `/tours`, not the documented `/api/v1/tours`. |
| Section 10.5 chat `tour` extension | Partial | `POST /api/v1/chat` emits `tour_id`, name and ordered stops. | Stops lack evidence/citations and real reasons; UI does not render tour stops. |

## Files added or changed for UC-08

| Folder | File | Status | UC-08 work in it |
|:--|:--|:--|:--|
| `back/app/specialists/` | `tour_planner.py` | Completed unit layer | Added authored-tour/stop models, Concierge context model, Planner request/response models, deterministic selection, clarification, no-fit durations, and ordered tour payload. |
| `back/tests/` | `test_tour_planner.py` | Completed unit coverage | Tests selection ranking, no-fit/mismatch exclusion, stop order, negative time, supplied context, clarification, durations, and Planner contract payload. |
| `back/notebooks/` | `tour_planner_testing.ipynb` | Completed test aid | Manual notebook examples for successful planning, ranking, clarification, no-fit and Concierge context. |
| `back/app/` | `concierge.py` | Partial integration | Adds detection and routing for tour queries; injects the current tour list into Planner. It does not forward real chat history, request IDs or trace IDs. |
| `back/app/api/` | `chat.py` | Partial integration | Serializes tour clarification, no-fit and a partial tour response. It explicitly reports descriptions as unavailable because grounded stops are unfinished. |
| `back/app/api/` | `tours.py` | Uncompleted | Still contains only `GET /tours/health`; it does not provide the required tours endpoint. |
| `front/src/features/chat/` | `index.ts` | Uncompleted for UC-08 | General chat UI exists, but does not render the `tour` extension or its stops. |
| `docs/use-cases/` | `UC-08-get-a-self-guided-tour-suggestion.md` | Source specification | Contains the user-added note that Planner should receive previous chat/agent context. It is not an implementation change. |

## Folder handoff

### `back/app/specialists/`

- Completed: deterministic, side-effect-free Planner in `tour_planner.py`.
- Do next: introduce a tour/content repository interface; enrich each selected authored stop only from approved, indexable content; attach typed evidence and citations; add location availability.

### `back/app/`

- Completed: Concierge invokes Planner without specialist-to-specialist calls.
- Do next: load conversation messages by `conversation_id`; extract current and prior criteria; provide real request/trace IDs and deadline; inject repository-backed tours; pass final candidate through Guard.

### `back/app/api/`

- Completed: chat has a partial tour serializer.
- Do next: implement `GET /api/v1/tours`; replace manual tour guard fields with actual Guard output; serialize the documented planner/chat response shape and citations.

### `back/tests/`

- Completed: 11 Planner unit tests in `test_tour_planner.py`.
- Do next: add repository tests, Tour Planner-to-Guard integration tests, chat endpoint tests for each UC-08 Gherkin scenario, location-unavailable tests, and contract-JSON tests.

### `back/notebooks/`

- Completed: interactive Planner testing notebook.
- Do next: add a repository-backed example only after approved-content/tours persistence exists.

### `front/`

- Uncompleted for UC-08: consume and display the `tour` extension, stop order, reason/citation, unavailable-description note, unavailable-location note, and available-duration response.

### `docs/handoff/`

- This file is the UC-08 implementation handoff. `UC-05-implementation-status.md` is a separate report and does not represent UC-08 completion.

## Verification completed

```sh
DEBUG=false uv run --project back --extra dev pytest back/tests/test_tour_planner.py
```

Result: **11 passed**. The notebook JSON also validates with `python -m json.tool`.

## Recommended continuation order

1. Add database/repository-backed authored tours and `GET /api/v1/tours`.
2. Add approved-content and location enrichment without changing authored stop order.
3. Make Planner output match Section 10.2 exactly, including citations/provenance/error.
4. Forward conversation context and real IDs from Concierge.
5. Route final tour text through Guard, then implement chat/UI rendering and end-to-end tests.

# GEM Visitor Web Application

A bilingual (**English LTR / Arabic RTL**) museum discovery and grounded AI concierge web application for the **Grand Egyptian Museum (GEM)**.

---

## 1. Overview

The GEM Visitor Web Application helps tourists, on-site visitors, and curious learners explore the museum's galleries, artefacts, and self-guided tours, and ask grounded questions answered by specialized AI agents with provenance citations and safety guards.

---

## 2. Implemented vs. Planned Features

### Implemented
- **UC-1 — Home & Official Visit Info:** Bilingual home view (`GET /api/v1/home`, `front/src/features/home/`) with external official visit handoff.
- **UC-2 — Museum-Area Map Listing:** Place listing & filtering (`GET /api/v1/places`) supporting seed and PostgreSQL backends.
- **UC-3 — Place Details & Nearby Points:** Place detail endpoint (`GET /api/v1/places/{place_id}?locale=ar|en`) and UI (`PlaceDetailPage.tsx`) with environment visibility filtering, `other_locale_only` fallback, unavailable-coordinate protection, and stored neighbour ordering.
- **UC-4 — Eras & Artefacts API:** Listing and detail endpoints (`GET /api/v1/eras`, `GET /api/v1/artefacts`).
- **UC-5 / UC-6 / UC-10 — Grounded Concierge & Multi-Specialist Chat:** `POST /api/v1/chat` routing between **Era Historian**, **Map Explorer**, and **CompoundConcierge** (`ask_async`) with input/output Safety & Provenance Guards, idempotency, rate limiting, and fallback handling.
- **UC-7 — Historical Character Guide:** Role-play responses (Khufu, Ahmose I, Cleopatra VII) with era-boundary enforcement.
- **UC-8 / UC-9 — Self-Guided Tours & Progress:** Tour listing, stop details, and `TourFollower` UI (`front/src/features/tour/TourFollower.tsx`).
- **UC-11 — Accounts, Favourites & Saved Data:** OIDC/PKCE test stub (`/api/v1/auth/*`), `HttpOnly; Secure; SameSite=lax` session cookies, CSRF (`X-CSRF-Token`), `/api/v1/me/*` endpoints, `AccountPage.tsx`, and explicit confirmation-token conversation saving.
- **UC-12 — Voice (STT / TTS):** Speech router (`back/app/api/speech.py`).

### Planned / Deferred
- **External OIDC Identity Provider:** Currently uses an isolated test stub (`UC11_TEST_MODE=true`); production OIDC provider selection is pending.
- **Dedicated Map & Artefact UI Pages:** Backend endpoints exist; dedicated Leaflet map and artefact detail UI pages are not yet wired in `App.tsx`.
- **PostgreSQL Production Wiring:** `uc11_store.py` uses SQLite for local test persistence; `places.py` detail endpoint defaults to `approved_seed_places()`.

---

## 3. System Architecture & Technology Stack

- **Backend:** Python 3.11+ (verified on 3.14), FastAPI, Pydantic, SQLAlchemy (async) + Alembic, PostgreSQL 15+ with `pgvector`.
- **Frontend:** React 18, TypeScript, Vite, custom CSS design tokens (`front/src/app/tokens.css`), Vitest + Testing Library.
- **Deployment:** Docker Compose (`deploy/docker-compose.yml`), `pgvector/pgvector:pg16`, Uvicorn, Nginx.

```mermaid
flowchart LR
    Visitor["Visitor Browser (React + Vite)"] -->|"/api/*"| API["FastAPI Backend (Uvicorn)"]
    API --> Concierge["Concierge & Specialists (Era Historian, Map Explorer, Character, Tour)"]
    API --> Guard["Safety & Provenance Guard"]
    API --> DB["PostgreSQL + pgvector / Seed Content"]
    Concierge --> LLM["LLM Provider (Configurable Adapter)"]
```

### Main Visitor Request Flow (`POST /api/v1/chat`)

```mermaid
sequenceDiagram
    participant V as Visitor
    participant API as FastAPI /api/v1/chat
    participant G as Input Guard
    participant C as Concierge
    participant S as Specialists (Historian / Map)
    participant OG as Output Guard

    V->>API: POST /api/v1/chat (message, locale, request_id)
    API->>G: Check prompt injection & limits
    G-->>API: allow / block
    API->>C: Route intent
    C->>S: Call required specialist(s)
    S-->>C: Grounded claims + citations
    C->>OG: Verify provenance & safety
    OG-->>API: allow / qualify / clarify / redirect / block
    API-->>V: JSON answer + citations + trace_id
```

---

## 4. Repository Structure

```text
GEM/
├── AI.md                        # Project rules, requirements, and tech stack
├── back/
│   ├── app/
│   │   ├── api/                 # FastAPI routers (chat, places, content, tours, auth, me, speech)
│   │   ├── contracts/           # Pydantic schemas
│   │   ├── specialists/         # Era Historian, Map Explorer, Character Guide, Tour Planner
│   │   ├── concierge.py         # Central Concierge
│   │   ├── uc10_concierge.py    # Async CompoundConcierge
│   │   └── uc11_store.py        # UC-11 SQLite test store & OIDC stub
│   └── tests/                   # Pytest suites (UC-01..UC-12)
├── front/
│   ├── src/
│   │   ├── api/client.ts        # Shared API client & CSRF handling
│   │   ├── app/                 # App.tsx, tokens.css, app.css
│   │   └── features/            # home, chat, places, tour, auth
│   └── tests/                   # Vitest + Testing Library suites
├── deploy/
│   ├── docker-compose.yml       # db (pgvector), back, front
│   └── env/.env.example         # Environment variable template
└── docs/
    ├── deployment/              # GETTING_STARTED.md, DATABASE_SETUP.md, DEPLOYMENT_DATABASE_REPORT.md
    ├── testing/                 # SMOKE_TEST_REPORT.md
    └── use-cases/               # UC-01 through UC-12 specifications
```

---

## 5. Local Setup (Windows PowerShell)

### Prerequisites
- **Python 3.11+** (verified on Python 3.14)
- **Node.js 20+** and **npm 10+**
- **PostgreSQL 15+** (optional for seed-mode smoke tests; required for `postgres` backend mode)

### Backend Setup (`D:\GEM\back`)
```powershell
Copy-Item ..\deploy\env\.env.example .env
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .[dev]
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Frontend Setup (`D:\GEM\front`)
```powershell
npm ci
npm run dev
```
Open **http://localhost:3000** (API docs at **http://localhost:8000/docs**).

---

## 6. Key API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Backend health check |
| `GET` | `/api/v1/home?locale=en\|ar` | Localized home content |
| `GET` | `/api/v1/places?locale=en\|ar` | List approved places |
| `GET` | `/api/v1/places/{place_id}?locale=en\|ar` | Place details & nearby points (UC-3) |
| `POST` | `/api/v1/chat` | Grounded Concierge chat (UC-5, UC-6, UC-7, UC-8, UC-10) |
| `GET` | `/api/v1/tours` | List authored tours (UC-9) |
| `GET` | `/api/v1/auth/login` | OIDC/PKCE login redirect (UC-11) |
| `POST` | `/api/v1/auth/sign-out` | End session & clear cookie (UC-11) |
| `GET` | `/api/v1/me` | Current authenticated visitor (UC-11) |
| `GET/PUT/DELETE` | `/api/v1/me/favourites/...` | Manage saved favourites (UC-11) |
| `POST` | `/api/v1/me/conversations/{id}/save` | Save conversation with confirmation token (UC-11) |

---

## 7. Testing & Build

### Smoke Tests (10 / 10 Passing)
```powershell
# Backend (from D:\GEM\back)
py -3.14 -m pytest -p no:cacheprovider -v `
  tests/test_basic.py::test_app_health `
  "tests/test_home_content.py::test_home_returns_localized_approved_content[en-ltr]" `
  tests/test_uc02_uc04_content_api.py::test_uc02_places_returns_empty_contract_until_content_backend_is_ready `
  tests/test_uc03_place_endpoint.py::test_uc3_tc01_main_flow_approved_place_and_neighbours `
  tests/e2e/test_uc10_chat_api.py::test_uc10_api_history_and_location_ok

# Frontend (from D:\GEM\front)
npx vitest run --reporter=verbose `
  tests/home/home.test.tsx `
  tests/places/place-detail.test.tsx `
  tests/chat/chat.test.tsx `
  tests/auth/account.test.tsx `
  tests/tour/tour.test.tsx `
  -t "shows a main image|UC3-FE-01|keeps citations|renders signed-in user|lists the stops"
```

### Frontend Production Build
```powershell
cd D:\GEM\front
npm run build
```

---

## 8. Documentation & Deployment Links
- [Step-by-Step Getting Started Guide](docs/deployment/GETTING_STARTED.md)
- [Database Setup Guide](docs/deployment/DATABASE_SETUP.md)
- [Deployment & Database Technical Report](docs/deployment/DEPLOYMENT_DATABASE_REPORT.md)
- [Smoke Test Report](docs/testing/SMOKE_TEST_REPORT.md)
- [Project Reference & Architecture](AI.md)

---

## 9. Screenshots
*(Placeholders — add screenshots from `http://localhost:3000` after running locally.)*
- Home Page (English LTR / Arabic RTL)
- Place Details & Nearby Points (UC-3)
- Grounded Concierge Chat with Citations (UC-10)
- Visitor Account & Saved Favourites (UC-11)

---

## 10. Known Limitations
- Docker Compose and live PostgreSQL were not executed on the current Windows host (`docker` is not installed, and local PostgreSQL installation requires manual setup or a managed `DATABASE_URL`).
- UC-11 black-box acceptance tests (`tests/test_uc11_accounts_and_saving.py`) require a live HTTPS server with `UC11_TEST_MODE=true`.

# Multi-Agent Stock Market Bot Operating Environment & Production UI/UX Shell

Integrated enterprise full-stack distribution combining the complete **Upgraded Expert System** backend and modern **React UI/UX Shell** frontend into a clean, decoupled architecture.

Location: `E:\demo2\production ready\`

---

## 🏛 System Architecture

```
                                  [ User Browser ]
                                         │
                        http://localhost:5173 (Vite + React)
                                         │
                   ┌─────────────────────┴─────────────────────┐
                   │                                           │
         [ UI/UX Shell Client ]                     [ API Diagnostic Inspector ]
      React + Tailwind + Radix UI                Real-time API probe & error diagnosis
                   │                                           │
                   └─────────────────────┬─────────────────────┘
                                         │  Proxy: /api/* -> :8000
                                         v
                     [ Python FastAPI Expert System Server ]
                                (Port 8000)
                                         │
        ┌────────────────────────────────┼────────────────────────────────┐
        │                                │                                │
        v                                v                                v
  [ HARVESTER ]                  [ BOT HANGAR ]                  [ KNOWLEDGEBASE ]
  - Screener / Deduplication     - Multi-Agent Collective        - SQLite Relational & Graph
  - Authenticity Matrix            (Quant, Tracker, Hypothesist, - Pinned Toast News
  - YFinance Connectors            Banker, Critic, Dynamic)      - Librarian Arbitration
                                 - Forward/Backward Chaining
                                 - Toolbox (MACD, RSI, Anomaly)
```

---

## 📂 Directory Layout

- **`backend/`**: Complete Python multi-agent expert system.
  - `environment/`: Event bus (Pub/Sub) and dynamic plugin manager (`plugins/`).
  - `hangar/`: Inference engine, agent collective, and toolbox (`tools/` & `strategies/`).
  - `harvester/`: API loaders, stream engine, and screening verification.
  - `knowledgebase/`: SQLite DB storage and Librarian arbitration.
  - `web/`: FastAPI server (`server.py`) exposing REST endpoints (`/api/dashboard`, `/api/bots`, `/api/tools`, `/api/health`, etc.) and UI shell manager.
  - `test_system.py`: Backend integration test suite.

- **`frontend/`**: Modern React + Vite + Tailwind CSS trading shell.
  - `src/app_htf/`: Dashboard, Bots, Strategies, Portfolio, Training, Connections views.
  - `src/app_htf/lib/api_inspector.ts`: **API Diagnostic Inspector** actively testing backend routes, failure counts, latency, and reporting outage root causes.
  - `src/app_htf/components/ApiDiagnosticBanner.tsx`: Real-time banner embedded in the shell reporting exact status and failure breakdown.
  - `src/app_htf/lib/api.ts`: API client connected to FastAPI backend.
  - `vite.config.ts`: Configured with reverse proxy for `/api` and `/ws` to `http://127.0.0.1:8000`.

- **Root Orchestration Scripts**:
  - `start-dev.bat`: Starts both the FastAPI backend and Vite frontend dev server in separate windows.
  - `test-all.bat`: Automated TDD test runner executing both Python backend tests and Vitest frontend unit & inspector tests.

---

## 🚀 Quick Start

### 1. Run Verification Suite (TDD)
```bash
.\test-all.bat
```
Runs:
1. `backend/test_system.py` (Tests Librarian arbitration, Screener filters, Bot Hangar agents, Critic feedback loop, Shell Manager).
2. `frontend pnpm test` (Runs Vitest unit tests and API Diagnostic Inspector tests).

### 2. Launch Development Servers
```bash
.\start-dev.bat
```
This automatically starts:
- **Backend API**: `http://127.0.0.1:8000` (FastAPI Swagger Docs at `http://127.0.0.1:8000/docs`)
- **Frontend UI/UX Shell**: `http://localhost:5173`

---

## 🔍 API Diagnostic Inspector

The inspector monitors all critical backend endpoints:
- `/api/health`
- `/api/dashboard`
- `/api/bots`
- `/api/tools`
- `/api/plugins`
- `/api/events`
- `/api/shells`

If any API endpoint encounters an error (500, 404, or timeout) or if the backend server is offline, the inspector:
1. Identifies which endpoints failed and which succeeded.
2. Calculates total failing APIs vs healthy APIs and the percentage failure rate.
3. Renders diagnostic details and error messages directly into the UI shell for immediate diagnosis.

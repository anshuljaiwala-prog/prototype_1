# Session Handoff — Stock Market Bot Operating Environment

## 1. Goal
Refactor the Stock Market Bot Operating Environment into a clean, single-user local microservice-style architecture (`ENVIRONMENT`, `KNOWLEDGEBASE`, `BOT HANGAR`, `GATEKEEPER`), eliminate duplicate/mock code, enforce DB-only API credentials and CQRS read-only UI projections, and verify everything with an 8-stage `test-all.bat` suite.

## 2. Current State
- **Build & Tests:** `.\test-all.bat` exits with code `0` — all 8 stages pass (Security Lint, Harvester DB Persistence, Backend Expert System, 13 Pentest Findings, Frontend Vitest `4/4`, `tsc --noEmit`, and Harsh-Critic Duplicate/Split-Brain Guard).
- **Databases:** 7 dedicated SQLite databases live in `backend/knowledgebase/storage/` (`companies.db`, `news_pins.db`, `live_telemetry.db`, `historic_data.db`, `tools.db`, `bots.db`, `connections.db`).
- **Background Servers:** Stopped due to system restart; can be started with `python backend/run.py --server --port 8000` and `npm run dev` in `frontend/`.

## 3. Active Files
- **Gateway & Routers:** `backend/web/server.py`, `backend/web/deps.py`, `backend/web/routes/harvester.py`, `backend/web/routes/knowledgebase.py`, `backend/web/routes/system.py`
- **Gatekeeper & Harvester:** `backend/gatekeeper/gatekeeper.py`, `backend/gatekeeper/harvester.py`, `backend/gatekeeper/screener.py`, `backend/gatekeeper/trader.py`, `backend/gatekeeper/apis/*`
- **KnowledgeBase:** `backend/knowledgebase/schema.py`, `backend/knowledgebase/librarian.py`, `backend/knowledgebase/osint_repo.py`, `backend/knowledgebase/bot_db.py`, `backend/knowledgebase/connection_db.py`
- **Bot Hangar & Agents:** `backend/hangar/hangar.py`, `backend/hangar/agents/{bot,quant,tracker,hypothesist,banker,critic,factory}.py`
- **Frontend:** `frontend/src/app_htf/lib/api.ts`
- **Verification & Rules:** `test-all.bat`, `AGENTS.md`

## 4. Changes Made
- **Gatekeeper & Harvester:** Moved `harvester.py`, `screener.py`, and `apis/` into `backend/gatekeeper/`; removed `angelone_connector.py`, `dhan_connector.py`, `fyers_connector.py`; added bounded concurrent pulls (`asyncio.Semaphore(8)`); removed `/api/harvester/start` and `/api/harvester/stop`; offloaded `POST /api/harvester/tick` to `202 Accepted` background jobs; fixed `Trader._emit()` coroutine scheduling.
- **Bot Hangar:** Split `core_agents.py` into `bot.py`, `quant.py`, `tracker.py`, `hypothesist.py`, `banker.py`, `critic.py`, `factory.py`; clamped `expected_move_pct` (`[0.5, 25.0]%`) and `stop_loss_price` (`>= 0.01`).
- **KnowledgeBase:** Moved storage to `backend/knowledgebase/storage/`; split `companies.db` into 5 domain DBs; moved `PRAGMA journal_mode = WAL` to `_init_db()`; added `Librarian.scan_all_databases()`, `OSINTRepository.tag_and_store()` (restricted to `news_pins.db` and `companies.db`), and `ConnectionDatabase.has_active_credentials()`.
- **Web & Frontend:** Extracted `deps.py` and `routes/{harvester,knowledgebase,system}.py`; removed duplicate `data/`, `frontend/proxy/`, `frontend/src/assets/logo.svg`, and `frontend/src/env/`; enforced CQRS read-only projections + upload/controller-only mutations and added `fetchKnowledgeBaseProjection` / `uploadToBackend` in `api.ts`.
- **Verification & Rules:** Upgraded `test-all.bat` to 8 stages (adding `tsc --noEmit` and Duplicate/Split-Brain Guard, removing OSINT isolation step); updated `AGENTS.md` to require the 4-item Completion Checklist on every prompt.

## 5. What Failed and Why (Wrong Assumptions Ruled Out)
- **Hardcoded Indian-market mock prices:** `angelone`, `dhan`, and `fyers` connectors injected `1820.25`, `3150.80`, `2450.50` into US equity tickers (`AAPL`, `MSFT`), causing `1688%` expected moves and negative stop-losses. *Ruled out* by removing those 3 connectors and clamping `expected_move_pct`.
- **Harvester tick event-loop blocking:** Concurrent `POST /api/harvester/tick` calls stalled >60s. *Ruled out* by offloading to `BackgroundTasks` (`202 Accepted`).
- **Split-brain `backend/data/*.db`:** `Environment()` and `schema.py` still defaulted to `data/*.db`, recreating duplicate DBs during tests. *Ruled out* by updating defaults to `knowledgebase/storage/`.
- **f-string SQL in `scan_all_databases()`:** Caught by `test_security_lint.py`; replaced with static SQL queries.

## 6. Next Step
Extract the remaining inline routes (`bots`, `portfolio`, `osint`, `connections`, `uploads`) from `backend/web/server.py` into `backend/web/routes/`.

## 7. Remaining Work
- Finish splitting `backend/web/server.py` into `routes/{bots,portfolio,osint,connections,uploads}.py` and `schemas.py` (and update `test_security_lint.py` to scan `routes/uploads.py` and `schemas.py`).

## 8. Work Planned but Wasn't Implemented
- Splitting `backend/web/server.py` completely down to a ~60-line gateway (only `harvester`, `knowledgebase`, and `system` routers were extracted so far).
- Full `backend/knowledgebase/trading_repo.py` extraction from `librarian.py`.
- Standalone multi-process deployment (separate ports/processes per service) — kept as a single-process FastAPI gateway on `:8000` per user preference.

## 9. Rules to Be Followed
- **Karpathy Discipline:** Keep diffs minimal and surgical; preserve surrounding comments, docstrings, type hints, and existing signatures; adhere to established error handling, schema models, and naming styles.
- **Empirical Verification:** Never declare work complete without executing `.\test-all.bat` (Security Lint, Harvester DB Persistence, Backend Expert System, Pentest Findings, Frontend Vitest, `tsc --noEmit`, and Duplicate/Split-Brain Guard).
- **Completion Checklist (Required on Every Prompt):**
  1. Run lint, typecheck, and the full test suite, and show the output.
  2. List every file changed and why.
  3. List anything skipped, stubbed, mocked, or hard-coded.
  4. List assumptions made that the user should confirm.
  Do not describe work as complete if any test is failing or skipped.
- **Database & Storage Rules:** All databases live in `backend/knowledgebase/storage/` and are unified through `KnowledgeBase` / `Librarian`; storage duplication across databases is strictly forbidden.
- **Security & UI Rules:** No wildcard CORS, parameterized SQL only, `extra="forbid"` on mutation schemas, DB-only credentials in `connections.db`, and CQRS read-only projections + upload/controller-only mutations in `frontend/src/app_htf/lib/api.ts`.
- **Communication Style:** Converse with the user as an intern coder (clear, beginner-friendly explanations without unnecessary jargon), always show clickable links to the relevant files, and when using new technical terms, add a brief explanation in brackets `(...)`.

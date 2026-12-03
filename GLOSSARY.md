# HTF Platform Domain Glossary

## 1. Environment (Single-User Operating Domain)
The **Environment** is the single-user local operating domain in which the entire application runs. A single operator (`ws-htf-environment`) controls all subsystems through a local FastAPI gateway (`:8000`) and loopback/token-authenticated APIs. It orchestrates four bounded subsystems:
- **Gatekeeper**: External ingress and execution boundary (`Harvester`, `Screener`, `Trader`, and `apis/*` connectors).
- **KnowledgeBase**: Centralized persistence and consistency layer (`Librarian`, `OSINTRepository`, `BotDatabase`, `ConnectionDatabase`).
- **Bot Hangar**: Multi-agent reasoning, risk allocation, and strategy execution (`Bot`, `Quant`, `Tracker`, `Hypothesist`, `Banker`, `Critic`, `DynamicAgentFactory`, and `Toolbox`).
- **Web Gateway**: Modular FastAPI routers (`harvester`, `knowledgebase`, `system`, `bots`, `portfolio`, `osint`, `connections`, `uploads`) enforcing CQRS read-only projections and `extra="forbid"` ingress schemas.

## 2. Databases Topology (`backend/knowledgebase/storage/`)
All platform databases live in `backend/knowledgebase/storage/` and are unified through `KnowledgeBase` / `Librarian`:
- **`companies.db`**: Validated company profiles, sectors, ownership, and affiliations.
- **`news_pins.db`**: Deduplicated news toast articles and OSINT regulatory pins.
- **`live_telemetry.db`**: Real-time market quotes and anomaly telemetry.
- **`historic_data.db`**: OHLCV candlestick records (`historic_bars`) and app state.
- **`tools.db`**: Registered quant math tools and strategy configurations.
- **`bots.db`**: Deployed autonomous trading agents, paper wallets, and allocations.
- **`connections.db`**: DB-only API keys, secret credentials, and exchange connector configs (Alpaca, Polygon, Coinbase, Twelve Data, Finnhub, OpenCorporates).

## 3. Agent & Subsystem Core
- **Harvester**: Ingests live WebSocket and REST market streams with bounded concurrency.
- **Screener**: Applies confidence scoring, price sanity checks, and cryptographic deduplication to incoming telemetry.
- **Librarian**: Arbitrates consistency and authenticity scores across `KnowledgeBase` stores.
- **Quant & Tracker**: Compute technical indicators and track market regimes.
- **Hypothesist**: Derives candidate trading hypotheses with clamped `expected_move_pct` and `stop_loss_price`.
- **Banker**: Manages capital allocation, risk tolerance, and open/closed positions.
- **Critic**: Analyzes execution outcomes, post-mortems, and accuracy calibration.
- **Trader**: Executes approved orders through `Gatekeeper`.

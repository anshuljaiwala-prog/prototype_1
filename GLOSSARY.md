# HTF Platform Domain Glossary

## Core Entities & Concepts

### 1. KnowledgeBase
The centralized coordinator for all platform data storage engines. Operates as an inference, consistency, and arbitration facade while keeping underlying specialized data stores cleanly segregated.

### 2. Databases Topology
- **Trading KnowledgeBase (`data/knowledgebase.db`)**: Primary operational memory containing validated company profiles (`companies`), OHLCV candlestick records (`historic_bars`), tools/indicators configuration (`tools`), and market telemetry (`market_telemetry`).
- **OSINT Database (`data/osint.db`)**: Isolated intelligence store housing SEC EDGAR filings, institutional 13F ownership records, executive governance structures, and public regulatory news pins. Airgapped from autonomous trade hypothesis generation.
- **Bot Database (`data/bots.db`)**: Registry of deployed autonomous trading agents, paper wallets, allocations, and operational run states.
- **Connection Database (`data/connections.db`)**: Vault for API keys, secret credentials, exchange connections (Alpaca, Coinbase, Finnhub, Polygon, TwelveData), and active WebSocket streams.

### 3. Agent Core
- **Harvester**: Ingests live WebSocket and REST market streams.
- **Screener**: Applies confidence scoring and cryptographic deduplication to incoming raw telemetry.
- **Librarian**: Arbitrates consistency and authenticity scores across knowledge stores.
- **Hypothesist**: Derives candidate trading strategies from verified market telemetry.
- **Critic**: Analyzes execution outcomes, post-mortems, and loss attribution without bias.

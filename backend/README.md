# STOCK BOT OPERATING ENVIRONMENT & EXPERT SYSTEM

A modular, multi-agent expert system platform engineered to execute coordinated market analysis, forward and backward chaining inference, dynamic tool integration, and portfolio management.

Location: `E:\demo2\upgraded expert system\`

---

## 🏛 Architecture Overview

```
+-----------------------------------------------------------------------------------------+
|                                      ENVIRONMENT                                        |
|  - Event Bus (Async Pub/Sub)                                                            |
|  - Plugin Manager (Dynamic Extension Hooks: environment/plugins/)                       |
|  - Pluggable UI/UX Shell Manager (Dynamic Swappable Front-Ends: web/shells/)             |
+----------------------------+-----------------------------------+------------------------+
                             |                                   |
                             v                                   v
             +-------------------------------+   +-------------------------------+
             |          HARVESTER            |   |         KNOWLEDGEBASE         |
             | - Dynamic API Loaders         |   | - SQLite Relational / Graph   |
             | - WebSocket Stream Engine     |   | - Pinned News Toasts          |
             | - SCREENER:                   |   | - LIBRARIAN:                  |
             |   * Deduplication & Hashing   |   |   * Authenticity Arbitration  |
             |   * Authenticity Matrix       |   |   * Toast Pin Registry        |
             +---------------+---------------+   +---------------+---------------+
                             |                                   |
                             +-----------------+-----------------+
                                               |
                                               v
                               +-------------------------------+
                               |          BOT HANGAR           |
                               | - INFERENCE ENGINE:           |
                               |   * Forward Chaining          |
                               |   * Backward Chaining         |
                               | - MULTI-AGENT COLLECTIVE:     |
                               |   * QUANT (Math/Anomalies)    |
                               |   * TRACKER (Pins/Affiliates) |
                               |   * HYPOTHESIST (Synthesizer) |
                               |   * BANKER (Financial Exec)   |
                               |   * CRITIC (Judge & Learning) |
                               |   * Dynamic Agent Synthesizer |
                               | - TOOLBOX:                    |
                               |   * Tools (MACD, RSI, Vol)    |
                               |   * Strategies (Momentum, etc)|
                               +-------------------------------+
```

---

## 📁 Directory Structure

```text
E:\demo2\upgraded expert system\
├── environment/
│   ├── environment.py         # Main orchestrator linking Hangar, Harvester, and Knowledgebase
│   ├── event_bus.py           # Async pub/sub event bus
│   ├── plugin_manager.py      # Dynamic environment plugin loader
│   └── plugins/
│       └── risk_sentinel.py   # Drawdown alert plugin
├── knowledgebase/
│   ├── librarian.py           # Librarian inference engine, DB tables & toast pins
│   └── __init__.py
├── harvester/
│   ├── harvester.py           # Ingestion orchestrator & WebSocket/REST connectors
│   ├── screener.py            # Deduplication & authenticity weighting filter
│   └── apis/
│       └── yfinance_connector.py # Real-time market connector
├── hangar/
│   ├── hangar.py              # Bot Hangar coordinator & dynamic bot synthesizer
│   ├── inference_engine.py    # Forward & backward chaining inference engine
│   ├── agents/
│   │   └── core_agents.py     # Quant, Tracker, Hypothesist, Banker, Critic implementations
│   └── toolbox/
│       ├── toolbox.py         # Toolbox registry
│       ├── tools/
│       │   └── quant_tools.py # MACD, RSI, Z-Score Anomaly Detector
│       └── strategies/
│           └── market_strategies.py # Momentum, Mean Reversion, News Catalyst
├── web/
│   ├── server.py              # FastAPI server with upload & control endpoints
│   ├── shell_manager.py       # Pluggable UI/UX Shell Manager
│   └── shells/
│       ├── default/           # Neural Glass UI shell
│       │   └── index.html
│       └── cyberpunk/         # High-contrast Cyberpunk Terminal UI shell
│           └── index.html
├── data/
│   └── knowledgebase.db       # Embedded SQLite Knowledgebase
├── run.py                     # Entry point (CLI & Web server modes)
└── test_system.py             # Empirical unit & integration test suite
```

---

## 🚀 How to Run

### 1. Interactive Web Dashboard (Pluggable UI/UX Shells)
Run the server on port 8000 (or any chosen port):
```powershell
cd "E:\demo2\upgraded expert system"
python run.py --server --port 8000
```
Open your browser at **`http://localhost:8000`**.

#### Swapping UI/UX Shells:
- **Neural Glass (Default)**: Modern frosted glass layout with visual graphs, toast pin streams, and telemetry controls.
- **Terminal Cyberpunk**: High-contrast terminal display for data-dense telemetry monitoring.
- **Add your own UI/UX shell**: Drop a new folder into `web/shells/<new_shell_name>/index.html` and switch to it seamlessly via the UI or `POST /api/shell/switch?name=<new_shell_name>`.

### 2. Command Line Multi-Agent Cycle Demo
Execute a one-shot cycle for any stock ticker:
```powershell
cd "E:\demo2\upgraded expert system"
python run.py --cli --ticker NVDA
```

### 3. Running the Verification Suite
```powershell
python test_system.py
```
Outputs: `ALL TESTS PASSED.`

# Market Data Providers: Live WebSockets & Historical Data APIs

This document evaluates the leading market data providers and brokerage APIs that supply **both real-time WebSocket streaming** and **historical REST/Socket data**.

---

## Quick Comparison Matrix

| Provider | Asset Classes | Live WebSocket Protocol | Historical Data Depth | Pricing Model / Free Tier | Best Fit for the HTF Platform |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Alpaca Markets** | US Equities, Crypto | Real-time WebSockets (IEX or SIP feeds) | Up to 7+ years of minute/daily bars | **Free tier** available (IEX feed); bundled brokerage execution | **Primary Recommended Broker & Data Feed** for automated execution |
| **Polygon.io** | US Equities, Options, Forex, Crypto | Multi-channel WebSockets (trades, quotes, aggregates) | Decades of tick, minute, and EOD aggregates | Tiered plans; basic free EOD/crypto tier; paid for live stocks | **Best for high-fidelity backtesting & live multi-asset streaming** |
| **Finnhub.io** | US/Global Equities, Forex, Crypto, Macro | Real-time WebSockets for trades | Historical candles, company financials, news & filings | **Free tier** includes real-time trade WebSockets (60 calls/min REST) | **Best for macro news, company fundamentals & free testing** |
| **Twelve Data** | Global Equities, Forex, Crypto, Indices | Real-time WebSockets | Multi-year historical time-series down to 1-minute bars | Free tier available (800 credits/day, 8 credits/min) | **Best for international stock coverage & currency pairs** |
| **Tiingo** | US Equities, Crypto, Forex, News | WebSockets for IEX equity quotes & top crypto pairs | High-quality clean EOD and intraday data | Generous free hobbyist tier (500 symbols/month, 50 req/hr) | **Best for clean, survivor-bias-free historical data & news sentiment** |
| **Binance / Coinbase** | Cryptocurrency | Low-latency native WebSockets (trades, orderbook, klines) | Full historical klines/candles and tick archives | **100% Free** public market data endpoints | **Best native feeds if trading crypto bots exclusively** |
| **Databento** | US Equities, Futures (CME), Options | Binary DBN streaming via raw TCP sockets | Multi-year MBO (Level 3), MBP (Level 2), and tick archives | Pay-as-you-go ($/GB uncompressed); $125 free startup credits | **Best institutional-grade quant data (pay-per-usage)** |
| **Interactive Brokers (IBKR)** | Global Multi-Asset (Stocks, Options, Futures, Forex) | TWS native socket or Client Portal WebSocket Gateway | Deep historical tick/bar data via `reqHistoricalData` | Requires active funded brokerage account and exchange market data subs | **Best for multi-asset institutional brokerage integration** |

---

## Detailed Provider Analysis

### 1. Alpaca Markets (`https://alpaca.markets`)
* **How Live Data Works**:
  * WebSocket endpoint: `wss://stream.data.alpaca.markets/v2/iex` (free tier) or `/v2/sip` (paid full-tape feed).
  * Streams real-time `trades`, `quotes`, and `bars` (1-minute aggregates) as JSON.
* **How Historical Data Works**:
  * REST API: `GET https://data.alpaca.markets/v2/stocks/bars` or `/v2/stocks/trades`.
  * Allows filtering by timestamp, timeframe (`1Min`, `5Min`, `1Hour`, `1Day`), and limit.
* **Integration Fit**:
  * Plugs seamlessly into `harvester.py` and Bot Hangar agents because Alpaca supports direct paper trading and live trading via the same API key pair.

### 2. Polygon.io (`https://polygon.io`)
* **How Live Data Works**:
  * WebSocket endpoints: `wss://socket.polygon.io/stocks`, `wss://socket.polygon.io/crypto`, `wss://socket.polygon.io/forex`.
  * Allows subscribing to individual prefixes:
    * `T.*`: Trades
    * `Q.*`: Quotes (BBO)
    * `AM.*`: Minute aggregates
    * `A.*`: Second aggregates
* **How Historical Data Works**:
  * REST API: `GET /v2/aggs/ticker/{stocksTicker}/range/{multiplier}/{timespan}/{from}/{to}`.
  * Deep archives spanning decades of unadjusted and split-adjusted data.
* **Integration Fit**:
  * Ideal for our Harvester Screener and Quant Math Tools (`macd_tool`, `rsi_tool`), providing deterministic candle feeds.

### 3. Finnhub Stock API (`https://finnhub.io`)
* **How Live Data Works**:
  * WebSocket endpoint: `wss://ws.finnhub.io?token=API_KEY`.
  * Direct subscribe messages: `{"type":"subscribe","symbol":"AAPL"}`.
  * Receives trade messages in real-time.
* **How Historical Data Works**:
  * REST API: `GET /api/v1/stock/candle?symbol=AAPL&resolution=1&from=...&to=...`.
  * Also provides company profile, insider transactions, earnings calendars, and market news (which powers our `news_catalyst` strategy and Harvester).
* **Integration Fit**:
  * Excellent for populating the **Environment Page** news feed, company affiliations, and sentiment scores.

### 4. Twelve Data (`https://twelvedata.com`)
* **How Live Data Works**:
  * WebSocket endpoint: `wss://ws.twelvedata.com/v1/quotes/price?apikey=API_KEY`.
  * Supports streaming real-time heartbeats, price updates, and Bid/Ask quotes for global tickers.
* **How Historical Data Works**:
  * REST API: `GET https://api.twelvedata.com/time_series?symbol=AAPL&interval=15min&apikey=API_KEY`.
* **Integration Fit**:
  * Fits neatly into Harvester when non-US equities or exotic currency pairs are introduced to the Bot Hangar.

### 5. Databento (`https://databento.com`)
* **How Live Data Works**:
  * Binary protocol over TCP (`live.databento.com`) using the proprietary **DBN** (Databento Binary Encoding) format.
  * Can deliver sub-millisecond Level 1 (top of book), Level 2 (market depth MBP-10), and Level 3 (individual queue orders MBO).
* **How Historical Data Works**:
  * REST API & Python SDK (`databento.Historical`).
  * Pay per byte downloaded with no subscription lock-in.
* **Integration Fit**:
  * Ideal if upgrading the platform to High-Frequency Trading (HFT) order book analysis or CME futures trading.

---

## Recommendation for the Platform

1. **For Brokerage & Bot Execution**: Use **Alpaca Markets**. You get a free API key + secret key with both Paper Trading and Live Trading, standard WebSocket channels, and historical bars.
2. **For Environment & News Harvester**: Use **Finnhub**. The free tier provides real-time market trade WebSockets plus sentiment and company fundamentals for our Librarian knowledge base.
3. **For Pure Crypto**: Use **Binance** or **Coinbase Exchange WebSockets** (`wss://ws-feed.exchange.coinbase.com`). They require zero authentication for live public tick/candle feeds and provide infinite historical depth.

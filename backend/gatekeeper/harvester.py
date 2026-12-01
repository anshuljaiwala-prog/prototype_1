"""
Harvester:
Pulls knowledge via uploaded APIs, HTTP clients, and WebSockets.
Passes all collected data through the Screener before handing to the Librarian.
Supports dynamic API plugin uploads.
"""
import os
import sys
import asyncio
import importlib.util
from typing import Dict, Any, List, Optional
from .screener import Screener

class BaseAPIConnector:
    name: str = "base_api"
    connector_type: str = "REST" # REST or WebSocket

    def __init__(self, harvester):
        self.harvester = harvester

    async def fetch_company_info(self, ticker: str) -> Optional[Dict[str, Any]]:
        return None

    async def fetch_news(self, ticker: str) -> List[Dict[str, Any]]:
        return []

    async def fetch_quote(self, ticker: str) -> Optional[Dict[str, Any]]:
        return None

    async def start_streaming(self):
        """For WebSocket connectors"""
        pass

    async def stop_streaming(self):
        pass

class Harvester:
    def __init__(self, librarian, event_bus, apis_dir: str = "gatekeeper/apis"):
        self.librarian = librarian
        self.event_bus = event_bus
        self.apis_dir = apis_dir
        self.screener = Screener()
        self.connectors: Dict[str, BaseAPIConnector] = {}
        self.is_running: bool = False
        self._harvest_task: Optional[asyncio.Task] = None
        self._pull_semaphore = asyncio.Semaphore(8)

    def discover_connectors(self):
        if not os.path.exists(self.apis_dir):
            os.makedirs(self.apis_dir, exist_ok=True)
            return

        for fname in os.listdir(self.apis_dir):
            if fname.endswith(".py") and not fname.startswith("__"):
                self.load_connector_file(os.path.join(self.apis_dir, fname))

    def load_connector_file(self, file_path: str):
        mod_name = os.path.splitext(os.path.basename(file_path))[0]
        try:
            spec = importlib.util.spec_from_file_location(f"gatekeeper.apis.{mod_name}", file_path)
            if not spec or not spec.loader:
                return
            mod = importlib.util.module_from_spec(spec)
            sys.modules[f"gatekeeper.apis.{mod_name}"] = mod
            spec.loader.exec_module(mod)

            for attr_name in dir(mod):
                attr = getattr(mod, attr_name)
                if isinstance(attr, type) and issubclass(attr, BaseAPIConnector) and attr is not BaseAPIConnector:
                    connector_instance = attr(self)
                    conn_db = getattr(self.librarian, "connections", None)
                    if conn_db and not conn_db.has_active_credentials(connector_instance.name):
                        continue
                    self.connectors[connector_instance.name] = connector_instance
                    print(f"[Harvester] Registered API Connector: {connector_instance.name}")
        except Exception as e:
            print(f"[Harvester] Error loading connector {file_path}: {e}")

    async def ingest_company(self, raw_data: Dict[str, Any]) -> bool:
        screened = self.screener.screen_company_payload(raw_data)
        if not screened:
            return False
        return self.librarian.update_company(
            ticker=screened["ticker"],
            name=screened["name"],
            sector=screened["sector"],
            ownership=screened["ownership"],
            affiliation=screened["affiliation"],
            authenticity_score=screened["authenticity_score"]
        )

    async def ingest_news(self, raw_news: Dict[str, Any]) -> Optional[str]:
        screened = self.screener.screen_news_payload(raw_news)
        if not screened:
            return None
        return self.librarian.pin_news_toast(
            ticker=screened["ticker"],
            title=screened["title"],
            content=screened["content"],
            url=screened["url"],
            source=screened["source"],
            authenticity_score=screened["authenticity_score"],
            sentiment_score=screened["sentiment_score"]
        )

    async def ingest_osint(self, category: str, ticker: str, payload: Any):
        """
        Ingests OSINT data directly through Harvester into Librarian.
        Librarian segregates and stores it in KnowledgeBase without publishing
        trading events or triggering Hypothesist / Critic.
        """
        if category == "company":
            self.librarian.store_osint_company(payload)
        elif category == "ownership":
            self.librarian.store_osint_ownership(ticker, payload if isinstance(payload, list) else [payload])
        elif category == "governance":
            self.librarian.store_osint_governance(ticker, payload if isinstance(payload, list) else [payload])

    async def ingest_telemetry(self, ticker: str, price: float, volume: float = 0.0, high: float = 0.0, low: float = 0.0, change: float = 0.0, source: str = "direct_exchange"):
        screened = self.screener.screen_telemetry_payload(
            ticker=ticker,
            price=price,
            volume=volume,
            high=high,
            low=low,
            change=change,
            source=source
        )
        if not screened:
            return

        self.librarian.record_market_telemetry(
            ticker=screened["ticker"],
            price=screened["price"],
            volume=screened["volume"],
            high_24h=screened["high"],
            low_24h=screened["low"],
            change_pct=screened["change"],
            authenticity_score=screened["authenticity_score"]
        )

    async def _pull_connector(self, name: str, connector: BaseAPIConnector, ticker: str):
        """Pulls company, news, and quote data from a single connector under bounded concurrency."""
        async with self._pull_semaphore:
            try:
                comp, news_list, quote = await asyncio.gather(
                    connector.fetch_company_info(ticker),
                    connector.fetch_news(ticker),
                    connector.fetch_quote(ticker),
                    return_exceptions=True,
                )
                if isinstance(comp, dict) and getattr(connector, "category", "") != "news":
                    await self.ingest_company(comp)
                if isinstance(news_list, list):
                    for item in news_list:
                        await self.ingest_news(item)
                if isinstance(quote, dict):
                    await self.ingest_telemetry(
                        ticker=ticker,
                        price=quote.get("price", 0.0),
                        volume=quote.get("volume", 0.0),
                        high=quote.get("high_24h", 0.0),
                        low=quote.get("low_24h", 0.0),
                        change=quote.get("change_pct", 0.0),
                        source=quote.get("source", name)
                    )
            except Exception as e:
                print(f"[Harvester] Error harvesting {ticker} with {name}: {e}")

    async def harvest_ticker(self, ticker: str):
        """Queries all registered connectors concurrently for a specific ticker."""
        await asyncio.gather(
            *(self._pull_connector(name, conn, ticker) for name, conn in self.connectors.items()),
            return_exceptions=True,
        )

    async def start(self, tracked_tickers: List[str] = None, interval_seconds: int = 30):
        if self.is_running:
            return
        self.is_running = True
        tickers = tracked_tickers or ["AAPL", "NVDA", "TSLA", "MSFT"]

        async def _loop():
            while self.is_running:
                await asyncio.gather(*(self.harvest_ticker(t) for t in tickers), return_exceptions=True)
                await asyncio.sleep(interval_seconds)

        self._harvest_task = asyncio.create_task(_loop())
        print(f"[Harvester] Ingestion loop started for {tickers}")

    async def stop(self):
        self.is_running = False
        if self._harvest_task:
            self._harvest_task.cancel()
            self._harvest_task = None
        print("[Harvester] Ingestion stopped.")

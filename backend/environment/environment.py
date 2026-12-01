from typing import Dict, Any, List
import asyncio
from datetime import datetime

from environment.event_bus import EventBus
from environment.plugin_manager import PluginManager
from knowledgebase.librarian import KnowledgeBase, Librarian
from gatekeeper.harvester import Harvester
from gatekeeper import Gatekeeper, Trader
from hangar.hangar import BotHangar

class Environment:
    """
    ENVIRONMENT:
    Hosts the entire stock market bot operating system.
    Connects BOT HANGAR, HARVESTER, and KNOWLEDGEBASE via an async event bus and dynamic plugins.
    Executes continuous market ingestion and automatic reinforcement learning.
    """
    def __init__(self, db_path: str = "knowledgebase/storage/companies.db", plugins_dir: str = "environment/plugins",
                 bot_db_path: str = "knowledgebase/storage/bots.db", connection_db_path: str = "knowledgebase/storage/connections.db"):
        print("[Environment] Initializing Stock Market Bot Operating Environment...")
        self.event_bus = EventBus()
        self.plugin_manager = PluginManager(plugins_dir, self)

        # 1. Initialize KnowledgeBase and Librarian
        self.knowledgebase = KnowledgeBase(db_path, bot_db_path=bot_db_path, connection_db_path=connection_db_path)
        self.knowledgebase_librarian = Librarian(self.knowledgebase, self.event_bus)

        # 2. Initialize Harvester, Trader, and Gatekeeper
        self.harvester = Harvester(self.knowledgebase_librarian, self.event_bus)
        self.trader = Trader(event_bus=self.event_bus, connectors=self.harvester.connectors)
        self.gatekeeper = Gatekeeper(
            harvester=self.harvester,
            screener=getattr(self.harvester, "screener", None),
            trader=self.trader,
            event_bus=self.event_bus,
        )

        # 3. Initialize Bot Hangar (Quant, Tracker, Hypothesist, Critic, Banker, Toolbox)
        self.bot_hangar = BotHangar(self)

        # Subscribe to market quotes to trigger bot cycles
        self.event_bus.subscribe("market:quote", self._on_market_quote)

        # Discover & load plugins and connectors
        self.plugin_manager.discover_and_load()
        self.harvester.discover_connectors()

        self.is_active = False
        self._learning_task = None
        print("[Environment] System initialized and ready.")

    async def _on_market_quote(self, event: Dict[str, Any]):
        data = event.get("data", {})
        ticker = data.get("ticker")
        if ticker:
            try:
                await self.bot_hangar.run_bot_cycle(ticker)
            except Exception as e:
                print(f"[Environment] Error executing bot cycle for {ticker}: {e}")

    async def start(self, tickers: List[str] = None):
        """Start the harvester and continuous trading execution loop"""
        if self.is_active:
            return
        self.is_active = True
        tracked = tickers or ["AAPL", "NVDA", "TSLA", "MSFT"]
        await self.harvester.start(tracked, interval_seconds=15)

        # Start continuous automated learning loop
        if not self._learning_task or self._learning_task.done():
            self._learning_task = asyncio.create_task(self._continuous_learning_loop())

        print(f"[Environment] Environment actively running for {tracked}")

    async def stop(self):
        self.is_active = False
        await self.harvester.stop()
        if self._learning_task:
            self._learning_task.cancel()
            try:
                await self._learning_task
            except asyncio.CancelledError:
                pass
            self._learning_task = None
        print("[Environment] Environment stopped.")

    async def _continuous_learning_loop(self):
        """
        Automatic & Continuous Learning Loop:
        Periodically calibrates agent weights, evaluates open and closed trades,
        and reinforces successful rules while penalizing poor hypotheses.
        """
        while self.is_active:
            try:
                # Trigger backward learning evaluation on recent trade history
                recent_closed = self.bot_hangar.banker.trade_history[-5:]
                for trade in recent_closed:
                    self.bot_hangar.critic.evaluate_closed_trade(trade)
                await asyncio.sleep(20)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"[Environment] Error in continuous learning loop: {e}")
                await asyncio.sleep(20)

    async def run_learning_cycle_now(self) -> Dict[str, Any]:
        """Manually trigger an immediate learning and weight calibration pass"""
        recent_closed = self.bot_hangar.banker.trade_history[-10:]
        eval_count = 0
        for trade in recent_closed:
            self.bot_hangar.critic.evaluate_closed_trade(trade)
            eval_count += 1
        return {
            "status": "success",
            "evaluated_trades": eval_count,
            "accuracy_matrix": self.bot_hangar.critic.accuracy_matrix,
            "agent_weights": {
                "QUANT": self.bot_hangar.quant.experience_weight,
                "TRACKER": self.bot_hangar.tracker.experience_weight,
                "HYPOTHESIST": self.bot_hangar.hypothesist.experience_weight,
                "BANKER": self.bot_hangar.banker.experience_weight,
            }
        }

    def get_dashboard_summary(self) -> Dict[str, Any]:
        companies = self.knowledgebase_librarian.get_all_companies()
        pins = self.knowledgebase_librarian.get_all_pins(limit=20)
        hangar_status = self.bot_hangar.get_status()
        plugins = self.plugin_manager.list_plugins()

        return {
            "is_active": self.is_active,
            "companies": companies,
            "recent_pins": pins,
            "hangar": hangar_status,
            "plugins": plugins,
            "banker_positions": list(self.bot_hangar.banker.open_positions.values())[-20:],
            "trade_history": self.bot_hangar.banker.trade_history[-20:],
            "critiques": self.bot_hangar.critic.critiques[-10:],
            "hypotheses": self.bot_hangar.hypothesist.history[-10:],
            "recent_events": self.event_bus.get_recent_events(limit=25)
        }

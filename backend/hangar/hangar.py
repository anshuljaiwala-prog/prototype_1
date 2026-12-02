"""
Bot Hangar:
Houses the BOTS and the TOOLS/STRATEGIES which the BOTS use.
Enables user uploads for tools, strategies, and API connectors.
Houses the dynamic agent factory, inference engine, and orchestrates the multi-agent trading cycle.
"""
from typing import Dict, Any, List, Optional
import os
import importlib.util
from datetime import datetime

from hangar.toolbox.toolbox import Toolbox
from hangar.inference_engine import InferenceEngine, Rule
from hangar.agents.bot import BaseAgent
from hangar.agents.quant import QuantAgent
from hangar.agents.tracker import TrackerAgent
from hangar.agents.hypothesist import HypothesistAgent
from hangar.agents.banker import BankerAgent
from hangar.agents.critic import CriticAgent
from hangar.agents.factory import DynamicAgentFactory

class BotHangar:
    def __init__(self, environment):
        self.env = environment
        self.environment = environment
        self.toolbox = Toolbox()
        self.inference_engine = InferenceEngine()

        # Dynamic Agent Factory
        self.agent_factory = DynamicAgentFactory(self)

        # Core Multi-Agent Collective
        self.quant = QuantAgent(self)
        self.tracker = TrackerAgent(self)
        self.hypothesist = HypothesistAgent(self)
        self.banker = BankerAgent(self)
        self.critic = CriticAgent(self)

        # Dynamic / User created agents
        self.custom_agents: Dict[str, BaseAgent] = {}

        self._init_default_rules()
        self._bootstrap_ml()

    def _bootstrap_ml(self) -> None:
        librarian = getattr(self.environment, "knowledgebase_librarian", None)
        if not librarian:
            return
        if hasattr(librarian, "get_ml_samples"):
            samples = librarian.get_ml_samples()
            if self.inference_engine.train_from_samples(samples):
                return
        if hasattr(librarian, "get_all_companies") and hasattr(librarian, "get_historic_bars"):
            bars_by_ticker = {
                c["ticker"]: librarian.get_historic_bars(c["ticker"], limit=200)
                for c in librarian.get_all_companies()
                if c.get("ticker")
            }
            self.inference_engine.bootstrap_from_historic_bars(bars_by_ticker)

    def _init_default_rules(self):
        """
        Registers core Forward Chaining rule-based production rules:
        IF quant.downward_pressure AND tracker.negative_news THEN hypothesis(action=SHORT, confidence=0.82)
        """
        self.inference_engine.register_rule(Rule(
            name="downward_pressure_and_negative_news_rule",
            antecedent=lambda f: f.get("quant.downward_pressure") is True and f.get("tracker.negative_news") is True,
            consequent=lambda f: {
                "hypothesis_action": "SHORT",
                "hypothesis_direction": "BEARISH",
                "hypothesis_confidence": 0.82,
                "regime": "MOMENTUM_CONTRACTION",
                "expected_move_pct": round(max(1.2, f.get("quant.volatility", 0.02) * 180), 2)
            },
            weight=1.3,
            tags=["trend", "momentum", "news"]
        ))

        self.inference_engine.register_rule(Rule(
            name="upward_pressure_and_positive_news_rule",
            antecedent=lambda f: f.get("quant.upward_pressure") is True and f.get("tracker.positive_news") is True,
            consequent=lambda f: {
                "hypothesis_action": "BUY",
                "hypothesis_direction": "BULLISH",
                "hypothesis_confidence": 0.85,
                "regime": "MOMENTUM_EXPANSION",
                "expected_move_pct": round(max(1.5, f.get("quant.volatility", 0.02) * 190), 2)
            },
            weight=1.3,
            tags=["trend", "momentum", "news"]
        ))

        self.inference_engine.register_rule(Rule(
            name="oversold_anomaly_reversal_rule",
            antecedent=lambda f: f.get("quant.is_anomaly") is True and f.get("quant.downward_pressure") is True and f.get("tracker.negative_news") is False,
            consequent=lambda f: {
                "hypothesis_action": "BUY",
                "hypothesis_direction": "BULLISH",
                "hypothesis_confidence": 0.72,
                "regime": "EXHAUSTION_REVERSAL",
                "expected_move_pct": round(max(0.8, f.get("quant.volatility", 0.02) * 120), 2)
            },
            weight=1.1,
            tags=["reversion", "anomaly"]
        ))

        self.inference_engine.register_rule(Rule(
            name="high_authenticity_news_catalyst_rule",
            antecedent=lambda f: f.get("tracker.authenticity", 0) > 0.80 and abs(f.get("tracker.sentiment", 0)) > 0.25,
            consequent=lambda f: {
                "hypothesis_action": "BUY" if f.get("tracker.sentiment", 0) > 0 else "SHORT",
                "hypothesis_direction": "BULLISH" if f.get("tracker.sentiment", 0) > 0 else "BEARISH",
                "hypothesis_confidence": round(0.70 + (0.2 * f.get("tracker.authenticity", 0.8)), 2),
                "regime": "NEWS_CATALYST_BREAKOUT",
                "expected_move_pct": round(max(1.0, f.get("quant.volatility", 0.02) * 160), 2)
            },
            weight=1.2,
            tags=["news", "catalyst"]
        ))

    def spawn_dynamic_agent(self, agent_name: str, agent_type: str, custom_config: Dict[str, Any] = None) -> BaseAgent:
        """
        Dynamically synthesize a new agent if the bot deems necessary for better profit
        using the DynamicAgentFactory.
        """
        return self.agent_factory.spawn(agent_name, agent_type, custom_config)

    def upload_tool_or_strategy(self, file_path: str) -> bool:
        """
        Dynamic hot-loader for user-uploaded tools or strategies.
        """
        try:
            module_name = os.path.splitext(os.path.basename(file_path))[0]
            spec = importlib.util.spec_from_file_location(module_name, file_path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Detect if it's a Tool or a Strategy
            loaded = False
            for attr in dir(module):
                obj = getattr(module, attr)
                if isinstance(obj, type):
                    if hasattr(obj, "execute") and attr != "BaseTool":
                        self.toolbox.register_tool(obj())
                        print(f"[BotHangar] Dynamic Tool uploaded and registered: {attr}")
                        loaded = True
                    elif hasattr(obj, "evaluate") and attr != "BaseStrategy":
                        self.toolbox.register_strategy(obj())
                        print(f"[BotHangar] Dynamic Strategy uploaded and registered: {attr}")
                        loaded = True
            return loaded
        except Exception as e:
            print(f"[BotHangar] Failed to upload/load tool from {file_path}: {e}")
            return False

    async def run_bot_cycle(self, ticker: str) -> Dict[str, Any]:
        """
        Executes a complete coordinated multi-agent cycle for a given company/ticker:
        1. QUANT computes mathematical indicators and anomalies
        2. TRACKER gathers pinned news, affiliations, and qualitative data
        3. HYPOTHESIST derives forward-chaining hypothesis
        4. BANKER applies risk management, consults strategies, and executes
        """
        librarian = self.env.knowledgebase_librarian
        history = librarian.get_market_history(ticker, limit=50)

        # 1. QUANT
        quant_result = self.quant.analyze(ticker, history)

        # 2. TRACKER
        tracker_result = self.tracker.track(ticker)

        # 3. HYPOTHESIST (Forward Chaining)
        hypothesis = self.hypothesist.form_hypothesis(quant_result, tracker_result)

        # Check market regime to spawn specialized sub-agents if deemed necessary
        regime = hypothesis.get("fired_rules", [])
        if "oversold_anomaly_reversal_rule" in regime and "auto_reversion_scalper" not in self.custom_agents:
            self.spawn_dynamic_agent("auto_reversion_scalper", "CRASH_DEFENDER")

        # 4. BANKER
        current_price = quant_result.get("current_price", 100.0)
        trade = self.banker.execute_trade_decision(hypothesis, current_price)

        cycle_summary = {
            "ticker": ticker,
            "quant": quant_result,
            "tracker": tracker_result,
            "hypothesis": hypothesis,
            "trade": trade,
            "banker_capital": self.banker.capital,
            "open_positions_count": len(self.banker.open_positions)
        }

        # Check existing open trades for simulated closing / take-profit / stop-loss
        await self._evaluate_open_trades(ticker, current_price)

        return cycle_summary

    async def _evaluate_open_trades(self, ticker: str, current_price: float):
        """Simulates exit rules for open positions on incoming price ticks"""
        open_ids = list(self.banker.open_positions.keys())
        for tid in open_ids:
            trade = self.banker.open_positions.get(tid)
            if not trade or trade["ticker"] != ticker:
                continue

            entry = trade["entry_price"]
            side = trade["side"]
            tp = trade["take_profit_price"]
            sl = trade["stop_loss_price"]

            should_close = False
            if side == "BUY":
                if current_price >= tp or current_price <= sl:
                    should_close = True
            elif side == "SHORT":
                if current_price <= tp or current_price >= sl:
                    should_close = True

            if should_close:
                self.banker.close_trade(tid, current_price)

    def get_status(self) -> Dict[str, Any]:
        return {
            "agents": {
                "QUANT": {
                    "weight": self.quant.experience_weight,
                    "history_count": len(self.quant.history)
                },
                "TRACKER": {
                    "weight": self.tracker.experience_weight,
                    "history_count": len(self.tracker.history)
                },
                "HYPOTHESIST": {
                    "weight": self.hypothesist.experience_weight,
                    "history_count": len(self.hypothesist.history)
                },
                "BANKER": {
                    "weight": self.banker.experience_weight,
                    "capital": self.banker.capital,
                    "open_positions": len(self.banker.open_positions),
                    "closed_trades": len(self.banker.trade_history),
                    "risk_tolerance": self.banker.user_risk_tolerance
                },
                "CRITIC": {
                    "critiques_count": len(self.critic.critiques),
                    "accuracy_matrix": self.critic.accuracy_matrix
                },
                "CUSTOM_AGENTS": [
                    {"name": name, "type": getattr(a, "agent_type", "DYNAMIC"), "config": getattr(a, "custom_config", {})}
                    for name, a in self.custom_agents.items()
                ]
            },
            "toolbox": {
                "tools": self.toolbox.list_tools(),
                "strategies": self.toolbox.list_strategies()
            },
            "rules": [
                {"name": r.name, "weight": r.weight, "tags": r.tags}
                for r in self.inference_engine.rules
            ]
        }

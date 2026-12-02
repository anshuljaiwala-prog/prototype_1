from hangar.agents.bot import BaseAgent
"""
Production-grade Multi-Agent Core:
- QUANT: Arithmetic algorithms, anomalies, MACD, RSI, volatility metrics
- TRACKER: Pinned news toasts, authenticity arbitration, institutional shifts & affiliations
- HYPOTHESIST: Forward chaining inference engine synthesizing directional moves & expected %
- BANKER: Financial executor, risk multiplier, position sizing, connects to strategies
- CRITIC: Post-trade judge, backward chaining root-cause analysis, accuracy matrix calibration
- DYNAMIC AGENT FACTORY: Spawns specialized sub-agents based on market regimes
- EXPERIENCE & WEIGHT CALIBRATION: Reinforcement / penalty updates on rules and agent weights
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
import numpy as np


class CriticAgent(BaseAgent):
    """
    CRITIC - Evaluates trades and prediction accuracy.
    Maintains an Accuracy Matrix and Weight Calibration table per agent and rule.
    When trades lose money, invokes Backward Chaining on InferenceEngine starting with
    goal HypothesisFailed(trade_id) to walk back the causal tree and apply weight updates.
    """
    def __init__(self, hangar):
        super().__init__("CRITIC", hangar)
        self.critiques: List[Dict[str, Any]] = []
        self._evaluated_trade_ids: set = set()
        self.accuracy_matrix = {
            "QUANT": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "TRACKER": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "HYPOTHESIST": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "BANKER": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "RULES": {}
        }

    def evaluate_closed_trade(self, closed_trade: Dict[str, Any]):
        # One evaluation per trade: the learning loop and the on-demand pass both
        # replay recent history, and re-scoring it would inflate every counter.
        trade_id = closed_trade.get("trade_id")
        if trade_id:
            if trade_id in self._evaluated_trade_ids:
                return
            self._evaluated_trade_ids.add(trade_id)

        pnl = closed_trade.get("pnl", 0.0)
        pnl_pct = closed_trade.get("pnl_pct", 0.0)
        hypothesis = closed_trade.get("hypothesis", {})
        ticker = closed_trade.get("ticker", "UNKNOWN")
        fired_rules = hypothesis.get("fired_rules", [])

        librarian = getattr(getattr(self.hangar, "environment", None), "knowledgebase_librarian", None)
        features = hypothesis.get("features") or {
            "quant.volatility": hypothesis.get("volatility", 0.02),
            "tracker.sentiment": hypothesis.get("tracker_sentiment", 0.0),
        }
        if librarian and hasattr(librarian, "record_ml_sample"):
            librarian.record_ml_sample(ticker, features, 1 if pnl >= 0 else 0)
            self.hangar.inference_engine.train_from_samples(librarian.get_ml_samples())

        if pnl >= 0:
            # Positive Reinforcement
            for agent_name in ["QUANT", "TRACKER", "HYPOTHESIST", "BANKER"]:
                self.accuracy_matrix[agent_name]["wins"] += 1
                total = self.accuracy_matrix[agent_name]["wins"] + self.accuracy_matrix[agent_name]["losses"]
                self.accuracy_matrix[agent_name]["accuracy"] = round(self.accuracy_matrix[agent_name]["wins"] / max(1, total), 3)

            for r_name in fired_rules:
                if r_name not in self.accuracy_matrix["RULES"]:
                    self.accuracy_matrix["RULES"][r_name] = {"wins": 0, "losses": 0, "weight": 1.0}
                self.accuracy_matrix["RULES"][r_name]["wins"] += 1
                self.hangar.inference_engine.adjust_rule_weight(r_name, 0.05)

            self.hangar.hypothesist.experience_weight = min(1.5, round(self.hangar.hypothesist.experience_weight + 0.02, 2))
            self.hangar.banker.experience_weight = min(1.5, round(self.hangar.banker.experience_weight + 0.01, 2))
            self.log(f"Trade on {ticker} was profitable (+${pnl:.2f}). Reinforced agent weights.")
            return

        # Trade was a LOSS: Execute backward chaining diagnosis
        for agent_name in ["QUANT", "TRACKER", "HYPOTHESIST", "BANKER"]:
            self.accuracy_matrix[agent_name]["losses"] += 1
            total = self.accuracy_matrix[agent_name]["wins"] + self.accuracy_matrix[agent_name]["losses"]
            self.accuracy_matrix[agent_name]["accuracy"] = round(self.accuracy_matrix[agent_name]["wins"] / max(1, total), 3)

        for r_name in fired_rules:
            if r_name not in self.accuracy_matrix["RULES"]:
                self.accuracy_matrix["RULES"][r_name] = {"wins": 0, "losses": 0, "weight": 1.0}
            self.accuracy_matrix["RULES"][r_name]["losses"] += 1
            self.hangar.inference_engine.adjust_rule_weight(r_name, -0.10)

        engine = self.hangar.inference_engine
        post_mortem_facts = {
            "trade_id": closed_trade.get("trade_id"),
            "ticker": ticker,
            "quant_volatility": hypothesis.get("volatility", 0.02),
            "expected_move_pct": hypothesis.get("expected_move_pct", 1.0),
            "loss_pct": pnl_pct,
            "tracker_sentiment": hypothesis.get("tracker_sentiment", 0.0),
            "hypothesis_direction": hypothesis.get("direction", "NEUTRAL"),
            "hypothesis_action": hypothesis.get("action", "HOLD"),
            "banker_allocation_pct": closed_trade.get("allocated_capital", 1000) / (self.hangar.banker.capital + 1.0),
            "user_max_risk_pct": self.hangar.banker.user_risk_tolerance,
            "fired_rules": fired_rules
        }

        # Invoking Backward Chaining: starts with HypothesisFailed(trade_id)
        findings = engine.backward_chain(f"HypothesisFailed({closed_trade.get('trade_id')})", post_mortem_facts)

        critique_entry = {
            "trade_id": closed_trade.get("trade_id"),
            "ticker": ticker,
            "loss": pnl,
            "loss_pct": pnl_pct,
            "findings": findings,
            "timestamp": datetime.now().isoformat()
        }
        self.critiques.append(critique_entry)

        # Apply calibrated weight penalties based on backward chaining findings
        for f in findings:
            target = f.get("penalize_agent")
            adj = f.get("recommended_weight_adjustment", -0.05)
            if target == "QUANT":
                self.hangar.quant.experience_weight = max(0.3, round(self.hangar.quant.experience_weight + adj, 2))
            elif target == "HYPOTHESIST":
                self.hangar.hypothesist.experience_weight = max(0.3, round(self.hangar.hypothesist.experience_weight + adj, 2))
            elif target == "BANKER":
                self.hangar.banker.experience_weight = max(0.3, round(self.hangar.banker.experience_weight + adj, 2))

        cause_str = findings[0]['cause'] if findings else 'UNIDENTIFIED_MARKET_ANOMALY'
        detail_str = findings[0]['detail'] if findings else 'Market shifted unexpectedly.'
        self.log(f"CRITIQUE on losing trade {closed_trade.get('trade_id')}: {cause_str} - {detail_str}")

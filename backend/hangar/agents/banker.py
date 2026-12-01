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


class BankerAgent(BaseAgent):
    """
    BANKER - Financial executor and risk controller.
    Takes hypothesis from Hypothesist, evaluates volatility, accesses Toolbox strategies,
    allocates trade capital dynamically based on user risk tolerance, and records trades.
    """
    def __init__(self, hangar, initial_capital: float = 100000.0, user_risk_tolerance: float = 0.05):
        super().__init__("BANKER", hangar)
        self.capital = initial_capital
        self.initial_capital = initial_capital
        self.user_risk_tolerance = user_risk_tolerance
        self.open_positions: Dict[str, Any] = {}
        self.trade_history: List[Dict[str, Any]] = []

    def set_risk_tolerance(self, tolerance: float):
        self.user_risk_tolerance = max(0.01, min(0.5, float(tolerance)))
        self.log(f"User risk tolerance set to {self.user_risk_tolerance * 100:.1f}%")

    def execute_trade_decision(self, hypothesis: Dict[str, Any], current_price: float) -> Optional[Dict[str, Any]]:
        ticker = hypothesis["ticker"]
        action = hypothesis.get("action", "HOLD")
        direction = hypothesis.get("direction", "NEUTRAL")
        confidence = hypothesis["confidence"]
        volatility = hypothesis.get("volatility", 0.02)
        toolbox = self.hangar.toolbox

        if action == "HOLD" or direction == "NEUTRAL" or confidence < 0.55:
            self.log(f"Banker passed on {ticker}: Action={action}, Conf={confidence:.2f} < 0.55")
            return None

        # Prevent runaway position accumulation
        if len(self.open_positions) >= 15:
            return None

        # Determine strategy from Toolbox
        breakout = toolbox.get_strategy("momentum_breakout")
        strategy_eval = breakout.evaluate({"volume_spike": False}, hypothesis)

        if strategy_eval.get("action") == "HOLD":
            news_strat = toolbox.get_strategy("news_catalyst")
            strategy_eval = news_strat.evaluate({
                "sentiment_score": hypothesis.get("tracker_sentiment", 0.0),
                "news_authenticity": 0.8
            }, hypothesis)

        strat_action = strategy_eval.get("action", action)
        if strat_action == "HOLD":
            strat_action = action

        # Sizing: Capital * user_risk_tolerance * confidence / volatility
        vol_damping = max(0.5, min(2.0, volatility * 50))
        effective_risk = (self.user_risk_tolerance * self.experience_weight) / vol_damping
        max_capital_for_trade = self.capital * effective_risk
        allocated_capital = round(min(self.capital * 0.35, max(500.0, max_capital_for_trade)), 2)

        if self.capital < allocated_capital:
            self.log(f"Insufficient capital for {ticker}: Have ${self.capital:.2f}, need ${allocated_capital:.2f}")
            return None

        shares = int(allocated_capital / current_price) if current_price > 0 else 0
        if shares == 0:
            return None

        trade_side = "BUY" if (strat_action == "BUY" or direction == "BULLISH") else "SHORT"
        trade_id = f"trd_{ticker}_{int(datetime.now().timestamp())}_{len(self.trade_history)}"

        trade = {
            "trade_id": trade_id,
            "ticker": ticker,
            "side": trade_side,
            "shares": shares,
            "entry_price": current_price,
            "allocated_capital": allocated_capital,
            "status": "OPEN",
            "hypothesis": hypothesis,
            "strategy_used": strategy_eval.get("strategy", "toolbox_momentum_news"),
            "take_profit_price": round(current_price * (1.0 + (hypothesis["expected_move_pct"] / 100.0)), 2) if trade_side == "BUY" else round(current_price * (1.0 - (hypothesis["expected_move_pct"] / 100.0)), 2),
            "stop_loss_price": max(0.01, round(current_price * (1.0 - (hypothesis["expected_move_pct"] * 0.6 / 100.0)), 2)) if trade_side == "BUY" else round(current_price * (1.0 + (hypothesis["expected_move_pct"] * 0.6 / 100.0)), 2),
            "opened_at": datetime.now().isoformat()
        }

        self.capital -= allocated_capital
        self.open_positions[trade_id] = trade
        if getattr(self.hangar, "env", None) and getattr(self.hangar.env, "gatekeeper", None):
            self.hangar.env.gatekeeper.execute_banker_order(trade)
        self.log(f"EXECUTED {trade_side} for {ticker}: {shares} shares @ ${current_price:.2f} (Total: ${allocated_capital:.2f})")
        return trade

    def close_trade(self, trade_id: str, exit_price: float) -> Dict[str, Any]:
        if trade_id not in self.open_positions:
            raise ValueError(f"Trade {trade_id} not found in open positions")

        trade = self.open_positions.pop(trade_id)
        shares = trade["shares"]
        entry_price = trade["entry_price"]
        side = trade["side"]

        if side == "BUY":
            raw_pnl = (exit_price - entry_price) * shares
        else: # SHORT
            raw_pnl = (entry_price - exit_price) * shares

        # Bound single-trade PnL to prevent cross-currency / data outlier runaway
        allocated = trade["allocated_capital"]
        pnl = max(-allocated, min(allocated * 2.0, raw_pnl))

        pnl_pct = (pnl / allocated) * 100.0 if allocated > 0 else 0.0
        returned_capital = allocated + pnl
        self.capital = min(5000000.0, max(0.0, self.capital + returned_capital))

        trade["exit_price"] = exit_price
        trade["pnl"] = round(pnl, 2)
        trade["pnl_pct"] = round(pnl_pct, 2)
        trade["status"] = "CLOSED"
        trade["closed_at"] = datetime.now().isoformat()

        self.trade_history.append(trade)
        if getattr(self.hangar, "env", None) and getattr(self.hangar.env, "trader", None):
            self.hangar.env.trader.log_trade_outcome(trade)
        self.log(f"CLOSED Trade {trade_id} ({trade['ticker']}): Exit=${exit_price:.2f}, PnL=${pnl:.2f} ({pnl_pct:+.2f}%)")

        # Notify CRITIC
        self.hangar.critic.evaluate_closed_trade(trade)
        return trade

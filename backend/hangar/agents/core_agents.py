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

class BaseAgent:
    def __init__(self, name: str, hangar):
        self.name = name
        self.hangar = hangar
        self.experience_weight: float = 1.0
        self.history: List[Dict[str, Any]] = []

    def log(self, message: str):
        print(f"[{self.name}] {message}")


class QuantAgent(BaseAgent):
    """
    QUANT - Arithmetic algorithms, metrics, moving averages, MACD, RSI, volatility,
    and volume/price anomaly detection. Sends quantitative facts to Hypothesist.
    """
    def __init__(self, hangar):
        super().__init__("QUANT", hangar)

    def analyze(self, ticker: str, price_history: List[Dict[str, Any]]) -> Dict[str, Any]:
        prices = [p["price"] for p in price_history]
        volumes = [p.get("volume", 1000) for p in price_history]

        if not prices:
            prices = [100.0]
        if not volumes:
            volumes = [1000.0]

        toolbox = self.hangar.toolbox
        macd_res = toolbox.get_tool("macd_tool").execute({"prices": prices})
        rsi_res = toolbox.get_tool("rsi_tool").execute({"prices": prices})
        anomaly_res = toolbox.get_tool("anomaly_detector_tool").execute({"prices": prices, "volumes": volumes})

        current_price = prices[-1]
        prior_price = prices[0] if len(prices) > 1 else current_price
        progress_pct = ((current_price - prior_price) / prior_price) * 100.0

        downward_pressure = (macd_res["trend"] == "BEARISH" or rsi_res["state"] == "OVERBOUGHT")
        upward_pressure = (macd_res["trend"] == "BULLISH" or rsi_res["state"] == "OVERSOLD")

        quant_verdict = "DOWNWARD_PRESSURE" if downward_pressure else ("UPWARD_PRESSURE" if upward_pressure else "NEUTRAL")

        analysis = {
            "ticker": ticker,
            "current_price": current_price,
            "progress_pct": round(progress_pct, 2),
            "macd": macd_res,
            "rsi": rsi_res,
            "anomaly": anomaly_res,
            "downward_pressure": downward_pressure,
            "upward_pressure": upward_pressure,
            "quant_verdict": quant_verdict,
            "volatility": anomaly_res.get("volatility", 0.02),
            "timestamp": datetime.now().isoformat()
        }
        self.history.append(analysis)
        self.log(f"Analysed {ticker}: Price={current_price:.2f}, Trend={macd_res['trend']}, RSI={rsi_res['rsi']:.1f}, Anomaly={anomaly_res['is_anomaly']}")
        return analysis


class TrackerAgent(BaseAgent):
    """
    TRACKER - Tracks news pins, company affiliation, ownership, institutional shifts,
    and qualitative authenticity matrix data to send to Hypothesist.
    """
    def __init__(self, hangar):
        super().__init__("TRACKER", hangar)

    def track(self, ticker: str) -> Dict[str, Any]:
        librarian = self.hangar.environment.knowledgebase_librarian
        company = librarian.get_company(ticker) or {"ticker": ticker, "name": ticker, "ownership": {}, "affiliation": []}
        pins = librarian.get_company_pins(ticker)

        avg_sentiment = 0.0
        avg_auth = 0.5
        if pins:
            avg_sentiment = float(np.mean([p.get("sentiment_score", 0.0) for p in pins]))
            avg_auth = float(np.mean([p.get("authenticity_score", 0.5) for p in pins]))

        has_negative_news = avg_sentiment < -0.15
        has_positive_news = avg_sentiment > 0.15

        ownership = company.get("ownership") or {}
        institutional_shift = ownership.get("institutional_holders", 0.5)

        tracking_data = {
            "ticker": ticker,
            "company_name": company.get("name"),
            "sector": company.get("sector"),
            "ownership": ownership,
            "affiliation": company.get("affiliation"),
            "institutional_shift": institutional_shift,
            "news_pins_count": len(pins),
            "recent_pins": pins[:5],
            "average_sentiment": round(avg_sentiment, 3),
            "average_authenticity": round(avg_auth, 3),
            "has_negative_news": has_negative_news,
            "has_positive_news": has_positive_news,
            "timestamp": datetime.now().isoformat()
        }
        self.history.append(tracking_data)
        self.log(f"Tracked {ticker}: {len(pins)} pins, AvgSentiment={avg_sentiment:.2f}, Auth={avg_auth:.2f}, NegativeNews={has_negative_news}")
        return tracking_data


class HypothesistAgent(BaseAgent):
    """
    HYPOTHESIST - Uses the forward-chaining rule-based production InferenceEngine.
    Combines facts from QUANT and TRACKER to synthesize directional hypotheses,
    predicted % price movements, and action convictions (e.g. BUY, SHORT, HOLD).
    """
    def __init__(self, hangar):
        super().__init__("HYPOTHESIST", hangar)

    def form_hypothesis(self, quant_data: Dict[str, Any], tracker_data: Dict[str, Any]) -> Dict[str, Any]:
        ticker = quant_data["ticker"]
        engine = self.hangar.inference_engine

        # Aggregate raw facts for Forward Chaining
        initial_facts = {
            "ticker": ticker,
            "quant.downward_pressure": quant_data.get("downward_pressure", False),
            "quant.upward_pressure": quant_data.get("upward_pressure", False),
            "quant.volatility": quant_data.get("volatility", 0.02),
            "quant.is_anomaly": quant_data.get("anomaly", {}).get("is_anomaly", False),
            "tracker.negative_news": tracker_data.get("has_negative_news", False),
            "tracker.positive_news": tracker_data.get("has_positive_news", False),
            "tracker.sentiment": tracker_data.get("average_sentiment", 0.0),
            "tracker.authenticity": tracker_data.get("average_authenticity", 0.5),
            "tracker.institutional_shift": tracker_data.get("institutional_shift", 0.5),
        }

        # Fire Forward Chaining Production Rules
        derived = engine.forward_chain(initial_facts)

        action = derived.get("hypothesis_action", "HOLD")
        confidence = derived.get("hypothesis_confidence", 0.50)
        expected_move_pct = derived.get("expected_move_pct", max(0.5, round(initial_facts["quant.volatility"] * 150, 2)))
        direction = derived.get("hypothesis_direction", "NEUTRAL")
        fired_rules = derived.get("_fired_rules", [])

        # Calibration multiplier from CRITIC
        calibrated_conf = round(min(0.98, max(0.15, confidence * self.experience_weight)), 2)

        hypothesis = {
            "hypothesis_id": f"hyp_{ticker}_{int(datetime.now().timestamp())}",
            "ticker": ticker,
            "action": action, # e.g. "BUY", "SHORT", "HOLD"
            "direction": direction,
            "confidence": calibrated_conf,
            "raw_confidence": confidence,
            "expected_move_pct": round(expected_move_pct, 2),
            "quant_verdict": quant_data.get("quant_verdict"),
            "tracker_sentiment": tracker_data.get("average_sentiment"),
            "volatility": initial_facts["quant.volatility"],
            "fired_rules": fired_rules,
            "timestamp": datetime.now().isoformat(),
            "reasoning": f"Forward Chaining fired {len(fired_rules)} rule(s) ({', '.join(fired_rules) or 'DEFAULT'}). Resulting Action={action}, Conf={calibrated_conf*100:.1f}%, Expected Move={expected_move_pct}%"
        }
        self.history.append(hypothesis)
        self.log(f"Hypothesis for {ticker}: {action} ({direction}) | Conf={calibrated_conf:.2f} | ExpMove={expected_move_pct}% | Rules={fired_rules}")
        return hypothesis


class BankerAgent(BaseAgent):
    """
    BANKER - Financial executor and risk controller.
    Takes hypothesis from Hypothesist, evaluates volatility, accesses Toolbox strategies,
    allocates trade capital dynamically based on user risk tolerance, and records trades.
    """
    def __init__(self, hangar, initial_capital: float = 100000.0, user_risk_tolerance: float = 0.05):
        super().__init__("BANKER", hangar)
        self.capital = initial_capital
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
            "strategy_used": strategy_eval.get("strategy_name", "toolbox_momentum_news"),
            "take_profit_price": round(current_price * (1.0 + (hypothesis["expected_move_pct"] / 100.0)), 2) if trade_side == "BUY" else round(current_price * (1.0 - (hypothesis["expected_move_pct"] / 100.0)), 2),
            "stop_loss_price": round(current_price * (1.0 - (hypothesis["expected_move_pct"] * 0.6 / 100.0)), 2) if trade_side == "BUY" else round(current_price * (1.0 + (hypothesis["expected_move_pct"] * 0.6 / 100.0)), 2),
            "opened_at": datetime.now().isoformat()
        }

        self.capital -= allocated_capital
        self.open_positions[trade_id] = trade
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
            pnl = (exit_price - entry_price) * shares
        else: # SHORT
            pnl = (entry_price - exit_price) * shares

        pnl_pct = (pnl / trade["allocated_capital"]) * 100.0
        returned_capital = trade["allocated_capital"] + pnl
        self.capital += max(0.0, returned_capital)

        trade["exit_price"] = exit_price
        trade["pnl"] = round(pnl, 2)
        trade["pnl_pct"] = round(pnl_pct, 2)
        trade["status"] = "CLOSED"
        trade["closed_at"] = datetime.now().isoformat()

        self.trade_history.append(trade)
        self.log(f"CLOSED Trade {trade_id} ({trade['ticker']}): Exit=${exit_price:.2f}, PnL=${pnl:.2f} ({pnl_pct:+.2f}%)")

        # Notify CRITIC
        self.hangar.critic.evaluate_closed_trade(trade)
        return trade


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
        self.accuracy_matrix = {
            "QUANT": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "TRACKER": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "HYPOTHESIST": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "BANKER": {"wins": 0, "losses": 0, "accuracy": 1.0},
            "RULES": {}
        }

    def evaluate_closed_trade(self, closed_trade: Dict[str, Any]):
        pnl = closed_trade.get("pnl", 0.0)
        pnl_pct = closed_trade.get("pnl_pct", 0.0)
        hypothesis = closed_trade.get("hypothesis", {})
        ticker = closed_trade.get("ticker", "UNKNOWN")
        fired_rules = hypothesis.get("fired_rules", [])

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


class DynamicAgentFactory:
    """
    DYNAMIC AGENT FACTORY: A template-driven agent generator that allows the Bot Hangar
    to spawn specialized sub-agents with customized rule-sets when specific market regimes are detected.
    """
    TEMPLATES = {
        "CRASH_DEFENDER": {
            "role": "Defensive hedging and rapid capital preservation",
            "focus": "volatility_spikes",
            "risk_multiplier": 0.35,
            "strategy": "mean_reversion"
        },
        "MOMENTUM_SCALPER": {
            "role": "High-velocity momentum tracking on confirmed breakouts",
            "focus": "volume_momentum",
            "risk_multiplier": 1.25,
            "strategy": "momentum_breakout"
        },
        "SENTIMENT_ARBITRAGEUR": {
            "role": "Fast reaction to high-authenticity pinned news toasts",
            "focus": "news_shock",
            "risk_multiplier": 1.10,
            "strategy": "news_catalyst"
        }
    }

    def __init__(self, hangar):
        self.hangar = hangar

    def spawn(self, name: str, template_type: str, custom_config: Dict[str, Any] = None) -> BaseAgent:
        template = self.TEMPLATES.get(template_type, {
            "role": "Custom specialized analyst",
            "focus": "general",
            "risk_multiplier": 1.0,
            "strategy": "momentum_breakout"
        })
        agent = BaseAgent(name, self.hangar)
        agent.agent_type = template_type
        agent.custom_config = {**template, **(custom_config or {})}
        self.hangar.custom_agents[name] = agent
        print(f"[DynamicAgentFactory] Spawned specialized sub-agent: '{name}' using template '{template_type}' (Role: {template['role']})")
        return agent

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
            "tracker.debt": tracker_data.get("debt", 0.0),
            "tracker.revenue": tracker_data.get("revenue", 0.0),
        }

        # Fire Forward Chaining Production Rules (+ hybrid ML if active)
        derived = engine.forward_chain(initial_facts)

        action = derived.get("hypothesis_action", "HOLD")
        confidence = derived.get("hypothesis_confidence", 0.50)
        if derived.get("ml_active"):
            confidence = round(0.5 * confidence + 0.5 * float(derived.get("ml_confidence", confidence)), 4)
        expected_move_pct = min(25.0, max(0.5, round(derived.get("expected_move_pct", initial_facts["quant.volatility"] * 150), 2)))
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
            "features": initial_facts,
            "ml_active": derived.get("ml_active", False),
            "fired_rules": fired_rules,
            "timestamp": datetime.now().isoformat(),
            "reasoning": f"Forward Chaining fired {len(fired_rules)} rule(s) ({', '.join(fired_rules) or 'DEFAULT'}). Resulting Action={action}, Conf={calibrated_conf*100:.1f}%, Expected Move={expected_move_pct}%"
        }
        self.history.append(hypothesis)
        self.log(f"Hypothesis for {ticker}: {action} ({direction}) | Conf={calibrated_conf:.2f} | ExpMove={expected_move_pct}% | Rules={fired_rules}")
        return hypothesis

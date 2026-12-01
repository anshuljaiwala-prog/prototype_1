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

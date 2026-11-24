"""
Quantitative, Technical, and Anomaly Detection Tools for the Toolbox.
"""
import numpy as np
from typing import Dict, Any, List

class BaseTool:
    name: str = "base_tool"
    description: str = "Base analytical tool"

    def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

class MovingAverageConvergenceDivergenceTool(BaseTool):
    name = "macd_tool"
    description = "Calculates MACD, Signal Line, and Histogram for trend confirmation."

    def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        prices = params.get("prices", [])
        if len(prices) < 26:
            return {"macd": 0.0, "signal": 0.0, "hist": 0.0, "trend": "NEUTRAL"}
        
        arr = np.array(prices, dtype=float)
        # Simple exponential moving averages
        def ema(data, period):
            alpha = 2 / (period + 1)
            res = [data[0]]
            for val in data[1:]:
                res.append(alpha * val + (1 - alpha) * res[-1])
            return np.array(res)

        ema12 = ema(arr, 12)
        ema26 = ema(arr, 26)
        macd_line = ema12 - ema26
        signal_line = ema(macd_line, 9)
        hist = macd_line[-1] - signal_line[-1]

        trend = "BULLISH" if hist > 0 else "BEARISH"
        return {
            "macd": round(float(macd_line[-1]), 4),
            "signal": round(float(signal_line[-1]), 4),
            "hist": round(float(hist), 4),
            "trend": trend
        }

class RelativeStrengthIndexTool(BaseTool):
    name = "rsi_tool"
    description = "Calculates 14-period Relative Strength Index (RSI)."

    def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        prices = params.get("prices", [])
        if len(prices) < 15:
            return {"rsi": 50.0, "state": "BALANCED"}
        
        diffs = np.diff(prices)
        gains = np.maximum(diffs, 0)
        losses = np.maximum(-diffs, 0)

        avg_gain = np.mean(gains[-14:])
        avg_loss = np.mean(losses[-14:])

        if avg_loss == 0:
            rsi = 100.0
        else:
            rs = avg_gain / avg_loss
            rsi = 100.0 - (100.0 / (1.0 + rs))

        state = "OVERBOUGHT" if rsi >= 70 else ("OVERSOLD" if rsi <= 30 else "NEUTRAL")
        return {
            "rsi": round(float(rsi), 2),
            "state": state
        }

class VolatilityAndAnomalyDetectorTool(BaseTool):
    name = "anomaly_detector_tool"
    description = "Identifies sudden volume surges, Z-score price anomalies, and volatility spikes."

    def execute(self, params: Dict[str, Any]) -> Dict[str, Any]:
        prices = params.get("prices", [])
        volumes = params.get("volumes", [])

        if len(prices) < 10:
            return {"is_anomaly": False, "z_score": 0.0, "volatility": 0.01}

        prices_arr = np.array(prices, dtype=float)
        mean_p = np.mean(prices_arr)
        std_p = np.std(prices_arr) or 0.0001
        cur_p = prices_arr[-1]
        z_score = (cur_p - mean_p) / std_p

        pct_changes = np.abs(np.diff(prices_arr) / prices_arr[:-1])
        volatility = float(np.std(pct_changes)) if len(pct_changes) > 0 else 0.01

        is_volume_anomaly = False
        if len(volumes) >= 10:
            vol_arr = np.array(volumes, dtype=float)
            avg_vol = np.mean(vol_arr[:-1]) or 1.0
            if vol_arr[-1] > (avg_vol * 2.5):
                is_volume_anomaly = True

        is_anomaly = abs(z_score) > 2.0 or is_volume_anomaly

        return {
            "is_anomaly": bool(is_anomaly),
            "z_score": round(float(z_score), 2),
            "volatility": round(volatility, 4),
            "volume_spike": is_volume_anomaly,
            "anomaly_type": "HIGH_VOLATILITY_SURGE" if is_anomaly else "NORMAL"
        }

"""
Trading Strategies for the Toolbox:
- MomentumBreakoutStrategy
- MeanReversionStrategy
- NewsCatalystStrategy
"""
from typing import Dict, Any

class BaseStrategy:
    name: str = "base_strategy"
    description: str = "Base trading strategy"

    def evaluate(self, market_data: Dict[str, Any], hypothesis: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError

class MomentumBreakoutStrategy(BaseStrategy):
    name = "momentum_breakout"
    description = "Trades in the direction of strong upward/downward momentum when volume confirms."

    def evaluate(self, market_data: Dict[str, Any], hypothesis: Dict[str, Any]) -> Dict[str, Any]:
        direction = hypothesis.get("direction", "NEUTRAL")
        confidence = hypothesis.get("confidence", 0.5)
        expected_move = hypothesis.get("expected_move_pct", 1.0)
        vol_spike = market_data.get("volume_spike", False)

        if direction == "BULLISH" and confidence >= 0.65:
            return {
                "action": "BUY",
                "strategy": self.name,
                "confidence": confidence,
                "target_gain_pct": expected_move * 1.5,
                "stop_loss_pct": expected_move * 0.7,
                "rationale": f"Bullish breakout confirmed with confidence {confidence:.2f}"
            }
        elif direction == "BEARISH" and confidence >= 0.65:
            return {
                "action": "SELL",
                "strategy": self.name,
                "confidence": confidence,
                "target_gain_pct": expected_move * 1.5,
                "stop_loss_pct": expected_move * 0.7,
                "rationale": f"Bearish breakdown confirmed with confidence {confidence:.2f}"
            }

        return {"action": "HOLD", "strategy": self.name, "confidence": confidence, "rationale": "Insufficient momentum"}

class MeanReversionStrategy(BaseStrategy):
    name = "mean_reversion"
    description = "Takes counter-trend positions when RSI is extreme and hypothesis confirms exhaustion."

    def evaluate(self, market_data: Dict[str, Any], hypothesis: Dict[str, Any]) -> Dict[str, Any]:
        rsi = market_data.get("rsi", 50.0)
        z_score = market_data.get("z_score", 0.0)

        if rsi >= 75 and z_score > 2.0:
            return {
                "action": "SELL",
                "strategy": self.name,
                "confidence": 0.72,
                "target_gain_pct": 2.5,
                "stop_loss_pct": 1.5,
                "rationale": f"Extreme overbought (RSI={rsi}, Z={z_score}); expecting mean-reversion pull-back"
            }
        elif rsi <= 25 and z_score < -2.0:
            return {
                "action": "BUY",
                "strategy": self.name,
                "confidence": 0.75,
                "target_gain_pct": 2.8,
                "stop_loss_pct": 1.6,
                "rationale": f"Extreme oversold (RSI={rsi}, Z={z_score}); expecting mean-reversion bounce"
            }

        return {"action": "HOLD", "strategy": self.name, "confidence": 0.5, "rationale": "No statistical exhaustion"}

class NewsCatalystStrategy(BaseStrategy):
    name = "news_catalyst"
    description = "Leverages high-authenticity toast news pins and sentiment shifts."

    def evaluate(self, market_data: Dict[str, Any], hypothesis: Dict[str, Any]) -> Dict[str, Any]:
        news_sentiment = market_data.get("sentiment_score", 0.0)
        auth = market_data.get("news_authenticity", 0.5)

        if auth >= 0.80 and news_sentiment > 0.4:
            return {
                "action": "BUY",
                "strategy": self.name,
                "confidence": min(0.95, auth * 0.9),
                "target_gain_pct": 3.5,
                "stop_loss_pct": 1.8,
                "rationale": f"High authenticity ({auth:.2f}) bullish catalyst with sentiment {news_sentiment:.2f}"
            }
        elif auth >= 0.80 and news_sentiment < -0.4:
            return {
                "action": "SELL",
                "strategy": self.name,
                "confidence": min(0.95, auth * 0.9),
                "target_gain_pct": 3.5,
                "stop_loss_pct": 1.8,
                "rationale": f"High authenticity ({auth:.2f}) bearish catalyst with sentiment {news_sentiment:.2f}"
            }

        return {"action": "HOLD", "strategy": self.name, "confidence": 0.5, "rationale": "News catalyst not strong enough"}

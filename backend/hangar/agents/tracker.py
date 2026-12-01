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


_PLAN_KEYWORDS = ("plan", "guidance", "forecast", "expand", "launch", "acquire", "revenue", "roadmap")


class TrackerAgent(BaseAgent):
    """
    TRACKER - Tracks news pins, company affiliation, ownership, people opinion,
    debt, revenue, and future revenue-affecting plans for companies in the market.
    """
    def __init__(self, hangar):
        super().__init__("TRACKER", hangar)

    @staticmethod
    def _extract_future_plans(company: Dict[str, Any], pins: List[Dict[str, Any]]) -> List[str]:
        plans = list(company.get("future_plans") or []) if isinstance(company.get("future_plans"), list) else []
        for pin in pins:
            text = str(pin.get("summary") or pin.get("headline") or pin.get("title") or "").strip()
            if text and any(k in text.lower() for k in _PLAN_KEYWORDS) and text not in plans:
                plans.append(text)
        return plans

    def track(self, ticker: str) -> Dict[str, Any]:
        librarian = self.hangar.environment.knowledgebase_librarian
        company = librarian.get_company(ticker) or {
            "ticker": ticker,
            "name": ticker,
            "ownership": {},
            "affiliation": [],
            "debt": 0.0,
            "revenue": 0.0,
            "future_plans": [],
        }
        pins = librarian.get_company_pins(ticker)

        avg_sentiment = 0.0
        avg_auth = 0.5
        if pins:
            avg_sentiment = float(np.mean([p.get("sentiment_score", 0.0) for p in pins]))
            avg_auth = float(np.mean([p.get("authenticity_score", 0.5) for p in pins]))

        has_negative_news = avg_sentiment < -0.15
        has_positive_news = avg_sentiment > 0.15
        opinion_label = "BULLISH" if has_positive_news else ("BEARISH" if has_negative_news else "NEUTRAL")

        ownership = company.get("ownership") or {}
        institutional_shift = ownership.get("institutional_holders", 0.5) if isinstance(ownership, dict) else 0.5
        future_plans = self._extract_future_plans(company, pins)

        tracking_data = {
            "ticker": ticker,
            "company_name": company.get("name"),
            "sector": company.get("sector"),
            "owner": ownership,
            "ownership": ownership,
            "affiliation": company.get("affiliation"),
            "institutional_shift": institutional_shift,
            "news": pins[:5],
            "news_pins_count": len(pins),
            "recent_pins": pins[:5],
            "people_opinion": {
                "label": opinion_label,
                "sentiment_score": round(avg_sentiment, 3),
                "authenticity_score": round(avg_auth, 3),
            },
            "debt": float(company.get("debt") or 0.0),
            "revenue": float(company.get("revenue") or 0.0),
            "future_plans": future_plans,
            "average_sentiment": round(avg_sentiment, 3),
            "average_authenticity": round(avg_auth, 3),
            "has_negative_news": has_negative_news,
            "has_positive_news": has_positive_news,
            "timestamp": datetime.now().isoformat(),
        }
        self.history.append(tracking_data)
        self.log(f"Tracked {ticker}: {len(pins)} pins, Opinion={opinion_label} ({avg_sentiment:.2f}), Debt={tracking_data['debt']}, Revenue={tracking_data['revenue']}")
        return tracking_data

    def track_all(self) -> List[Dict[str, Any]]:
        """Gather tracking intelligence for every company stored in the market KnowledgeBase."""
        librarian = self.hangar.environment.knowledgebase_librarian
        companies = librarian.get_all_companies()
        return [self.track(c["ticker"]) for c in companies if c.get("ticker")]

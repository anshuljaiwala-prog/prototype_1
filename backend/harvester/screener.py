"""
Screener:
Acts as a filter to tag data based on authenticity and prevents duplicate or low-credibility data from entering.
"""
from typing import Dict, Any, Optional

AUTHENTICITY_TIERS = {
    "sec_edgar": 1.0,
    "direct_exchange": 0.98,
    "nasdaq_official": 0.95,
    "reuters": 0.90,
    "bloomberg": 0.90,
    "yfinance_official": 0.85,
    "ap_news": 0.85,
    "financial_times": 0.85,
    "marketwatch": 0.75,
    "seeking_alpha": 0.65,
    "social_sentiment": 0.40,
    "unverified_web": 0.30
}

class Screener:
    def __init__(self, min_authenticity_threshold: float = 0.3):
        self.min_authenticity_threshold = min_authenticity_threshold

    def calculate_authenticity(self, source: str, raw_score: Optional[float] = None) -> float:
        if raw_score is not None:
            return max(0.0, min(1.0, float(raw_score)))
        source_key = source.lower().replace(" ", "_")
        for key, val in AUTHENTICITY_TIERS.items():
            if key in source_key:
                return val
        return 0.5 # Default medium confidence

    def screen_company_payload(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        ticker = payload.get("ticker", "").strip().upper()
        if not ticker:
            return None
        
        name = payload.get("name", ticker).strip()
        sector = payload.get("sector", "General")
        source = payload.get("source", "unverified_web")
        auth_score = self.calculate_authenticity(source, payload.get("authenticity_score"))

        if auth_score < self.min_authenticity_threshold:
            print(f"[Screener] Dropping payload for {ticker}: Authenticity {auth_score:.2f} below threshold {self.min_authenticity_threshold}")
            return None

        return {
            "ticker": ticker,
            "name": name,
            "sector": sector,
            "ownership": payload.get("ownership", {}),
            "affiliation": payload.get("affiliation", []),
            "authenticity_score": auth_score,
            "source": source
        }

    def screen_news_payload(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        ticker = payload.get("ticker", "").strip().upper()
        title = payload.get("title", "").strip()
        if not ticker or not title:
            return None

        source = payload.get("source", "unverified_web")
        auth_score = self.calculate_authenticity(source, payload.get("authenticity_score"))
        if auth_score < self.min_authenticity_threshold:
            print(f"[Screener] Dropping news '{title[:30]}...' for {ticker}: Low authenticity ({auth_score:.2f})")
            return None

        # Basic sentiment heuristic if not provided
        sentiment = payload.get("sentiment_score")
        if sentiment is None:
            text = f"{title} {payload.get('content', '')}".lower()
            pos_words = ["surge", "jump", "beat", "record", "profit", "bull", "upgrade", "outperform", "growth", "breakthrough"]
            neg_words = ["plunge", "drop", "miss", "loss", "bear", "downgrade", "probe", "investigation", "lawsuit", "decline", "warn"]
            score = 0.0
            for w in pos_words:
                if w in text:
                    score += 0.2
            for w in neg_words:
                if w in text:
                    score -= 0.2
            sentiment = max(-1.0, min(1.0, score))

        return {
            "ticker": ticker,
            "title": title,
            "content": payload.get("content", ""),
            "url": payload.get("url", ""),
            "source": source,
            "authenticity_score": auth_score,
            "sentiment_score": float(sentiment)
        }

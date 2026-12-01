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
        self._inflight_scores: Dict[str, float] = {}

    def compute_ingestion_authenticity(self, payload: Dict[str, Any]) -> float:
        """Ingestion authenticity factor: source tier + schema completeness."""
        base = self.calculate_authenticity(payload.get("source", "unverified_web"), payload.get("authenticity_score"))
        required = ("ticker", "source")
        completeness = sum(1 for k in required if payload.get(k)) / len(required)
        return round(min(1.0, (0.8 * base) + (0.2 * completeness)), 4)

    def check_import_duplicate(self, key: str, payload: Dict[str, Any]) -> bool:
        """
        Check in-flight import duplicates. If duplicate, keep whichever has higher
        ingestion authenticity; return True if incoming should be kept, False if dropped.
        """
        score = self.compute_ingestion_authenticity(payload)
        existing = self._inflight_scores.get(key)
        if existing is not None and score <= existing:
            return False
        self._inflight_scores[key] = score
        return True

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

    def screen_telemetry_payload(self, ticker: str, price: float, volume: float = 0.0, high: float = 0.0, low: float = 0.0, change: float = 0.0, source: str = "direct_exchange") -> Optional[Dict[str, Any]]:
        """
        Validates, sanitizes, and bounds incoming market telemetry ticks before storage or event publishing.
        Rejects NaN, non-positive prices, malformed tickers, and inverted high/low bounds.
        """
        import math
        cleaned_ticker = str(ticker).strip().upper()
        if not cleaned_ticker or len(cleaned_ticker) > 16 or not cleaned_ticker.replace("-", "").replace(".", "").isalnum():
            return None

        try:
            p = float(price)
            v = float(volume)
            h = float(high) if high else p
            l = float(low) if low else p
            c = float(change)
        except (ValueError, TypeError):
            return None

        if math.isnan(p) or math.isinf(p) or p <= 0:
            return None
        if math.isnan(v) or math.isinf(v) or v < 0:
            v = 0.0
        if math.isnan(c) or math.isinf(c):
            c = 0.0

        # Ensure high >= price >= low
        h = max(h, p)
        l = min(l, p)
        if l <= 0:
            l = round(p * 0.99, 2)

        auth_score = self.calculate_authenticity(source)

        return {
            "ticker": cleaned_ticker,
            "price": round(p, 4),
            "volume": round(v, 2),
            "high": round(h, 4),
            "low": round(l, 4),
            "change": round(c, 4),
            "source": source,
            "authenticity_score": auth_score
        }

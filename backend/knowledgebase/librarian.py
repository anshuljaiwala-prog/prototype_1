"""
Librarian - acts as an inference and consistency engine for KnowledgeBase.
"""
import sqlite3
import hashlib
import json
from datetime import datetime
from typing import Dict, Any, List, Optional

from knowledgebase.schema import KnowledgeBase
from knowledgebase.osint_repo import OsintRepository

class Librarian:
    """
    Maintains the KnowledgeBase:
    - Deduplicates records
    - Resolves conflicts: higher authenticity score replaces lower authenticity score
    - Pinned toast articles management
    """
    def __init__(self, kb: KnowledgeBase, event_bus=None):
        self.kb = kb
        self.event_bus = event_bus
        self._osint = OsintRepository(kb)

    def hash_payload(self, content: str) -> str:
        return hashlib.sha256(content.strip().encode("utf-8")).hexdigest()

    def update_company(
        self,
        ticker: str,
        name: str,
        sector: str,
        ownership: Any,
        affiliation: Any,
        authenticity_score: float,
        debt: Optional[float] = None,
        revenue: Optional[float] = None,
        future_plans: Any = None,
    ) -> bool:
        """
        Only update company record if new authenticity_score >= existing authenticity_score.
        """
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT authenticity_score FROM companies WHERE ticker = ?", (ticker,))
        row = c.fetchone()

        ownership_str = json.dumps(ownership) if isinstance(ownership, (dict, list)) else str(ownership or "")
        affiliation_str = json.dumps(affiliation) if isinstance(affiliation, (dict, list)) else str(affiliation or "")
        plans_str = json.dumps(future_plans) if isinstance(future_plans, (dict, list)) else str(future_plans or "[]")
        debt_val = float(debt) if debt is not None else 0.0
        revenue_val = float(revenue) if revenue is not None else 0.0

        now = datetime.now().isoformat()

        if row is not None:
            existing_score = row["authenticity_score"]
            if authenticity_score < existing_score:
                print(f"[Librarian] Rejected update for {ticker}: Incoming score {authenticity_score} < existing {existing_score}")
                conn.close()
                return False
            
            c.execute("""
                UPDATE companies 
                SET name = ?, sector = ?, ownership = ?, affiliation = ?, debt = ?, revenue = ?, future_plans = ?, authenticity_score = ?, last_updated = ?
                WHERE ticker = ?
            """, (name, sector, ownership_str, affiliation_str, debt_val, revenue_val, plans_str, authenticity_score, now, ticker))
        else:
            c.execute("""
                INSERT INTO companies (ticker, name, sector, ownership, affiliation, debt, revenue, future_plans, authenticity_score, last_updated)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (ticker, name, sector, ownership_str, affiliation_str, debt_val, revenue_val, plans_str, authenticity_score, now))

        conn.commit()
        conn.close()

        if self.event_bus:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self.event_bus.publish("company:updated", {
                        "ticker": ticker,
                        "name": name,
                        "authenticity_score": authenticity_score
                    }))
            except Exception:
                pass
        return True

    def pin_news_toast(self, ticker: str, title: str, content: str, url: str, source: str, authenticity_score: float, sentiment_score: float = 0.0) -> Optional[str]:
        """
        Pins news article about the company to a toast in the knowledgebase.
        Filters out duplicate news via SHA256 content_hash.
        Replaces existing pin if new version has higher authenticity score.
        """
        hash_val = self.hash_payload(f"{title}_{content}_{url}")
        conn = self.kb.get_news_connection()
        c = conn.cursor()

        c.execute("SELECT id, authenticity_score FROM news_pins WHERE content_hash = ?", (hash_val,))
        existing = c.fetchone()

        now = datetime.now().isoformat()

        if existing is not None:
            if authenticity_score > existing["authenticity_score"]:
                # Replace with more authentic source
                c.execute("""
                    UPDATE news_pins
                    SET title = ?, content = ?, source = ?, authenticity_score = ?, sentiment_score = ?, pinned_at = ?
                    WHERE id = ?
                """, (title, content, source, authenticity_score, sentiment_score, now, existing["id"]))
                conn.commit()
                conn.close()
                return existing["id"]
            else:
                conn.close()
                return None # Duplicate and lower/equal authenticity

        # Insert new pin
        pin_id = f"pin_{hash_val[:12]}"
        c.execute("""
            INSERT INTO news_pins (id, ticker, title, content, url, source, authenticity_score, sentiment_score, pinned_at, content_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (pin_id, ticker, title, content, url, source, authenticity_score, sentiment_score, now, hash_val))

        conn.commit()
        conn.close()

        if self.event_bus:
            import asyncio
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    loop.create_task(self.event_bus.publish("news:pinned", {
                        "id": pin_id,
                        "ticker": ticker,
                        "title": title,
                        "sentiment_score": sentiment_score,
                        "authenticity_score": authenticity_score
                    }))
            except Exception:
                pass

        return pin_id

    def record_market_telemetry(self, ticker: str, price: float, volume: float = 0.0, high_24h: float = 0.0, low_24h: float = 0.0, change_pct: float = 0.0, authenticity_score: float = 0.9):
        conn = self.kb.get_telemetry_connection()
        c = conn.cursor()
        now = datetime.now().isoformat()
        c.execute("""
            INSERT INTO market_telemetry (ticker, price, volume, high_24h, low_24h, change_pct, timestamp, authenticity_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (ticker, price, volume, high_24h, low_24h, change_pct, now, authenticity_score))
        conn.commit()
        conn.close()

    @staticmethod
    def _deserialize_company(row: Any) -> Dict[str, Any]:
        res = dict(row)
        for field in ("ownership", "affiliation", "future_plans"):
            raw = res.get(field)
            if isinstance(raw, str):
                try:
                    res[field] = json.loads(raw)
                except Exception:
                    pass
        return res

    def get_company(self, ticker: str) -> Optional[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM companies WHERE ticker = ?", (ticker,))
        row = c.fetchone()
        conn.close()
        if not row:
            return None
        return self._deserialize_company(row)

    def get_all_companies(self) -> List[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM companies ORDER BY ticker ASC")
        rows = c.fetchall()
        conn.close()
        return [self._deserialize_company(r) for r in rows]

    def get_company_pins(self, ticker: str) -> List[Dict[str, Any]]:
        conn = self.kb.get_news_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM news_pins WHERE ticker = ? ORDER BY pinned_at DESC", (ticker,))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_all_pins(self, limit: int = 50) -> List[Dict[str, Any]]:
        conn = self.kb.get_news_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM news_pins ORDER BY pinned_at DESC LIMIT ?", (limit,))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_market_history(self, ticker: str, limit: int = 100) -> List[Dict[str, Any]]:
        conn = self.kb.get_telemetry_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM market_telemetry WHERE ticker = ? ORDER BY timestamp DESC LIMIT ?", (ticker, limit))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in reversed(rows)]

    # Historic Candlestick Bars Methods
    def save_historic_bars(self, bars: List[Dict[str, Any]]) -> int:
        if not bars:
            return 0
        conn = self.kb.get_historic_connection()
        c = conn.cursor()
        now = datetime.now().isoformat()
        inserted = 0
        for b in bars:
            c.execute("""
                INSERT OR REPLACE INTO historic_bars (symbol, tf, t, o, h, l, c, v, source, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                b.get("symbol"),
                b.get("tf", "1m"),
                int(b.get("t", 0)),
                float(b.get("o", 0.0)),
                float(b.get("h", 0.0)),
                float(b.get("l", 0.0)),
                float(b.get("c", 0.0)),
                float(b.get("v", 0.0)),
                b.get("source", "exchange"),
                now
            ))
            inserted += 1
        conn.commit()
        conn.close()
        return inserted

    def get_historic_bars(self, symbol: str, tf: str = "1m", limit: int = 500) -> List[Dict[str, Any]]:
        conn = self.kb.get_historic_connection()
        c = conn.cursor()
        c.execute("""
            SELECT symbol, tf, t, o, h, l, c, v, source 
            FROM historic_bars 
            WHERE symbol = ? AND tf = ? 
            ORDER BY t ASC 
            LIMIT ?
        """, (symbol, tf, limit))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # Tools Configuration Methods
    def save_tool(self, key: str, name: str, category: str, parameters: Any, enabled: bool = True) -> None:
        conn = self.kb.get_tools_connection()
        c = conn.cursor()
        param_str = json.dumps(parameters) if isinstance(parameters, (dict, list)) else str(parameters or "{}")
        now = datetime.now().isoformat()
        c.execute("""
            INSERT OR REPLACE INTO tools (key, name, category, parameters, enabled, last_updated)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (key, name, category, param_str, 1 if enabled else 0, now))
        conn.commit()
        conn.close()

    def get_all_tools(self) -> List[Dict[str, Any]]:
        conn = self.kb.get_tools_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM tools ORDER BY key ASC")
        rows = c.fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            d["enabled"] = bool(d["enabled"])
            try:
                d["parameters"] = json.loads(d["parameters"])
            except Exception:
                pass
            results.append(d)
        return results

    # App State Methods (replaces frontend IndexedDB state)
    def save_app_state(self, state_id: str, state_dict: Dict[str, Any]) -> None:
        conn = self.kb.get_connection()
        c = conn.cursor()
        now = datetime.now().isoformat()
        c.execute("""
            INSERT OR REPLACE INTO app_state (id, state_json, updated_at)
            VALUES (?, ?, ?)
        """, (state_id, json.dumps(state_dict), now))
        conn.commit()
        conn.close()

    def get_app_state(self, state_id: str = "main") -> Optional[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT state_json FROM app_state WHERE id = ?", (state_id,))
        row = c.fetchone()
        conn.close()
        if row and row["state_json"]:
            try:
                return json.loads(row["state_json"])
            except Exception:
                return None
        return None

    def store_osint_company(self, data: Dict[str, Any]) -> None:
        return self._osint.store_osint_company(data)

    def store_osint_ownership(self, ticker: str, ownership_list: List[Dict[str, Any]]) -> None:
        return self._osint.store_osint_ownership(ticker, ownership_list)

    def store_osint_governance(self, ticker: str, governance_list: List[Dict[str, Any]]) -> None:
        return self._osint.store_osint_governance(ticker, governance_list)

    def store_osint_filing(self, ticker: str, filing: Dict[str, Any]) -> None:
        return self._osint.store_osint_filing(ticker, filing)

    def record_ml_sample(self, ticker: str, features: Dict[str, Any], outcome: int) -> None:
        """Persist a labeled closed-trade feature vector for InferenceEngine ML training."""
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute(
            "INSERT INTO ml_training_samples (ticker, features_json, outcome, created_at) VALUES (?, ?, ?, ?)",
            (ticker, json.dumps(features), int(outcome), datetime.now().isoformat()),
        )
        conn.commit()
        conn.close()

    def get_ml_samples(self, limit: int = 200) -> List[Dict[str, Any]]:
        """Fetch the latest bounded window of labeled ML training samples."""
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute(
            "SELECT ticker, features_json, outcome FROM ml_training_samples ORDER BY id DESC LIMIT ?",
            (int(limit),),
        )
        rows = c.fetchall()
        conn.close()
        samples = []
        for r in reversed(rows):
            try:
                samples.append({
                    "ticker": r["ticker"],
                    "features": json.loads(r["features_json"]),
                    "outcome": int(r["outcome"]),
                })
            except Exception:
                continue
        return samples

    def get_company_osint(self, ticker: str) -> Dict[str, Any]:
        return self._osint.get_company_osint(ticker)

    def route_osint_enrichment(self, ticker: str, payload: Dict[str, Any]) -> str:
        """
        Route OSINT enrichment data to the appropriate target DB
        (news.db, announcements.db, historic.db, or company.db).
        """
        kind = str(payload.get("type") or payload.get("kind") or "").lower()
        if kind in ("news", "article", "pin"):
            return "news.db"
        if kind in ("filing", "10-q", "10-k", "announcement", "13f"):
            self._osint.store_osint_filing(ticker, payload)
            return "announcements.db"
        if kind in ("historic", "event", "bar"):
            return "historic.db"
        self._osint.store_osint_company({**payload, "ticker": ticker})
        self.scan_all_databases(trigger=f"osint:{ticker}")
        return "company.db"

    def scan_all_databases(self, trigger: str = "ingest") -> Dict[str, Any]:
        """Scans all unified databases (knowledgebase.db, bots.db, connections.db) on new data."""
        summary: Dict[str, Any] = {"trigger": trigger, "databases": {}}
        conn = self.kb.get_connection()
        try:
            c = conn.cursor()
            kb_counts = {}
            table_queries = {
                "companies": "SELECT COUNT(*) FROM companies",
                "news_pins": "SELECT COUNT(*) FROM news_pins",
                "market_telemetry": "SELECT COUNT(*) FROM market_telemetry",
                "historic_bars": "SELECT COUNT(*) FROM historic_bars",
                "tools": "SELECT COUNT(*) FROM tools",
                "osint_companies": "SELECT COUNT(*) FROM osint_companies",
            }
            for table, sql in table_queries.items():
                c.execute(sql)
                kb_counts[table] = c.fetchone()[0]
            summary["databases"][self.kb.db_path] = kb_counts
        finally:
            conn.close()

        summary["databases"][self.kb.bots.db_path] = {"bots": len(self.kb.bots.get_all_bots())}
        summary["databases"][self.kb.connections.db_path] = {"connections": len(self.kb.connections.get_all_connections())}
        return summary

"""
Librarian - acts as an inference and consistency engine for KnowledgeBase.
Handles:
1. Deduplication (cryptographic hash matching).
2. Authenticity arbitration (only more authentic data replaces less authentic data).
3. Pinning news toast articles to company records.
4. Affiliation and ownership graph management.
"""
import sqlite3
import hashlib
import json
import os
from datetime import datetime
from typing import Dict, Any, List, Optional

from knowledgebase.bot_db import BotDatabase
from knowledgebase.connection_db import ConnectionDatabase

class KnowledgeBase:
    """
    Unified KnowledgeBase Architecture:
    Integrates all platform databases through a single coordinated interface:
      - Primary KnowledgeBase: data/knowledgebase.db (companies, historic_bars, tools, app_state, market_telemetry, and segregated OSINT intelligence)
      - Bot Deployments: data/bots.db (bot states, paper wallets, allocations)
      - Connections & Credentials: data/connections.db (API keys, WebSocket streams)
    """
    def __init__(self, 
                 trading_db_path: str = "data/knowledgebase.db",
                 bot_db_path: str = "data/bots.db",
                 connection_db_path: str = "data/connections.db"):
        self.db_path = trading_db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

        # Integrated sub-databases (unified in KnowledgeBase)
        self.bots = BotDatabase(db_path=bot_db_path)
        self.connections = ConnectionDatabase(db_path=connection_db_path)

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self.get_connection()
        c = conn.cursor()
        
        # Companies table
        c.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                ticker TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                sector TEXT,
                ownership TEXT,       -- JSON string of major holders/ownership breakdown
                affiliation TEXT,     -- JSON string of partners, subsidiaries, affiliations
                authenticity_score REAL DEFAULT 0.5,
                last_updated TIMESTAMP
            )
        """)

        # News pins (toast pins attached to company)
        c.execute("""
            CREATE TABLE IF NOT EXISTS news_pins (
                id TEXT PRIMARY KEY,
                ticker TEXT NOT NULL,
                title TEXT NOT NULL,
                content TEXT,
                url TEXT,
                source TEXT,
                authenticity_score REAL DEFAULT 0.5,
                sentiment_score REAL DEFAULT 0.0,
                pinned_at TIMESTAMP,
                content_hash TEXT UNIQUE,
                FOREIGN KEY (ticker) REFERENCES companies(ticker)
            )
        """)

        # Market prices / telemetry
        c.execute("""
            CREATE TABLE IF NOT EXISTS market_telemetry (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                price REAL NOT NULL,
                volume REAL,
                high_24h REAL,
                low_24h REAL,
                change_pct REAL,
                timestamp TIMESTAMP,
                authenticity_score REAL DEFAULT 0.8
            )
        """)

        # Historic Candlestick Bars (OHLCV)
        c.execute("""
            CREATE TABLE IF NOT EXISTS historic_bars (
                symbol TEXT NOT NULL,
                tf TEXT NOT NULL,
                t INTEGER NOT NULL,
                o REAL NOT NULL,
                h REAL NOT NULL,
                l REAL NOT NULL,
                c REAL NOT NULL,
                v REAL NOT NULL,
                source TEXT DEFAULT 'exchange',
                created_at TIMESTAMP,
                PRIMARY KEY (symbol, tf, t)
            )
        """)
        c.execute("CREATE INDEX IF NOT EXISTS idx_bars_sym_tf ON historic_bars(symbol, tf)")

        # Strategy & Analysis Tools configuration / overrides
        c.execute("""
            CREATE TABLE IF NOT EXISTS tools (
                key TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT,
                parameters TEXT,       -- JSON string of configuration & parameters
                enabled INTEGER DEFAULT 1,
                last_updated TIMESTAMP
            )
        """)

        # App state / user workspace settings (replaces frontend IndexedDB)
        c.execute("""
            CREATE TABLE IF NOT EXISTS app_state (
                id TEXT PRIMARY KEY,
                state_json TEXT NOT NULL,
                updated_at TIMESTAMP
            )
        """)

        # OSINT Intelligence tables (segregated in KnowledgeBase)
        c.execute("""
            CREATE TABLE IF NOT EXISTS osint_companies (
                ticker TEXT PRIMARY KEY,
                cik TEXT NOT NULL,
                legal_name TEXT NOT NULL,
                sic_code TEXT,
                state_location TEXT,
                state_incorporation TEXT,
                fiscal_year_end TEXT,
                corporate_website TEXT,
                registered_office TEXT,
                source TEXT DEFAULT 'sec_edgar',
                last_crawled TIMESTAMP
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS osint_ownership (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                holder_name TEXT NOT NULL,
                shares_held REAL,
                ownership_pct REAL,
                voting_authority TEXT,
                filing_date TEXT,
                source TEXT DEFAULT 'sec_13f',
                FOREIGN KEY (ticker) REFERENCES osint_companies(ticker)
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS osint_governance (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                person_name TEXT NOT NULL,
                title TEXT NOT NULL,
                is_director INTEGER DEFAULT 0,
                is_officer INTEGER DEFAULT 0,
                tenure_years REAL DEFAULT 0.0,
                source TEXT DEFAULT 'sec_def14a',
                FOREIGN KEY (ticker) REFERENCES osint_companies(ticker)
            )
        """)

        c.execute("""
            CREATE TABLE IF NOT EXISTS osint_filings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                form_type TEXT NOT NULL,
                filing_date TEXT NOT NULL,
                description TEXT,
                filing_url TEXT,
                content_summary TEXT,
                content_hash TEXT UNIQUE,
                crawled_at TIMESTAMP,
                FOREIGN KEY (ticker) REFERENCES osint_companies(ticker)
            )
        """)

        conn.commit()
        conn.close()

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

    def hash_payload(self, content: str) -> str:
        return hashlib.sha256(content.strip().encode("utf-8")).hexdigest()

    def update_company(self, ticker: str, name: str, sector: str, ownership: Any, affiliation: Any, authenticity_score: float) -> bool:
        """
        Only update company record if new authenticity_score >= existing authenticity_score.
        """
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT authenticity_score FROM companies WHERE ticker = ?", (ticker,))
        row = c.fetchone()

        ownership_str = json.dumps(ownership) if isinstance(ownership, (dict, list)) else str(ownership or "")
        affiliation_str = json.dumps(affiliation) if isinstance(affiliation, (dict, list)) else str(affiliation or "")

        now = datetime.now().isoformat()

        if row is not None:
            existing_score = row["authenticity_score"]
            if authenticity_score < existing_score:
                print(f"[Librarian] Rejected update for {ticker}: Incoming score {authenticity_score} < existing {existing_score}")
                conn.close()
                return False
            
            c.execute("""
                UPDATE companies 
                SET name = ?, sector = ?, ownership = ?, affiliation = ?, authenticity_score = ?, last_updated = ?
                WHERE ticker = ?
            """, (name, sector, ownership_str, affiliation_str, authenticity_score, now, ticker))
        else:
            c.execute("""
                INSERT INTO companies (ticker, name, sector, ownership, affiliation, authenticity_score, last_updated)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (ticker, name, sector, ownership_str, affiliation_str, authenticity_score, now))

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
        conn = self.kb.get_connection()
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
        conn = self.kb.get_connection()
        c = conn.cursor()
        now = datetime.now().isoformat()
        c.execute("""
            INSERT INTO market_telemetry (ticker, price, volume, high_24h, low_24h, change_pct, timestamp, authenticity_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (ticker, price, volume, high_24h, low_24h, change_pct, now, authenticity_score))
        conn.commit()
        conn.close()

    def get_company(self, ticker: str) -> Optional[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM companies WHERE ticker = ?", (ticker,))
        row = c.fetchone()
        conn.close()
        if not row:
            return None
        res = dict(row)
        try:
            res["ownership"] = json.loads(res["ownership"])
        except Exception:
            pass
        try:
            res["affiliation"] = json.loads(res["affiliation"])
        except Exception:
            pass
        return res

    def get_all_companies(self) -> List[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM companies ORDER BY ticker ASC")
        rows = c.fetchall()
        conn.close()
        results = []
        for r in rows:
            d = dict(r)
            try:
                d["ownership"] = json.loads(d["ownership"])
            except Exception:
                pass
            try:
                d["affiliation"] = json.loads(d["affiliation"])
            except Exception:
                pass
            results.append(d)
        return results

    def get_company_pins(self, ticker: str) -> List[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM news_pins WHERE ticker = ? ORDER BY pinned_at DESC", (ticker,))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_all_pins(self, limit: int = 50) -> List[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM news_pins ORDER BY pinned_at DESC LIMIT ?", (limit,))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_market_history(self, ticker: str, limit: int = 100) -> List[Dict[str, Any]]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM market_telemetry WHERE ticker = ? ORDER BY timestamp DESC LIMIT ?", (ticker, limit))
        rows = c.fetchall()
        conn.close()
        return [dict(r) for r in reversed(rows)]

    # Historic Candlestick Bars Methods
    def save_historic_bars(self, bars: List[Dict[str, Any]]) -> int:
        if not bars:
            return 0
        conn = self.kb.get_connection()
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
        conn = self.kb.get_connection()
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
        conn = self.kb.get_connection()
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
        conn = self.kb.get_connection()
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

    # OSINT Segregated Intelligence Methods
    def store_osint_company(self, data: Dict[str, Any]) -> None:
        conn = self.kb.get_connection()
        c = conn.cursor()
        now = datetime.now().isoformat()
        c.execute("""
            INSERT OR REPLACE INTO osint_companies 
            (ticker, cik, legal_name, sic_code, state_location, state_incorporation, fiscal_year_end, corporate_website, registered_office, source, last_crawled)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            data.get("ticker", "").upper(),
            data.get("cik", ""),
            data.get("legal_name", ""),
            data.get("sic_code", ""),
            data.get("state_location", ""),
            data.get("state_incorporation", ""),
            data.get("fiscal_year_end", ""),
            data.get("corporate_website", ""),
            data.get("registered_office", ""),
            data.get("source", "sec_edgar"),
            now
        ))
        conn.commit()
        conn.close()

    def store_osint_ownership(self, ticker: str, ownership_list: List[Dict[str, Any]]) -> None:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM osint_ownership WHERE ticker = ?", (ticker.upper(),))
        for item in ownership_list:
            c.execute("""
                INSERT INTO osint_ownership 
                (ticker, holder_name, shares_held, ownership_pct, voting_authority, filing_date, source)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                ticker.upper(),
                item.get("holder") or item.get("holder_name", "Unknown"),
                float(item.get("shares_held", 0)),
                float(item.get("pct") or item.get("ownership_pct", 0.0)),
                item.get("voting_authority", "Sole"),
                item.get("filing_date", datetime.now().strftime("%Y-%m-%d")),
                item.get("source", "sec_13f")
            ))
        conn.commit()
        conn.close()

    def store_osint_governance(self, ticker: str, governance_list: List[Dict[str, Any]]) -> None:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM osint_governance WHERE ticker = ?", (ticker.upper(),))
        for person in governance_list:
            c.execute("""
                INSERT INTO osint_governance 
                (ticker, person_name, title, is_director, is_officer, tenure_years, source)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                ticker.upper(),
                person.get("name") or person.get("person_name", "Unknown"),
                person.get("title", ""),
                1 if person.get("is_director") else 0,
                1 if person.get("is_officer") else 0,
                float(person.get("tenure_years", 0.0)),
                person.get("source", "sec_def14a")
            ))
        conn.commit()
        conn.close()

    def store_osint_filing(self, ticker: str, filing: Dict[str, Any]) -> None:
        conn = self.kb.get_connection()
        c = conn.cursor()
        now = datetime.now().isoformat()
        content_hash = self.hash_payload(f"{ticker}_{filing.get('form')}_{filing.get('date')}_{filing.get('url')}")
        c.execute("""
            INSERT OR IGNORE INTO osint_filings
            (ticker, form_type, filing_date, description, filing_url, content_summary, content_hash, crawled_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            ticker.upper(),
            filing.get("form", "8-K"),
            filing.get("date", now[:10]),
            filing.get("description", ""),
            filing.get("url", ""),
            filing.get("summary", ""),
            content_hash,
            now
        ))
        conn.commit()
        conn.close()

    def get_company_osint(self, ticker: str) -> Dict[str, Any]:
        conn = self.kb.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM osint_companies WHERE ticker = ?", (ticker.upper(),))
        comp = c.fetchone()
        c.execute("SELECT * FROM osint_ownership WHERE ticker = ? ORDER BY ownership_pct DESC", (ticker.upper(),))
        ownership = c.fetchall()
        c.execute("SELECT * FROM osint_governance WHERE ticker = ?", (ticker.upper(),))
        governance = c.fetchall()
        c.execute("SELECT * FROM osint_filings WHERE ticker = ? ORDER BY filing_date DESC", (ticker.upper(),))
        filings = c.fetchall()
        conn.close()

        return {
            "company": dict(comp) if comp else None,
            "ownership": [dict(r) for r in ownership],
            "governance": [dict(r) for r in governance],
            "filings": [dict(r) for r in filings]
        }

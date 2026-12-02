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
                 trading_db_path: str = "knowledgebase/storage/companies.db",
                 bot_db_path: str = "knowledgebase/storage/bots.db",
                 connection_db_path: str = "knowledgebase/storage/connections.db"):
        self.db_path = trading_db_path
        db_dir = os.path.dirname(self.db_path) or "data"
        self.historic_db_path = os.path.join(db_dir, "historic.db")
        self.company_db_path = os.path.join(db_dir, "company.db")
        self.live_db_path = os.path.join(db_dir, "live.db")
        self.news_db_path = os.path.join(db_dir, "news.db")
        self.announcements_db_path = os.path.join(db_dir, "announcements.db")
        self.news_pins_db_path = os.path.join(db_dir, "news_pins.db")
        self.live_telemetry_db_path = os.path.join(db_dir, "live_telemetry.db")
        self.historic_data_db_path = os.path.join(db_dir, "historic_data.db")
        self.tools_db_path = os.path.join(db_dir, "tools.db")
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

        # Integrated sub-databases (unified in KnowledgeBase)
        self.bots = BotDatabase(db_path=bot_db_path)
        self.connections = ConnectionDatabase(db_path=connection_db_path)

    def _connect(self, path: str):
        conn = sqlite3.connect(path, timeout=10.0)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.row_factory = sqlite3.Row
        return conn

    def get_connection(self):
        return self._connect(self.db_path)

    def get_news_connection(self):
        return self._connect(self.news_pins_db_path)

    def get_telemetry_connection(self):
        return self._connect(self.live_telemetry_db_path)

    def get_historic_connection(self):
        return self._connect(self.historic_data_db_path)

    def get_tools_connection(self):
        return self._connect(self.tools_db_path)

    def _init_db(self):
        conn = self.get_connection()
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        c = conn.cursor()
        
        # Companies table
        c.execute("""
            CREATE TABLE IF NOT EXISTS companies (
                ticker TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                sector TEXT,
                ownership TEXT,       -- JSON string of major holders/ownership breakdown
                affiliation TEXT,     -- JSON string of partners, subsidiaries, affiliations
                debt REAL DEFAULT 0.0,
                revenue REAL DEFAULT 0.0,
                future_plans TEXT DEFAULT '[]',
                authenticity_score REAL DEFAULT 0.5,
                last_updated TIMESTAMP
            )
        """)
        existing_cols = {row["name"] for row in c.execute("PRAGMA table_info(companies)").fetchall()}
        for col, col_def in (
            ("debt", "REAL DEFAULT 0.0"),
            ("revenue", "REAL DEFAULT 0.0"),
            ("future_plans", "TEXT DEFAULT '[]'"),
        ):
            if col not in existing_cols:
                c.execute(f"ALTER TABLE companies ADD COLUMN {col} {col_def}")

        # ML training samples table (closed-trade feature snapshots for InferenceEngine)
        c.execute("""
            CREATE TABLE IF NOT EXISTS ml_training_samples (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticker TEXT NOT NULL,
                features_json TEXT NOT NULL,
                outcome INTEGER NOT NULL,
                created_at TIMESTAMP
            )
        """)

        # News pins (stored in news_pins.db)
        news_conn = self.get_news_connection()
        news_conn.execute("PRAGMA journal_mode = WAL")
        news_conn.execute("PRAGMA synchronous = NORMAL")
        news_conn.execute("""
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
                content_hash TEXT UNIQUE
            )
        """)
        news_conn.commit()
        news_conn.close()

        # Market prices / telemetry (stored in live_telemetry.db)
        tel_conn = self.get_telemetry_connection()
        tel_conn.execute("PRAGMA journal_mode = WAL")
        tel_conn.execute("PRAGMA synchronous = NORMAL")
        tel_conn.execute("""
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
        tel_conn.execute("CREATE INDEX IF NOT EXISTS idx_telemetry_ticker_ts ON market_telemetry(ticker, timestamp DESC)")
        tel_conn.commit()
        tel_conn.close()

        # Historic Candlestick Bars (stored in historic_data.db)
        hist_conn = self.get_historic_connection()
        hist_conn.execute("PRAGMA journal_mode = WAL")
        hist_conn.execute("PRAGMA synchronous = NORMAL")
        hist_conn.execute("""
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
        hist_conn.execute("CREATE INDEX IF NOT EXISTS idx_bars_sym_tf ON historic_bars(symbol, tf)")
        hist_conn.commit()
        hist_conn.close()

        # Strategy & Analysis Tools configuration (stored in tools.db)
        tools_conn = self.get_tools_connection()
        tools_conn.execute("PRAGMA journal_mode = WAL")
        tools_conn.execute("PRAGMA synchronous = NORMAL")
        tools_conn.execute("""
            CREATE TABLE IF NOT EXISTS tools (
                key TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT,
                parameters TEXT,       -- JSON string of configuration & parameters
                enabled INTEGER DEFAULT 1,
                last_updated TIMESTAMP
            )
        """)
        tools_conn.commit()
        tools_conn.close()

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


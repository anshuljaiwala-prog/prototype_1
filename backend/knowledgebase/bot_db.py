"""
Bot Database:
Dedicated SQLite database specifically for Bot configuration, lifecycle, audits, and deployed agent instances.
Stores bots, runtime states, parameters, and paper wallets.
"""
import sqlite3
import json
import os
import time
from typing import Dict, Any, List, Optional

class BotDatabase:
    def __init__(self, db_path: str = "knowledgebase/storage/bots.db"):
        self.db_path = db_path
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("""
            CREATE TABLE IF NOT EXISTS deployed_bots (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                agent_type TEXT NOT NULL,
                strategy_key TEXT NOT NULL,
                strategy_name TEXT NOT NULL,
                mode TEXT DEFAULT 'paper',
                stage TEXT DEFAULT 'live',
                status TEXT DEFAULT 'running',
                capital REAL DEFAULT 10000.0,
                cash REAL DEFAULT 10000.0,
                equity REAL DEFAULT 10000.0,
                initial_equity REAL DEFAULT 10000.0,
                realized_pnl REAL DEFAULT 0.0,
                unrealized_pnl REAL DEFAULT 0.0,
                round_trips INTEGER DEFAULT 0,
                wins INTEGER DEFAULT 0,
                win_rate REAL,
                open_positions INTEGER DEFAULT 0,
                fees REAL DEFAULT 0.0,
                fills INTEGER DEFAULT 0,
                timeframe TEXT DEFAULT '15m',
                symbols TEXT DEFAULT '["NVDA"]',
                config_json TEXT DEFAULT '{}',
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()

    def upsert_bot(self, bot: Dict[str, Any]) -> bool:
        conn = self.get_connection()
        c = conn.cursor()
        now = int(time.time() * 1000)
        c.execute("""
            INSERT OR REPLACE INTO deployed_bots
            (id, name, agent_type, strategy_key, strategy_name, mode, stage, status, capital, cash, equity, initial_equity, realized_pnl, unrealized_pnl, round_trips, wins, win_rate, open_positions, fees, fills, timeframe, symbols, config_json, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            bot.get("id"),
            bot.get("name", "Bot Agent"),
            bot.get("agent_type", "DYNAMIC_SUBAGENT"),
            bot.get("strategyKey", "momentum_breakout"),
            bot.get("strategyName", "Strategy"),
            bot.get("mode", "paper"),
            bot.get("stage", "live"),
            bot.get("status", "running"),
            float(bot.get("capital", 10000.0)),
            float(bot.get("cash", 10000.0)),
            float(bot.get("equity", 10000.0)),
            float(bot.get("initialEquity", 10000.0)),
            float(bot.get("realizedPnl", 0.0)),
            float(bot.get("unrealizedPnl", 0.0)),
            int(bot.get("roundTrips", 0)),
            int(bot.get("wins", 0)),
            bot.get("winRate"),
            int(bot.get("openPositions", 0)),
            float(bot.get("fees", 0.0)),
            int(bot.get("fills", 0)),
            bot.get("timeframe", "15m"),
            json.dumps(bot.get("symbols", ["NVDA"])),
            json.dumps(bot.get("config", {})),
            bot.get("createdAt", now),
            now
        ))
        conn.commit()
        conn.close()
        return True

    def list_bots(self) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM deployed_bots ORDER BY updated_at DESC")
        rows = c.fetchall()
        bots = []
        for r in rows:
            d = dict(r)
            d["symbols"] = json.loads(d.get("symbols") or '["NVDA"]')
            d["config"] = json.loads(d.get("config_json") or '{}')
            bots.append(d)
        conn.close()
        return bots

    def delete_bot(self, bot_id: str) -> bool:
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM deployed_bots WHERE id = ?", (bot_id,))
        conn.commit()
        conn.close()
        return True

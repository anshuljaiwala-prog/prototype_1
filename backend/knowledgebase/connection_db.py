"""
Connection Database:
Dedicated SQLite database specifically for user exchange connections, API credentials, and Harvester links.
Replaces flat connections.json with a robust, ACID-compliant relational schema.
"""
import sqlite3
import json
import os
import time
from typing import Dict, Any, List, Optional

class ConnectionDatabase:
    def __init__(self, db_path: str = "knowledgebase/storage/connections.db"):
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
            CREATE TABLE IF NOT EXISTS connections (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                exchange TEXT NOT NULL,
                category TEXT DEFAULT 'stock_data',
                mode TEXT DEFAULT 'paper',
                environment TEXT DEFAULT 'production',
                key_masked TEXT DEFAULT 'user-registered',
                api_key_encrypted TEXT,
                api_secret_encrypted TEXT,
                status TEXT DEFAULT 'connected',
                created_at TIMESTAMP,
                updated_at TIMESTAMP
            )
        """)
        conn.commit()
        conn.close()

    def upsert_connection(self, conn_data: Dict[str, Any]) -> bool:
        conn = self.get_connection()
        c = conn.cursor()
        now = int(time.time() * 1000)
        c.execute("""
            INSERT OR REPLACE INTO connections
            (id, name, exchange, category, mode, environment, key_masked, api_key_encrypted, api_secret_encrypted, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            conn_data.get("id"),
            conn_data.get("name", "Connection"),
            conn_data.get("exchange", "REST API"),
            conn_data.get("category", "stock_data"),
            conn_data.get("mode", "paper"),
            conn_data.get("environment", "production"),
            conn_data.get("keyMasked", "configured"),
            conn_data.get("apiKey", ""),
            conn_data.get("apiSecret", ""),
            conn_data.get("status", "connected"),
            conn_data.get("createdAt", now),
            now
        ))
        conn.commit()
        conn.close()
        return True

    def list_connections(self) -> List[Dict[str, Any]]:
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM connections ORDER BY created_at DESC")
        rows = c.fetchall()
        items = []
        for r in rows:
            d = dict(r)
            items.append({
                "id": d["id"],
                "name": d["name"],
                "exchange": d["exchange"],
                "category": d.get("category", "stock_data"),
                "mode": d.get("mode", "paper"),
                "environment": d.get("environment", "production"),
                "keyMasked": d.get("key_masked", "configured"),
                "status": d.get("status", "connected"),
                "createdAt": d.get("created_at")
            })
        conn.close()
        return items

    def delete_connection(self, conn_id: str) -> bool:
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("DELETE FROM connections WHERE id = ?", (conn_id,))
        conn.commit()
        conn.close()
        return True

    def get_connection_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM connections WHERE name LIKE ? LIMIT 1", (f"%{name}%",))
        row = c.fetchone()
        conn.close()
        if row:
            d = dict(row)
            return {
                "id": d["id"],
                "name": d["name"],
                "exchange": d["exchange"],
                "api_key": d.get("api_key_encrypted", ""),
                "status": d.get("status", "connected")
            }
        return None

    def get_connection_by_provider(self, provider_keyword: str) -> Optional[Dict[str, Any]]:
        """Matches connection by either its user-assigned name or its exchange type keyword."""
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("""
            SELECT * FROM connections 
            WHERE name LIKE ? OR exchange LIKE ? 
            ORDER BY updated_at DESC LIMIT 1
        """, (f"%{provider_keyword}%", f"%{provider_keyword}%"))
        row = c.fetchone()
        conn.close()
        if row:
            d = dict(row)
            return {
                "id": d["id"],
                "name": d["name"],
                "exchange": d["exchange"],
                "api_key": d.get("api_key_encrypted", ""),
                "api_secret": d.get("api_secret_encrypted", ""),
                "status": d.get("status", "connected")
            }
        return None

    def get_connection_credentials(self, conn_id: str) -> Optional[Dict[str, Any]]:
        conn = self.get_connection()
        c = conn.cursor()
        c.execute("SELECT * FROM connections WHERE id = ? LIMIT 1", (conn_id,))
        row = c.fetchone()
        conn.close()
        if row:
            d = dict(row)
            return {
                "id": d["id"],
                "name": d["name"],
                "exchange": d["exchange"],
                "category": d.get("category", "stock_data"),
                "mode": d.get("mode", "paper"),
                "environment": d.get("environment", "production"),
                "keyMasked": d.get("key_masked", "configured"),
                "apiKey": d.get("api_key_encrypted", ""),
                "apiSecret": d.get("api_secret_encrypted", ""),
                "status": d.get("status", "connected"),
                "createdAt": d.get("created_at")
            }
        return None

    def has_active_credentials(self, provider: str) -> bool:
        """Returns True only if an active, non-empty API key is stored in connections.db."""
        conn = self.get_connection_by_provider(provider)
        return bool(conn and conn.get("api_key") and conn.get("status", "active") == "active")

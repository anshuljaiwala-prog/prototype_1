import hashlib
import json
import hashlib
from datetime import datetime
from typing import Dict, Any, List

class OsintRepository:
    def __init__(self, kb):
        self.kb = kb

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
        content_hash = hashlib.sha256(f"{ticker}_{filing.get('form')}_{filing.get('date')}_{filing.get('url')}".encode("utf-8")).hexdigest()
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

    def tag_and_store(self, ticker: str, payload: Dict[str, Any]) -> str:
        """Tags incoming data and stores it into its respective database."""
        tag = str(payload.get("tag") or payload.get("type") or payload.get("kind") or "company").lower()
        t_upper = ticker.upper()
        now = datetime.now().isoformat()

        if tag in ("news", "pin", "article"):
            conn = self.kb.get_news_connection()
            title = payload.get("title", "")
            content_hash = hashlib.sha256(f"{t_upper}_{title}".encode("utf-8")).hexdigest()
            conn.execute(
                "INSERT OR IGNORE INTO news_pins (id, ticker, title, content, url, source, authenticity_score, sentiment_score, pinned_at, content_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (content_hash[:12], t_upper, title, payload.get("content", ""), payload.get("url", ""), payload.get("source", "osint"), float(payload.get("authenticity_score", 0.7)), float(payload.get("sentiment_score", 0.0)), now, content_hash),
            )
            conn.commit()
            conn.close()
            return "news_pins.db"

        if tag in ("telemetry", "quote", "price", "historic", "bar", "ohlcv", "tool"):
            raise ValueError(f"OSINTRepository is restricted to news_pins.db and companies.db (rejected tag: {tag})")

        if tag in ("filing", "10-k", "10-q", "13f", "announcement"):
            self.store_osint_filing(t_upper, payload)
            return "companies.db"

        self.store_osint_company({**payload, "ticker": t_upper})
        return "companies.db"

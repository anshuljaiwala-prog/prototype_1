"""OSINT & Company Intelligence microservice router."""
from typing import Any, Dict, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query

import web.deps as deps
from web.deps import require_auth

router = APIRouter(prefix="/api", tags=["osint"])


@router.get("/osint/{ticker}")
async def get_osint_data(ticker: str):
    """
    Retrieves deep company intelligence segregated in KnowledgeBase.
    Contains SEC EDGAR filings, 13F institutional ownership, and executive governance.
    Isolated from Hypothesist and Critic trading rules.
    """
    if "osint_connector" in deps.env.harvester.connectors:
        await deps.env.harvester.connectors["osint_connector"].fetch_company_info(ticker.upper())
    return deps.env.knowledgebase_librarian.get_company_osint(ticker.upper())


@router.post("/osint/{ticker}/crawl")
async def trigger_osint_crawl(ticker: str, _auth: None = Depends(require_auth)):
    """Triggers an immediate OSINT crawl for the specified ticker."""
    if "osint_connector" in deps.env.harvester.connectors:
        await deps.env.harvester.connectors["osint_connector"].fetch_company_info(ticker.upper())
    return {
        "status": "crawled",
        "ticker": ticker.upper(),
        "data": deps.env.knowledgebase_librarian.get_company_osint(ticker.upper()),
    }


@router.get("/companies")
async def get_companies():
    """Return all tracked companies from KnowledgeBase."""
    kb = deps.env.knowledgebase_librarian.kb
    items = kb.get_all_companies() if hasattr(kb, "get_all_companies") else []
    return {"items": items, "count": len(items)}


@router.get("/companies/news")
async def get_companies_news(ticker: Optional[str] = Query(default=None)):
    """Return recent news pins from KnowledgeBase."""
    kb = deps.env.knowledgebase_librarian.kb
    items = kb.get_news_pins(ticker) if hasattr(kb, "get_news_pins") else []
    return {"items": items, "count": len(items)}


@router.post("/companies/{ticker}")
async def upsert_company(ticker: str, payload: Dict[str, Any] = Body(...)):
    """Upsert company metadata into KnowledgeBase."""
    sym = ticker.strip().upper()
    if not sym:
        raise HTTPException(status_code=400, detail="Ticker is required")
    data = dict(payload)
    data["ticker"] = sym
    deps.env.knowledgebase_librarian.kb.upsert_company(sym, data)
    return {"status": "ok", "ticker": sym}

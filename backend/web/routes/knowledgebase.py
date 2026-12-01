"""KnowledgeBase microservice router: historic bars, tools, app state, and news pins."""
from typing import Any, Dict, List
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict

import web.deps as deps
from web.deps import require_auth

router = APIRouter(prefix="/api/knowledgebase", tags=["knowledgebase"])


class BarsPayloadSchema(BaseModel):
    bars: List[Dict[str, Any]]
    model_config = ConfigDict(extra="forbid")


class AppStatePayloadSchema(BaseModel):
    state: Dict[str, Any]
    model_config = ConfigDict(extra="forbid")


class BatchPinsPayloadSchema(BaseModel):
    pins: List[Dict[str, Any]]
    model_config = ConfigDict(extra="forbid")


@router.get("/bars")
async def get_kb_bars(symbol: str = Query(...), tf: str = "1m", limit: int = 500):
    """Retrieves historic candlestick bars from KnowledgeBase."""
    bars = deps.env.knowledgebase_librarian.get_historic_bars(symbol=symbol, tf=tf, limit=limit)
    return {"status": "ok", "bars": bars}


@router.post("/bars")
async def save_kb_bars(payload: BarsPayloadSchema, _auth: None = Depends(require_auth)):
    """Saves or updates historic candlestick bars in KnowledgeBase."""
    saved = deps.env.knowledgebase_librarian.save_historic_bars(payload.bars)
    return {"status": "saved", "count": saved}


@router.get("/tools")
async def get_kb_tools():
    """Retrieves tool configurations registered in KnowledgeBase."""
    tools = deps.env.knowledgebase_librarian.get_all_tools()
    return {"status": "ok", "tools": tools}


@router.get("/state")
async def get_kb_app_state(state_id: str = "main"):
    """Retrieves app state directly from KnowledgeBase (replaces IndexedDB)."""
    st = deps.env.knowledgebase_librarian.get_app_state(state_id=state_id)
    return {"status": "ok", "state": st}


@router.post("/state")
async def save_kb_app_state(payload: AppStatePayloadSchema, state_id: str = "main", _auth: None = Depends(require_auth)):
    """Persists app state in KnowledgeBase."""
    deps.env.knowledgebase_librarian.save_app_state(state_id=state_id, state_dict=payload.state)
    return {"status": "ok", "state_id": state_id}


@router.post("/pins/batch")
async def save_kb_pins_batch(payload: BatchPinsPayloadSchema, _auth: None = Depends(require_auth)):
    """Batch persists news pins into KnowledgeBase."""
    count = 0
    for p in payload.pins:
        inserted = deps.env.knowledgebase_librarian.pin_news_toast(
            ticker=p.get("ticker", "MARKET"),
            title=p.get("title", ""),
            content=p.get("summary") or p.get("content", ""),
            url=p.get("url", ""),
            source=p.get("source", "news"),
            authenticity_score=p.get("confidence", 0.8),
            sentiment_score=p.get("sentiment", 0.0),
        )
        if inserted:
            count += 1
    return {"status": "ok", "saved": count}

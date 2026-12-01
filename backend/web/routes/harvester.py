"""Harvester microservice router: controls background ingestion and on-demand ticks."""
import asyncio
import uuid
from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import JSONResponse

from web.deps import env, require_auth

router = APIRouter(prefix="/api/harvester", tags=["harvester"])


async def _run_harvest_tick(ticker_list: list[str]) -> None:
    await asyncio.gather(*(env.harvester.harvest_ticker(t) for t in ticker_list), return_exceptions=True)


@router.post("/tick")
async def trigger_harvester_tick(
    background_tasks: BackgroundTasks,
    tickers: str = "AAPL,NVDA,TSLA,MSFT",
    _auth: None = Depends(require_auth),
):
    ticker_list = [t.strip().upper() for t in tickers.split(",") if t.strip()]
    job_id = f"harvest_{uuid.uuid4().hex[:8]}"
    background_tasks.add_task(_run_harvest_tick, ticker_list)
    return JSONResponse(
        status_code=202,
        content={"status": "accepted", "job_id": job_id, "tickers": ticker_list},
    )

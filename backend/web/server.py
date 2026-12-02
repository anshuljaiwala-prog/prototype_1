"""
FastAPI Gateway connecting the Environment, Harvester, Knowledgebase, and Bot Hangar.
"""
from contextlib import asynccontextmanager
import logging
import os
import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from web.deps import API_TOKEN, env, shell_manager
from web.routes.bots import router as bots_router
from web.routes.connections import router as connections_router
from web.routes.harvester import router as harvester_router
from web.routes.knowledgebase import router as knowledgebase_router
from web.routes.osint import router as osint_router
from web.routes.portfolio import router as portfolio_router
from web.routes.system import router as system_router
from web.routes.uploads import router as uploads_router

logger = logging.getLogger("htf.server")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifespan context manager: autostarts Harvester loop and cleans up on shutdown."""
    logger.info("[Server] Lifespan startup: Starting Harvester background ingestion loop...")
    await env.start()
    yield
    logger.info("[Server] Lifespan shutdown: Stopping Harvester loop...")
    await env.stop()


app = FastAPI(title="Stock Market Bot Operating Environment", lifespan=lifespan)

ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception on {request.method} {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(status_code=500, content={"error": "An internal server error occurred.", "status": "error"})


app.include_router(harvester_router)
app.include_router(knowledgebase_router)
app.include_router(system_router)
app.include_router(bots_router)
app.include_router(portfolio_router)
app.include_router(osint_router)
app.include_router(connections_router)
app.include_router(uploads_router)


@app.get("/", response_class=HTMLResponse)
async def serve_ui():
    return shell_manager.render_active_shell()


@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "Stock Market Bot Operating Environment",
        "timestamp": time.time(),
        "is_active": env.is_active,
        "database": os.path.exists("knowledgebase/storage/companies.db"),
        "plugins": len(env.plugin_manager.list_plugins()),
        "tools": len(env.bot_hangar.toolbox.list_tools()),
        "strategies": len(env.bot_hangar.toolbox.list_strategies()),
        "connectors": len(env.harvester.connectors),
    }


@app.get("/api/dashboard")
async def get_dashboard():
    return JSONResponse(env.get_dashboard_summary())


@app.get("/api/environment")
async def get_environment_state():
    """Live environment snapshot for Environment.tsx"""
    summary = env.get_dashboard_summary()
    markets = []
    for c in summary["companies"]:
        bars = env.knowledgebase_librarian.get_historic_bars(c["ticker"], limit=2)
        latest_price = float(bars[-1]["close"]) if bars else 0.0
        prev_price = float(bars[-2]["close"]) if len(bars) > 1 and bars[-2].get("close") else latest_price
        change_pct = round(((latest_price - prev_price) / prev_price) * 100, 2) if prev_price else 0.0
        markets.append({
            "symbol": c["ticker"],
            "price": round(latest_price, 2),
            "changePct": change_pct,
            "bars": len(bars),
            "anomaly": "NORMAL",
        })

    return {
        "status": "ok",
        "is_active": env.is_active,
        "controls": {"paused": not env.is_active, "pauseBuys": False},
        "config": {
            "symbols": ["AAPL", "NVDA", "TSLA", "MSFT"],
            "interval_seconds": 15,
            "connectors": list(env.harvester.connectors.keys()),
        },
        "markets": markets,
        "pins": summary["recent_pins"],
        "read": {
            "pins": summary["recent_pins"],
            "markets": summary["companies"],
            "company": summary["companies"][0] if summary["companies"] else None,
            "verdict": {"bias": env.bot_hangar.hypothesist.experience_weight, "confidence": 0.85},
            "nextMove": {
                "move": summary["hypotheses"][-1]["action"] if summary["hypotheses"] else "HOLD",
                "probability": summary["hypotheses"][-1]["confidence"] if summary["hypotheses"] else 0.5,
                "rationale": summary["hypotheses"][-1]["reasoning"] if summary["hypotheses"] else "Awaiting next quote",
            },
            "inferences": summary["hypotheses"],
        },
        "screenerStats": {"accepted": len(summary["recent_pins"]), "rejected": {"spam": 0, "low_authenticity": 1}},
        "learning": {
            "weights": {
                "QUANT": env.bot_hangar.quant.experience_weight,
                "TRACKER": env.bot_hangar.tracker.experience_weight,
                "HYPOTHESIST": env.bot_hangar.hypothesist.experience_weight,
                "BANKER": env.bot_hangar.banker.experience_weight,
                "samples": len(env.bot_hangar.banker.trade_history),
            },
            "accuracy_matrix": env.bot_hangar.critic.accuracy_matrix,
            "brier": 0.125,
        },
        "connected": {"stream": env.is_active, "lastPollAt": int(time.time() * 1000), "errors": []},
    }


@app.get("/api/me")
async def get_me():
    """Return current operator session and environment capabilities."""
    return {
        "user": {"sub": "operator", "email": "operator@htf.local", "name": "Environment Operator"},
        "workspace": {"id": "ws-htf-environment", "name": "Multi-Agent Environment"},
        "capabilities": {"auth": "token" if API_TOKEN else "development", "database": True, "files": True},
    }

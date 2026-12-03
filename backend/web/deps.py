"""
Shared dependencies, configuration, and security guards for the modular FastAPI routers.
"""
import os
import secrets
import time
from typing import Any, Dict, List, Optional
from fastapi import HTTPException, Request

from environment.environment import Environment
from web.shell_manager import ShellManager

# Global Environment and Shell Manager instances
env = Environment(db_path="knowledgebase/storage/companies.db", plugins_dir="environment/plugins")
shell_manager = ShellManager(shells_dir="web/shells", active_shell="default")

API_TOKEN = os.getenv("HTF_API_TOKEN", "").strip()
ALLOW_CODE_UPLOAD = os.getenv("HTF_ALLOW_CODE_UPLOAD", "0") == "1"
ALLOWED_IMPORT_HOSTS = {"github.com", "www.github.com", "raw.githubusercontent.com", "gist.githubusercontent.com"}
MAX_IMPORT_BYTES = 2 * 1024 * 1024


async def require_auth(request: Request) -> None:
    """Guard mutations and credential reads."""
    if API_TOKEN:
        provided = request.headers.get("x-api-token", "")
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            provided = auth[7:]
        if not secrets.compare_digest(provided, API_TOKEN):
            raise HTTPException(status_code=401, detail="Invalid or missing API token")
        return

    client_host = request.client.host if request.client else ""
    if client_host not in ("127.0.0.1", "::1", "localhost", "testclient"):
        raise HTTPException(status_code=401, detail="API is restricted to loopback callers")


def mask_secret(value: Optional[str]) -> str:
    """Return a display-safe form of a credential."""
    value = value or ""
    if len(value) > 8:
        return f"{value[:4]}\u2022\u2022\u2022{value[-3:]}"
    return "configured" if value else ""


def assert_code_upload_allowed(filename: str) -> None:
    """Python uploads load in-process; they are off unless explicitly enabled."""
    if filename.endswith(".py") and not ALLOW_CODE_UPLOAD:
        raise HTTPException(
            status_code=403,
            detail="Python uploads are disabled. Set HTF_ALLOW_CODE_UPLOAD=1 to allow in-process code loading."
        )


def current_mark(position: Dict[str, Any]) -> float:
    """Latest stored price for a position's ticker, falling back to its entry."""
    entry_price = float(position.get("entry_price", 0.0))
    history = env.knowledgebase_librarian.get_market_history(position.get("ticker", ""), limit=1)
    return float(history[0]["price"]) if history else entry_price


def position_pnl(position: Dict[str, Any]) -> float:
    """Unrealized P&L of an open position at its current mark."""
    entry_price = float(position.get("entry_price", 0.0))
    shares = float(position.get("shares", 0.0))
    mark = current_mark(position)
    if position.get("side") == "BUY":
        return (mark - entry_price) * shares
    return (entry_price - mark) * shares


def build_bots_list() -> List[Dict[str, Any]]:
    """Build the unified bot summary list for both /api/bots and /api/portfolio."""
    banker = env.bot_hangar.banker
    held_capital = round(sum(float(p.get("allocated_capital", 0.0)) for p in banker.open_positions.values()), 2)
    unrealized_pnl = round(sum(position_pnl(p) for p in banker.open_positions.values()), 2)
    equity = round(banker.capital + held_capital + unrealized_pnl, 2)
    bots_list = [
        {
            "id": "bot-hangar-core",
            "name": "Hangar Collective Bot",
            "strategyKey": "momentum_breakout",
            "strategyName": "Multi-Agent Chaining",
            "symbols": ["AAPL", "NVDA", "TSLA", "MSFT"],
            "timeframe": "15m",
            "capital": banker.initial_capital,
            "cash": banker.capital,
            "equity": equity,
            "riskPct": int(banker.user_risk_tolerance * 100),
            "mode": "paper",
            "stage": "live",
            "status": "running" if env.is_active else "paused",
            "openPositions": len(banker.open_positions),
            "closedTrades": len(banker.trade_history),
            "updatedAt": int(time.time() * 1000),
        }
    ]
    for name, agent in env.bot_hangar.custom_agents.items():
        bots_list.append({
            "id": f"bot-{name}",
            "name": name,
            "strategyKey": getattr(agent, "custom_config", {}).get("strategy", "dynamic_regime"),
            "strategyName": getattr(agent, "agent_type", "DYNAMIC_SUBAGENT"),
            "symbols": ["NVDA", "TSLA"],
            "timeframe": "5m",
            "capital": 10000.0,
            "cash": 10000.0,
            "equity": 10000.0,
            "riskPct": int(getattr(agent, "custom_config", {}).get("risk_multiplier", 1.0) * 10),
            "mode": "paper",
            "stage": "live",
            "status": "running" if env.is_active else "paused",
            "openPositions": 0,
            "closedTrades": 0,
            "updatedAt": int(time.time() * 1000),
        })
    return bots_list

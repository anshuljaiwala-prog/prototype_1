"""Bot Hangar & Playbooks microservice router."""
import time
from typing import Any, Dict, Literal
from fastapi import APIRouter, Body, Depends, Form, HTTPException, Query

import web.deps as deps
from web.deps import require_auth
from web.schemas import BotImportPayloadSchema, BotPatchSchema

router = APIRouter(prefix="/api", tags=["bots"])


def _current_mark(position: Dict[str, Any]) -> float:
    """Latest stored price for a position's ticker, falling back to its entry."""
    entry_price = float(position.get("entry_price", 0.0))
    history = deps.env.knowledgebase_librarian.get_market_history(position.get("ticker", ""), limit=1)
    return float(history[0]["price"]) if history else entry_price


def _position_pnl(position: Dict[str, Any]) -> float:
    """Unrealized P&L of an open position at its current mark."""
    entry_price = float(position.get("entry_price", 0.0))
    shares = float(position.get("shares", 0.0))
    mark = _current_mark(position)
    if position.get("side") == "BUY":
        return (mark - entry_price) * shares
    return (entry_price - mark) * shares


@router.get("/bots")
async def get_bots():
    status = deps.env.bot_hangar.get_status()
    banker = deps.env.bot_hangar.banker
    held_capital = round(sum(float(p.get("allocated_capital", 0.0)) for p in banker.open_positions.values()), 2)
    unrealized_pnl = round(sum(_position_pnl(p) for p in banker.open_positions.values()), 2)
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
            "riskPct": int(deps.env.bot_hangar.banker.user_risk_tolerance * 100),
            "mode": "paper",
            "stage": "live",
            "status": "running" if deps.env.is_active else "paused",
            "openPositions": len(deps.env.bot_hangar.banker.open_positions),
            "closedTrades": len(deps.env.bot_hangar.banker.trade_history),
            "updatedAt": int(time.time() * 1000),
        }
    ]
    for name, agent in deps.env.bot_hangar.custom_agents.items():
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
            "status": "running" if deps.env.is_active else "paused",
            "openPositions": 0,
            "closedTrades": 0,
            "updatedAt": int(time.time() * 1000),
        })

    return {
        "status": "ok",
        "items": bots_list,
        "hangar": status,
        "banker_positions": list(deps.env.bot_hangar.banker.open_positions.values()),
        "trade_history": deps.env.bot_hangar.banker.trade_history,
    }


@router.get("/bots/{bot_id}")
async def get_bot_detail(bot_id: str):
    bots = (await get_bots())["items"]
    found = next((b for b in bots if b["id"] == bot_id), None)
    if not found:
        raise HTTPException(status_code=404, detail="Bot not found")
    return {
        "bot": found,
        "positions": list(deps.env.bot_hangar.banker.open_positions.values()),
        "trades": deps.env.bot_hangar.banker.trade_history,
        "equity": [
            {"time": t.get("closed_at", ""), "value": 100000.0 + t.get("pnl", 0.0)}
            for t in deps.env.bot_hangar.banker.trade_history
        ],
        "events": deps.env.event_bus.get_recent_events(limit=15),
    }


@router.post("/bots/{bot_id}")
async def update_bot(bot_id: str, payload: BotPatchSchema, _auth: None = Depends(require_auth)):
    """Applies operator changes to a deployed bot (run state, risk tolerance)."""
    bots = (await get_bots())["items"]
    target = next((b for b in bots if b["id"] == bot_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Bot not found")

    if payload.riskPct is not None:
        deps.env.bot_hangar.banker.set_risk_tolerance(payload.riskPct / 100.0)
    if payload.status is not None:
        if payload.status == "running":
            await deps.env.start()
        else:
            await deps.env.stop()

    return {"status": "updated", "bot_id": bot_id, "changes": payload.model_dump(exclude_unset=True)}


@router.post("/bots/{bot_id}/control")
async def control_bot(bot_id: str, action: Literal["resume", "pause", "ground"] = Query(...), _auth: None = Depends(require_auth)):
    if action == "resume":
        await deps.env.start()
    elif action in ["pause", "ground"]:
        await deps.env.stop()
    return {"status": "ok", "bot_id": bot_id, "action": action}


@router.delete("/bots/{bot_id}")
async def delete_bot(bot_id: str, _auth: None = Depends(require_auth)):
    bot_name = bot_id[len("bot-"):] if bot_id.startswith("bot-") else bot_id
    if bot_name in deps.env.bot_hangar.custom_agents:
        del deps.env.bot_hangar.custom_agents[bot_name]
    return {"status": "deleted", "bot_id": bot_id}


@router.post("/bots/spawn")
async def spawn_dynamic_bot(name: str = Form(...), agent_type: str = Form(...), _auth: None = Depends(require_auth)):
    bot = deps.env.bot_hangar.spawn_dynamic_agent(name, agent_type)
    return {"status": "spawned", "agent": bot.name, "type": bot.agent_type}


@router.post("/bots/import")
async def import_bots_endpoint(payload: BotImportPayloadSchema, _auth: None = Depends(require_auth)):
    """Batch imports bot configurations directly into Bot Hangar."""
    items = payload.items
    intent = payload.intent or "live"
    imported_count = 0
    errors = []

    for item in items:
        name = item.name or f"Subagent-{item.strategyKey or 'agent'}"
        strat = item.strategyKey or "momentum_breakout"
        try:
            deps.env.bot_hangar.spawn_dynamic_agent(name, "DYNAMIC_SUBAGENT", {
                "strategy": strat,
                "symbols": item.symbols or ["NVDA", "AAPL"],
                "timeframe": item.timeframe or "15m",
                "capital": item.capital or 10000.0,
                "risk_multiplier": float(item.riskPct or 5) / 10.0,
            })
            imported_count += 1
        except Exception:
            errors.append(f"Failed to import {name}")

    return {"status": "imported", "imported": imported_count, "intent": intent, "errors": errors}


@router.get("/playbooks")
async def get_playbooks():
    return {
        "items": [
            {
                "id": "pb-momentum",
                "name": "Forward Chaining Momentum Breakout",
                "regime": "MOMENTUM_EXPANSION",
                "strategyKey": "momentum_breakout",
                "riskPct": int(deps.env.bot_hangar.banker.user_risk_tolerance * 100),
                "source": "builtin",
            },
            {
                "id": "pb-reversion",
                "name": "Oversold Anomaly Reversal",
                "regime": "EXHAUSTION_REVERSAL",
                "strategyKey": "mean_reversion",
                "riskPct": 10,
                "source": "builtin",
            },
            {
                "id": "pb-news",
                "name": "High Authenticity Toast Catalyst",
                "regime": "NEWS_CATALYST_BREAKOUT",
                "strategyKey": "news_catalyst",
                "riskPct": 15,
                "source": "builtin",
            },
        ]
    }


@router.get("/hangar")
async def get_hangar_details():
    """Returns complete Bot Hangar status, agents, accuracy matrix, rules, and tools."""
    return deps.env.bot_hangar.get_status()


@router.post("/hangar/trigger_cycle")
async def trigger_hangar_cycle(ticker: str = Query("NVDA"), _auth: None = Depends(require_auth)):
    """Manually triggers a multi-agent forward chaining & execution cycle for a ticker."""
    res = await deps.env.bot_hangar.run_bot_cycle(ticker.upper())
    return {"status": "cycle_executed", "result": res}


@router.post("/hangar/agents/spawn")
async def spawn_hangar_agent(payload: Dict[str, Any] = Body(...), _auth: None = Depends(require_auth)):
    """Spawns a specialized sub-agent in the Bot Hangar via DynamicAgentFactory."""
    name = payload.get("name") or f"Subagent_{int(time.time())}"
    template = payload.get("template_type", "MOMENTUM_SCALPER")
    custom_cfg = payload.get("custom_config", {})
    agent = deps.env.bot_hangar.spawn_dynamic_agent(name, template, custom_cfg)
    return {
        "status": "spawned",
        "name": agent.name,
        "type": getattr(agent, "agent_type", template),
        "config": getattr(agent, "custom_config", {}),
    }


@router.post("/learning/backward")
async def run_learning_now(_auth: None = Depends(require_auth)):
    """Triggers an on-demand backward-chaining learning & weight calibration pass"""
    return await deps.env.run_learning_cycle_now()


@router.post("/banker/risk")
async def set_banker_risk(factor: float = Query(...), _auth: None = Depends(require_auth)):
    deps.env.bot_hangar.banker.set_risk_tolerance(factor)
    return {"status": "updated", "risk_tolerance": deps.env.bot_hangar.banker.user_risk_tolerance}

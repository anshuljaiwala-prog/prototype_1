"""Bot Hangar & Playbooks microservice router."""
import time
from typing import Any, Dict, Literal
from fastapi import APIRouter, Body, Depends, Form, HTTPException, Query

import web.deps as deps
from web.deps import require_auth
from web.schemas import BotImportPayloadSchema, BotPatchSchema

router = APIRouter(prefix="/api", tags=["bots"])


@router.get("/bots")
async def get_bots():
    status = deps.env.bot_hangar.get_status()
    bots_list = deps.build_bots_list()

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

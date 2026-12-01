"""System & Environment microservice router: tools, plugins, events, and UI shells."""
from fastapi import APIRouter, Depends, HTTPException, Query

import web.deps as deps
from web.deps import require_auth

router = APIRouter(prefix="/api", tags=["system"])


@router.get("/tools")
async def get_tools():
    return {
        "tools": deps.env.bot_hangar.toolbox.list_tools(),
        "strategies": deps.env.bot_hangar.toolbox.list_strategies(),
    }


@router.get("/plugins")
async def get_plugins():
    return {"plugins": deps.env.plugin_manager.list_plugins()}


@router.get("/events")
async def get_events(limit: int = Query(default=50, ge=1, le=200)):
    return {"events": deps.env.event_bus.get_recent_events(limit=limit)}


@router.get("/shells")
async def list_shells():
    return {
        "active": deps.shell_manager.active_shell_name,
        "available": deps.shell_manager.list_shells(),
    }


@router.post("/shell/switch")
async def switch_shell(name: str = Query(...), _auth: None = Depends(require_auth)):
    success = deps.shell_manager.set_active_shell(name)
    if not success:
        raise HTTPException(status_code=404, detail=f"Shell '{name}' not found")
    return {"status": "switched", "active": name}

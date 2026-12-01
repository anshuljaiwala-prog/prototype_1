"""Code & Plugin Upload microservice router with AST safety checks."""
import ast
import json
import os
import urllib.request
from urllib.parse import urlparse
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

import web.deps as deps
from web.deps import (
    ALLOWED_IMPORT_HOSTS,
    MAX_IMPORT_BYTES,
    assert_code_upload_allowed as _assert_code_upload_allowed,
    require_auth,
)
from web.schemas import GithubUploadSchema

router = APIRouter(prefix="/api/upload", tags=["uploads"])

FORBIDDEN_MODULES = {
    "os", "subprocess", "pty", "sys", "shutil", "socket", "ctypes",
    "importlib", "pickle", "marshal", "multiprocessing", "threading",
    "urllib", "http", "requests", "ftplib", "telnetlib", "pathlib",
}
FORBIDDEN_CALLS = {
    "eval", "exec", "compile", "__import__", "open", "input",
    "globals", "locals", "getattr", "setattr", "delattr", "breakpoint",
}
FORBIDDEN_ATTRS = {
    "system", "popen", "spawn", "spawnl", "spawnv", "fork", "execv",
    "execve", "remove", "unlink", "rmtree", "__globals__", "__subclasses__",
    "__builtins__",
}


def validate_python_code(content: bytes) -> bool:
    """Reject uploaded Python that could escape the in-process loader."""
    try:
        tree = ast.parse(content)
    except Exception:
        return False

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.split(".")[0] in FORBIDDEN_MODULES:
                    return False
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] in FORBIDDEN_MODULES:
                return False
        elif isinstance(node, ast.Call):
            func = node.func
            name = func.id if isinstance(func, ast.Name) else (func.attr if isinstance(func, ast.Attribute) else "")
            if name in FORBIDDEN_CALLS:
                return False
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_ATTRS:
                return False
    return True


@router.post("/api_connector")
async def upload_api_connector(file: UploadFile = File(...), _auth: None = Depends(require_auth)):
    """Upload new API connector or WebSocket connector for the Harvester."""
    filename = os.path.basename(file.filename or "")
    if not filename.endswith((".py", ".json")):
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: .py, .json")
    _assert_code_upload_allowed(filename)

    target_dir = "gatekeeper/apis"
    os.makedirs(target_dir, exist_ok=True)
    file_path = os.path.join(target_dir, filename)

    content = await file.read()
    if filename.endswith(".py") and not validate_python_code(content):
        raise HTTPException(status_code=400, detail="Script validation failed: forbidden system call detected.")

    with open(file_path, "wb") as buffer:
        buffer.write(content)
    deps.env.harvester.load_connector_file(file_path)
    await deps.env.start()

    return {
        "status": "uploaded_and_started",
        "filename": filename,
        "active_connectors": list(deps.env.harvester.connectors.keys()),
    }


@router.post("/tool")
async def upload_tool(file: UploadFile = File(...), _auth: None = Depends(require_auth)):
    filename = os.path.basename(file.filename or "")
    if not filename.endswith((".py", ".json")):
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: .py, .json")
    _assert_code_upload_allowed(filename)

    target_dir = "hangar/toolbox/tools"
    os.makedirs(target_dir, exist_ok=True)
    file_path = os.path.join(target_dir, filename)

    content = await file.read()
    if filename.endswith(".py") and not validate_python_code(content):
        raise HTTPException(status_code=400, detail="Script validation failed: forbidden system call detected.")

    with open(file_path, "wb") as buffer:
        buffer.write(content)
    loaded = deps.env.bot_hangar.upload_tool_or_strategy(file_path)
    return {"status": "uploaded" if loaded else "failed", "type": "QUANT_MATH_TOOL", "filename": filename}


@router.post("/strategy")
async def upload_strategy(file: UploadFile = File(...), _auth: None = Depends(require_auth)):
    filename = os.path.basename(file.filename or "")
    if not filename.endswith((".py", ".json")):
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: .py, .json")
    _assert_code_upload_allowed(filename)

    target_dir = "hangar/toolbox/strategies"
    os.makedirs(target_dir, exist_ok=True)
    file_path = os.path.join(target_dir, filename)

    content = await file.read()
    if filename.endswith(".py") and not validate_python_code(content):
        raise HTTPException(status_code=400, detail="Script validation failed: forbidden system call detected.")

    with open(file_path, "wb") as buffer:
        buffer.write(content)
    loaded = deps.env.bot_hangar.upload_tool_or_strategy(file_path)
    return {"status": "uploaded" if loaded else "failed", "type": "MARKET_STRATEGY", "filename": filename}


@router.post("/subagent")
async def upload_subagent(file: UploadFile = File(...), _auth: None = Depends(require_auth)):
    """Uploads a dynamic subagent blueprint JSON or Python file"""
    filename = os.path.basename(file.filename or "")
    if not filename.endswith((".py", ".json")):
        raise HTTPException(status_code=400, detail="Invalid file type. Allowed: .py, .json")
    _assert_code_upload_allowed(filename)

    target_dir = "hangar/agents"
    os.makedirs(target_dir, exist_ok=True)
    file_path = os.path.join(target_dir, filename)

    content = await file.read()
    if filename.endswith(".py") and not validate_python_code(content):
        raise HTTPException(status_code=400, detail="Script validation failed: forbidden system call detected.")

    with open(file_path, "wb") as buffer:
        buffer.write(content)

    agent_name = os.path.splitext(filename)[0]
    if filename.endswith(".json"):
        with open(file_path, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        agent = deps.env.bot_hangar.spawn_dynamic_agent(
            cfg.get("name", agent_name), cfg.get("agent_type", "DYNAMIC_SUBAGENT"), cfg
        )
        return {"status": "uploaded", "type": "DYNAMIC_SUBAGENT", "agent": agent.name}
    deps.env.bot_hangar.upload_tool_or_strategy(file_path)
    return {"status": "uploaded", "type": "DYNAMIC_SUBAGENT", "filename": filename}


@router.post("/github")
async def upload_from_github(payload: GithubUploadSchema, _auth: None = Depends(require_auth)):
    """Imports a tool, strategy, or connector directly from a GitHub repository or raw URL."""
    url = payload.url.strip()
    tool_type = (payload.tool_type or "tool").lower()

    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in ALLOWED_IMPORT_HOSTS:
        raise HTTPException(status_code=400, detail="Only https GitHub URLs are allowed.")

    if parsed.hostname == "github.com" and "/blob/" in url:
        url = url.replace("https://github.com/", "https://raw.githubusercontent.com/").replace("/blob/", "/")
        parsed = urlparse(url)
        if parsed.hostname not in ALLOWED_IMPORT_HOSTS:
            raise HTTPException(status_code=400, detail="Only https GitHub URLs are allowed.")

    filename = os.path.basename(url.split("/")[-1].split("?")[0])
    if not filename.endswith((".py", ".json")):
        filename = f"{filename}.py"
    _assert_code_upload_allowed(filename)

    dir_map = {
        "tool": "hangar/toolbox/tools",
        "strategy": "hangar/toolbox/strategies",
        "subagent": "hangar/agents",
        "connector": "gatekeeper/apis",
    }
    target_dir = dir_map.get(tool_type, "hangar/toolbox/tools")
    os.makedirs(target_dir, exist_ok=True)
    target_path = os.path.join(target_dir, filename)

    try:
        request = urllib.request.Request(url, headers={"User-Agent": "HTF-Platform/1.0"})
        with urllib.request.urlopen(request, timeout=10) as response:
            remote = response.read(MAX_IMPORT_BYTES + 1)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=400, detail="Failed to download remote file.")

    if len(remote) > MAX_IMPORT_BYTES:
        raise HTTPException(status_code=400, detail="Remote file exceeds the 2 MiB limit.")

    if filename.endswith(".py") and not validate_python_code(remote):
        raise HTTPException(status_code=400, detail="Downloaded code failed security verification.")

    with open(target_path, "wb") as buffer:
        buffer.write(remote)

    if tool_type in ["tool", "strategy"]:
        loaded = deps.env.bot_hangar.upload_tool_or_strategy(target_path)
    elif tool_type == "subagent":
        if target_path.endswith(".json"):
            with open(target_path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            deps.env.bot_hangar.spawn_dynamic_agent(cfg.get("name", filename), cfg.get("agent_type", "DYNAMIC_SUBAGENT"), cfg)
        else:
            deps.env.bot_hangar.upload_tool_or_strategy(target_path)
        loaded = True
    elif tool_type == "connector":
        deps.env.harvester.load_connector_file(target_path)
        await deps.env.start()
        loaded = True
    else:
        loaded = deps.env.bot_hangar.upload_tool_or_strategy(target_path)

    return {"status": "imported", "url": url, "filename": filename, "tool_type": tool_type, "loaded": loaded}


@router.post("/plugin")
async def upload_plugin(file: UploadFile = File(...), _auth: None = Depends(require_auth)):
    filename = os.path.basename(file.filename or "")
    if not filename.endswith(".py"):
        raise HTTPException(status_code=400, detail="Plugins must be .py files.")
    _assert_code_upload_allowed(filename)

    target_dir = "environment/plugins"
    os.makedirs(target_dir, exist_ok=True)
    file_path = os.path.join(target_dir, filename)

    content = await file.read()
    if not validate_python_code(content):
        raise HTTPException(status_code=400, detail="Plugin script failed security verification.")

    with open(file_path, "wb") as buffer:
        buffer.write(content)
    deps.env.plugin_manager.load_plugin_file(file_path)
    return {"status": "uploaded", "filename": filename}

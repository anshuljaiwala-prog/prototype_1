"""
Shared dependencies, configuration, and security guards for the modular FastAPI routers.
"""
import os
import secrets
from typing import Optional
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

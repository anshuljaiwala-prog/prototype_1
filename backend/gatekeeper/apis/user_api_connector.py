from typing import Any, Dict, List, Optional
import httpx
from gatekeeper.harvester import BaseAPIConnector


class UserAPIConnector(BaseAPIConnector):
    """
    Generic API connector driven exclusively by user-uploaded credentials
    stored in connections.db.
    """

    name = "user_api_connector"

    def _active_connections(self) -> List[Dict[str, Any]]:
        conn_db = getattr(getattr(self.harvester, "librarian", None), "connections", None)
        if not conn_db:
            return []
        active: List[Dict[str, Any]] = []
        for c in conn_db.list_connections():
            if c.get("status") != "connected":
                continue
            creds = conn_db.get_connection_credentials(c["id"])
            if creds and (creds.get("apiKey") or creds.get("apiSecret")):
                active.append({**c, **creds})
        return active

    async def _fetch_json(self, path: str, params: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
        for conn in self._active_connections():
            base_url = conn.get("baseUrl") or conn.get("base_url") or (
                conn["exchange"] if str(conn.get("exchange", "")).startswith("http") else ""
            )
            if not base_url:
                continue
            headers = {}
            if conn.get("apiKey"):
                headers["X-API-Key"] = conn["apiKey"]
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(f"{base_url.rstrip('/')}/{path.lstrip('/')}", params=params, headers=headers)
                if resp.status_code == 200:
                    return resp.json()
        return None

    async def fetch_company_data(self, ticker: str) -> Optional[Dict[str, Any]]:
        return await self._fetch_json(f"companies/{ticker}")

    async def fetch_live_price(self, ticker: str) -> Optional[float]:
        data = await self._fetch_json(f"quotes/{ticker}")
        if isinstance(data, dict) and "price" in data:
            return float(data["price"])
        return None

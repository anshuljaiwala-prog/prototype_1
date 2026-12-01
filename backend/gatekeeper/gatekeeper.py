import re
from typing import Any, Dict, Optional
from .trader import Trader


class Gatekeeper:
    """
    Security gate and pipeline coordinator for external APIs, Harvester, and Trader.
    Validates incoming requests/uploads against injection or malformed payloads
    before forwarding to Harvester or Trader.
    """

    _DANGEROUS_PATTERN = re.compile(r"(\.\./|\.\.\\|<\s*script\b|;\s*drop\s+table\b|\bexec\s*\(|\beval\s*\()", re.IGNORECASE)

    def __init__(
        self,
        harvester: Any = None,
        screener: Any = None,
        trader: Optional[Trader] = None,
        event_bus: Any = None,
    ):
        self.harvester = harvester
        self.screener = screener or getattr(harvester, "screener", None)
        self.trader = trader or Trader(event_bus=event_bus)
        self.event_bus = event_bus

    def ingest_payload(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Security-check and screen an external payload before handing off to KnowledgeBase."""
        self.validate_request(payload)
        screened = self.screener.screen(payload) if self.screener and hasattr(self.screener, "screen") else payload
        if screened is None:
            return {"status": "dropped", "reason": "failed_screening"}
        return {"status": "screened", "data": screened}

    def validate_request(self, payload: Dict[str, Any]) -> bool:
        """Return True if payload passes security screening, raise ValueError otherwise."""
        serialized = str(payload)
        if self._DANGEROUS_PATTERN.search(serialized):
            raise ValueError("Gatekeeper blocked suspicious payload")
        return True

    def validate_ws_message(self, message: Any) -> bool:
        """Scrutinize inbound or outbound WebSocket messages."""
        return self.validate_request({"ws": message})

    def validate_outbound_command(self, command: Dict[str, Any]) -> bool:
        """Scrutinize outbound API/broker commands before dispatch."""
        return self.validate_request(command)

    def execute_banker_order(self, order: Dict[str, Any]) -> Dict[str, Any]:
        """Validate and forward a BankerAgent order to Trader."""
        self.validate_outbound_command(order)
        return self.trader.execute_order(order)

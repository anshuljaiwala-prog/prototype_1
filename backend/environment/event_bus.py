"""
Event Bus for asynchronous publish/subscribe across Environment, Knowledgebase, Harvester, and Hangar.
"""
import asyncio
from typing import Callable, Dict, List, Any
from datetime import datetime

class EventBus:
    def __init__(self):
        self._subscribers: Dict[str, List[Callable[[Dict[str, Any]], Any]]] = {}
        self._history: List[Dict[str, Any]] = []

    def subscribe(self, event_type: str, handler: Callable[[Dict[str, Any]], Any]):
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)

    def _sanitize_data(self, data: Any) -> Any:
        if isinstance(data, dict):
            clean = {}
            for k, v in data.items():
                k_lower = str(k).lower()
                if any(sec in k_lower for sec in ("api_key", "apikey", "private_key", "secret", "password", "token", "credential")):
                    clean[k] = "••••••••"
                else:
                    clean[k] = self._sanitize_data(v)
            return clean
        elif isinstance(data, list):
            return [self._sanitize_data(item) for item in data]
        return data

    async def publish(self, event_type: str, data: Dict[str, Any]):
        safe_data = self._sanitize_data(data)
        event = {
            "type": event_type,
            "data": safe_data,
            "timestamp": datetime.now().isoformat()
        }
        self._history.append(event)
        if len(self._history) > 2000:
            self._history.pop(0)

        handlers = self._subscribers.get(event_type, [])
        handlers = list(handlers) + list(self._subscribers.get("*", []))
        for handler in handlers:
            try:
                res = handler(event)
                if asyncio.iscoroutine(res):
                    await res
            except Exception as e:
                print(f"[EventBus] Error in handler for {event_type}: {e}")

    def get_recent_events(self, limit: int = 50) -> List[Dict[str, Any]]:
        return [] if limit <= 0 else self._history[-limit:]

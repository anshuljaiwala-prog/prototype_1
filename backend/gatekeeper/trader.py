import asyncio
import inspect
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger("htf.trader")


class Trader:
    """
    Gatekeeper Trader: executes orders issued by BankerAgent in exact order,
    tracks connected account balances/deposits, and logs trade P&L outcomes.
    """

    def __init__(self, event_bus: Optional[Any] = None, connectors: Optional[Dict[str, Any]] = None):
        self.event_bus = event_bus
        self.connectors = connectors or {}
        self.order_queue: List[Dict[str, Any]] = []
        self.execution_log: List[Dict[str, Any]] = []
        self.accounts: Dict[str, float] = {"paper_primary": 100000.0}

    def register_account(self, account_id: str, balance: float) -> None:
        """Register or update a connected brokerage/bank account balance."""
        self.accounts[account_id] = round(float(balance), 2)

    def deposit(self, account_id: str, amount: float) -> float:
        """Record a bank deposit into an account and return the updated balance."""
        if amount <= 0:
            raise ValueError("Deposit amount must be positive")
        current = self.accounts.get(account_id, 0.0)
        self.accounts[account_id] = round(current + float(amount), 2)
        return self.accounts[account_id]

    def get_account_balances(self) -> Dict[str, float]:
        """Return all account balances controlled by the application."""
        return dict(self.accounts)

    def total_balance(self) -> float:
        """Return aggregate cash across all controlled accounts."""
        return round(sum(self.accounts.values()), 2)

    def _emit(self, event_name: str, payload: Dict[str, Any]) -> None:
        if not self.event_bus:
            return
        res = self.event_bus.publish(event_name, payload)
        if inspect.isawaitable(res):
            try:
                loop = asyncio.get_running_loop()
                task = loop.create_task(res)
                task.add_done_callback(lambda t: self._on_emit_done(event_name, t))
            except RuntimeError:
                if inspect.iscoroutine(res):
                    res.close()

    @staticmethod
    def _on_emit_done(event_name: str, task: asyncio.Task) -> None:
        if task.cancelled():
            return
        exc = task.exception()
        if exc is not None:
            logger.error("EventBus publish failed for %s: %s", event_name, exc, exc_info=exc)

    def execute_order(self, order: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a BankerAgent order in exact FIFO order.
        Dispatches to a registered broker connector if `broker` is specified and
        supports `place_order`, otherwise records a verified paper fill.
        """
        self.order_queue.append(order)
        seq = len(self.execution_log) + 1
        broker_name = order.get("broker")
        connector = self.connectors.get(broker_name) if broker_name else None

        if connector and hasattr(connector, "place_order"):
            fill = connector.place_order(order)
        else:
            fill = {
                "sequence": seq,
                "trade_id": order.get("trade_id"),
                "ticker": order.get("ticker"),
                "side": order.get("side"),
                "shares": order.get("shares"),
                "price": order.get("entry_price") or order.get("exit_price"),
                "status": "FILLED",
                "executed_at": datetime.now().isoformat(),
            }

        self.execution_log.append(fill)
        self._emit("TRADER_ORDER_EXECUTED", fill)
        return fill

    def log_trade_outcome(self, trade: Dict[str, Any]) -> Dict[str, Any]:
        """Log whether a closed trade resulted in a PROFIT or LOSS."""
        pnl = float(trade.get("pnl", 0.0))
        outcome = "PROFIT" if pnl > 0 else ("LOSS" if pnl < 0 else "BREAKEVEN")
        record = {
            "trade_id": trade.get("trade_id"),
            "ticker": trade.get("ticker"),
            "pnl": round(pnl, 2),
            "outcome": outcome,
            "logged_at": datetime.now().isoformat(),
        }
        self.execution_log.append(record)
        self._emit("TRADER_TRADE_LOGGED", record)
        return record

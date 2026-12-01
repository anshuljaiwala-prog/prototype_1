from typing import Any, Dict, Literal, TypedDict


class RawMarketPayload(TypedDict, total=False):
    source: str
    ticker: str
    price: float
    ts: str
    raw: Dict[str, Any]


class ScreenedRecord(TypedDict):
    ticker: str
    authenticity_score: float
    payload_hash: str
    data: Dict[str, Any]


class BankerOrder(TypedDict):
    trade_id: str
    ticker: str
    side: Literal["BUY", "SHORT"]
    shares: float
    entry_price: float
    allocated_capital: float


class ExecutionFill(TypedDict):
    sequence: int
    trade_id: str
    ticker: str
    side: str
    shares: float
    price: float
    status: str
    executed_at: str


class TradeOutcome(TypedDict):
    trade_id: str
    ticker: str
    pnl: float
    outcome: Literal["PROFIT", "LOSS", "BREAKEVEN"]
    logged_at: str


def validate_required_keys(payload: Dict[str, Any], required: tuple[str, ...], contract_name: str) -> None:
    """Ensure a pipeline payload contains all required contract keys."""
    missing = [k for k in required if k not in payload or payload[k] is None]
    if missing:
        raise ValueError(f"{contract_name} contract violation: missing {missing}")

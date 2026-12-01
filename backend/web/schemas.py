"""Pydantic ingress schemas for the Stock Market Bot Operating Environment API."""
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class WorkspaceUpdateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    timeframe: Optional[str] = None
    theme: Optional[str] = None
    risk_limit: Optional[float] = None
    watchlist: Optional[List[str]] = None
    symbols: Optional[List[str]] = None
    proxyBaseUrl: Optional[str] = None
    alpaca: Optional[Dict[str, Any]] = None
    finnhub: Optional[Dict[str, Any]] = None
    sec: Optional[Dict[str, Any]] = None
    screener: Optional[Dict[str, Any]] = None


class ConnectionCreateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(..., min_length=1, max_length=120)
    exchange: str = Field(..., min_length=1, max_length=120)
    mode: Optional[Literal["paper", "live"]] = "paper"
    category: Optional[Literal["stock_data", "news", "execution"]] = None
    apiKey: Optional[str] = Field(default="", max_length=256)
    apiSecret: Optional[str] = Field(default="", max_length=256)
    environment: Optional[Literal["sandbox", "production"]] = "production"


class ConnectionUpdateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(..., min_length=1, max_length=120)
    exchange: str = Field(..., min_length=1, max_length=120)
    mode: Optional[Literal["paper", "live"]] = "paper"
    category: Optional[Literal["stock_data", "news", "execution"]] = None
    apiKey: Optional[str] = Field(default="", max_length=256)
    apiSecret: Optional[str] = Field(default="", max_length=256)
    environment: Optional[Literal["sandbox", "production"]] = "production"


class BotPatchSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Optional[Literal["running", "paused"]] = None
    riskPct: Optional[float] = Field(default=None, ge=0.5, le=50.0)


class GithubUploadSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    url: str = Field(..., min_length=5, max_length=500)
    tool_type: Optional[str] = "tool"
    intent: Optional[str] = "live"


class BotImportItemSchema(BaseModel):
    name: Optional[str] = None
    strategyKey: Optional[str] = "momentum_breakout"
    symbols: Optional[List[str]] = ["NVDA", "AAPL"]
    timeframe: Optional[str] = "15m"
    capital: Optional[float] = 10000.0
    riskPct: Optional[float] = 5.0


class BotImportPayloadSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: List[BotImportItemSchema] = []
    intent: Optional[str] = "live"


class HistoricBarsPayloadSchema(BaseModel):
    bars: List[Dict[str, Any]]
    model_config = ConfigDict(extra="forbid")


class AppStatePayloadSchema(BaseModel):
    state: Dict[str, Any]
    model_config = ConfigDict(extra="forbid")


class BatchPinsPayloadSchema(BaseModel):
    pins: List[Dict[str, Any]]
    model_config = ConfigDict(extra="forbid")

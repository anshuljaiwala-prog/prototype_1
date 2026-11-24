"""
Toolbox:
Houses and dynamically manages all TOOLS (quant/math algorithms/anomaly detectors)
and STRATEGIES (trading methods, execution rules).
Both can be dynamically added/uploaded by the user or synthesized by agents.
"""
import os
import sys
import importlib.util
from typing import Dict, Any, List
from .tools.quant_tools import (
    BaseTool,
    MovingAverageConvergenceDivergenceTool,
    RelativeStrengthIndexTool,
    VolatilityAndAnomalyDetectorTool
)
from .strategies.market_strategies import (
    BaseStrategy,
    MomentumBreakoutStrategy,
    MeanReversionStrategy,
    NewsCatalystStrategy
)

class Toolbox:
    def __init__(self, tools_dir: str = "hangar/toolbox/tools", strategies_dir: str = "hangar/toolbox/strategies"):
        self.tools_dir = tools_dir
        self.strategies_dir = strategies_dir
        self.tools: Dict[str, BaseTool] = {}
        self.strategies: Dict[str, BaseStrategy] = {}
        self._register_defaults()

    def _register_defaults(self):
        # Register default tools
        self.register_tool(MovingAverageConvergenceDivergenceTool())
        self.register_tool(RelativeStrengthIndexTool())
        self.register_tool(VolatilityAndAnomalyDetectorTool())

        # Register default strategies
        self.register_strategy(MomentumBreakoutStrategy())
        self.register_strategy(MeanReversionStrategy())
        self.register_strategy(NewsCatalystStrategy())

    def register_tool(self, tool: BaseTool):
        self.tools[tool.name] = tool
        print(f"[Toolbox] Registered Tool: {tool.name}")

    def register_strategy(self, strategy: BaseStrategy):
        self.strategies[strategy.name] = strategy
        print(f"[Toolbox] Registered Strategy: {strategy.name}")

    def get_tool(self, name: str) -> BaseTool:
        return self.tools.get(name)

    def get_strategy(self, name: str) -> BaseStrategy:
        return self.strategies.get(name)

    def list_tools(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": t.name,
                "description": t.description,
                "type": "QUANT_MATH_TOOL",
                "category": getattr(t, "category", "Analytical / Mathematical"),
                "signature": getattr(t, "signature", "execute(params: Dict[str, Any]) -> Dict[str, Any]"),
                "status": "active"
            }
            for t in self.tools.values()
        ]

    def list_strategies(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": s.name,
                "description": s.description,
                "type": "MARKET_STRATEGY",
                "category": getattr(s, "category", "Execution / Regime"),
                "signature": getattr(s, "signature", "evaluate(market_data: Dict[str, Any], hypothesis: Dict[str, Any]) -> Dict[str, Any]"),
                "status": "active"
            }
            for s in self.strategies.values()
        ]

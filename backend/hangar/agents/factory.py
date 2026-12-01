from hangar.agents.bot import BaseAgent
"""
Production-grade Multi-Agent Core:
- QUANT: Arithmetic algorithms, anomalies, MACD, RSI, volatility metrics
- TRACKER: Pinned news toasts, authenticity arbitration, institutional shifts & affiliations
- HYPOTHESIST: Forward chaining inference engine synthesizing directional moves & expected %
- BANKER: Financial executor, risk multiplier, position sizing, connects to strategies
- CRITIC: Post-trade judge, backward chaining root-cause analysis, accuracy matrix calibration
- DYNAMIC AGENT FACTORY: Spawns specialized sub-agents based on market regimes
- EXPERIENCE & WEIGHT CALIBRATION: Reinforcement / penalty updates on rules and agent weights
"""
from typing import Dict, Any, List, Optional
from datetime import datetime
import numpy as np


class DynamicAgentFactory:
    """
    DYNAMIC AGENT FACTORY: A template-driven agent generator that allows the Bot Hangar
    to spawn specialized sub-agents with customized rule-sets when specific market regimes are detected.
    """
    TEMPLATES = {
        "CRASH_DEFENDER": {
            "role": "Defensive hedging and rapid capital preservation",
            "focus": "volatility_spikes",
            "risk_multiplier": 0.35,
            "strategy": "mean_reversion"
        },
        "MOMENTUM_SCALPER": {
            "role": "High-velocity momentum tracking on confirmed breakouts",
            "focus": "volume_momentum",
            "risk_multiplier": 1.25,
            "strategy": "momentum_breakout"
        },
        "SENTIMENT_ARBITRAGEUR": {
            "role": "Fast reaction to high-authenticity pinned news toasts",
            "focus": "news_shock",
            "risk_multiplier": 1.10,
            "strategy": "news_catalyst"
        }
    }

    def __init__(self, hangar):
        self.hangar = hangar

    def spawn(self, name: str, template_type: str, custom_config: Dict[str, Any] = None) -> BaseAgent:
        template = self.TEMPLATES.get(template_type, {
            "role": "Custom specialized analyst",
            "focus": "general",
            "risk_multiplier": 1.0,
            "strategy": "momentum_breakout"
        })
        agent = BaseAgent(name, self.hangar)
        agent.agent_type = template_type
        agent.custom_config = {**template, **(custom_config or {})}
        self.hangar.custom_agents[name] = agent
        print(f"[DynamicAgentFactory] Spawned specialized sub-agent: '{name}' using template '{template_type}' (Role: {template['role']})")
        return agent

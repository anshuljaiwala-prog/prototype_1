"""
Example Environment Plugin:
Demonstrates how plugins attach to the Environment to extend platform capabilities.
"""
from environment.plugin_manager import PluginBase

class RiskAlertPlugin(PluginBase):
    name = "risk_alert_sentinel"
    version = "1.1.0"
    description = "Monitors Banker capital drawdown and broadcasts system alerts."

    def on_load(self):
        print(f"[{self.name}] Sentinel plugin activated. Subscribed to market and risk events.")
        self.env.event_bus.subscribe("market:quote", self.check_drawdown)

    async def check_drawdown(self, event):
        banker = self.env.bot_hangar.banker
        if banker.capital < 70000.0:
            print(f"[{self.name}] [ALERT] High portfolio drawdown! Capital: ${banker.capital:.2f}")

    def on_unload(self):
        print(f"[{self.name}] Sentinel plugin deactivated.")

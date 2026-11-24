"""
Pluggable UI/UX Shell Manager:
Enables dynamic swapping of front-end UI skins/templates at runtime.
Each shell provides its own template layout, styling, and interactions.
"""
import os
from typing import Dict, List, Optional
from fastapi.responses import HTMLResponse

class ShellManager:
    def __init__(self, shells_dir: str = "web/shells", active_shell: str = "default"):
        self.shells_dir = shells_dir
        self.active_shell_name = active_shell
        self.shells: Dict[str, str] = {}
        self.discover_shells()

    def discover_shells(self):
        if not os.path.exists(self.shells_dir):
            os.makedirs(self.shells_dir, exist_ok=True)
            return

        for item in os.listdir(self.shells_dir):
            shell_path = os.path.join(self.shells_dir, item)
            index_path = os.path.join(shell_path, "index.html")
            if os.path.isdir(shell_path) and os.path.exists(index_path):
                self.shells[item] = index_path
                print(f"[ShellManager] Found UI/UX Shell: '{item}'")

    def set_active_shell(self, shell_name: str) -> bool:
        if shell_name in self.shells:
            self.active_shell_name = shell_name
            print(f"[ShellManager] Active UI/UX shell set to: {shell_name}")
            return True
        return False

    def list_shells(self) -> List[str]:
        return list(self.shells.keys())

    def render_active_shell(self) -> HTMLResponse:
        self.discover_shells()
        path = self.shells.get(self.active_shell_name)
        if not path or not os.path.exists(path):
            # Fallback to first available
            if self.shells:
                self.active_shell_name = list(self.shells.keys())[0]
                path = self.shells[self.active_shell_name]
            else:
                return HTMLResponse("<h3>No UI/UX shells found in web/shells/</h3>", status_code=404)

        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        return HTMLResponse(content)

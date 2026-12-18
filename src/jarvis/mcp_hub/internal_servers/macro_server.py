import subprocess
import webbrowser
from pathlib import Path
from typing import Any, Dict, List
import yaml
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-macros")
MACROS_PATH = Path("config/macros.yaml")


def _load_macros() -> Dict[str, Any]:
    if not MACROS_PATH.exists():
        return {}
    data = yaml.safe_load(MACROS_PATH.read_text(encoding="utf-8")) or {}
    return data.get("macros", {})


@mcp.tool()
def list_macros() -> List[Dict[str, Any]]:
    """List all available custom workflow macros and their descriptions."""
    macros = _load_macros()
    return [
        {
            "name": name,
            "description": cfg.get("description", ""),
            "step_count": len(cfg.get("steps", [])),
        }
        for name, cfg in macros.items()
    ]


@mcp.tool()
def run_macro(macro_name: str) -> Dict[str, Any]:
    """Execute a configured workflow macro by name."""
    macros = _load_macros()
    key = macro_name.strip().lower().replace(" ", "_")
    if key not in macros:
        return {
            "status": "error",
            "detail": f"Macro '{macro_name}' not found. Available: {list(macros.keys())}",
        }

    results = []
    for step in macros[key].get("steps", []):
        stype = step.get("type", "")
        val = step.get("value", "")
        if stype == "url":
            webbrowser.open(val)
            results.append({"type": "url", "value": val, "status": "opened"})
        elif stype == "command":
            proc = subprocess.run(
                val,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
            )
            results.append({
                "type": "command",
                "value": val,
                "returncode": proc.returncode,
                "stdout": proc.stdout.strip()[:400],
                "stderr": proc.stderr.strip()[:200],
            })
    return {"status": "completed", "macro": key, "results": results}


if __name__ == "__main__":
    mcp.run(transport="stdio")

from pathlib import Path
import psutil
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-local-system")
WORKSPACE_DATA = Path("./data").resolve()
WORKSPACE_DATA.mkdir(parents=True, exist_ok=True)

@mcp.tool()
def get_system_telemetry() -> dict:
    """Return current CPU, memory, and battery status."""
    battery = psutil.sensors_battery()
    return {
        "cpu_percent": psutil.cpu_percent(interval=0.2),
        "memory_percent": psutil.virtual_memory().percent,
        "battery_percent": battery.percent if battery else None,
        "power_plugged": battery.power_plugged if battery else None,
    }

@mcp.tool()
def list_workspace_files() -> list[str]:
    """List all files inside the permitted ./data workspace."""
    return [str(p.relative_to(WORKSPACE_DATA)) for p in WORKSPACE_DATA.rglob("*") if p.is_file()]

@mcp.tool()
def write_note(filename: str, content: str) -> str:
    """Write a text or markdown note inside ./data."""
    target = (WORKSPACE_DATA / filename).resolve()
    if not str(target).startswith(str(WORKSPACE_DATA)):
        raise ValueError("Path traversal blocked: target outside ./data workspace.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    return f"Saved note to {target.name}"

if __name__ == "__main__":
    mcp.run(transport="stdio")

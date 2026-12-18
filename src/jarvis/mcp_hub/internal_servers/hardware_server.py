import os
import subprocess
from typing import Any, Dict, List, Optional
import httpx
import psutil
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-hardware-sensors")

POWER_PLANS = {
    "balanced": "381b4222-f694-41f0-9685-ff5bb260df2e",
    "high_performance": "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",
    "power_saver": "a1841308-3541-4fab-bc81-f71556f20b4a",
}


def _extract_lhm_sensors(node: Dict[str, Any], out: Dict[str, List[Dict[str, str]]]) -> None:
    text = str(node.get("Text", ""))
    value = str(node.get("Value", ""))
    sensor_type = str(node.get("Type", ""))

    if value and value != "-":
        if sensor_type == "Temperature" or "°C" in value:
            out["temperatures"].append({"name": text, "value": value})
        elif sensor_type == "Fan" or "RPM" in value:
            out["fans"].append({"name": text, "value": value})
        elif sensor_type == "Control" and "%" in value:
            out["fan_controls"].append({"name": text, "value": value})

    for child in node.get("Children", []) or []:
        if isinstance(child, dict):
            _extract_lhm_sensors(child, out)


def _fetch_lhm_sensors() -> Dict[str, Any]:
    url = os.getenv("LHM_URL", "http://127.0.0.1:8085/data.json")
    try:
        with httpx.Client(timeout=2.5) as client:
            res = client.get(url)
            res.raise_for_status()
            data = res.json()
        parsed: Dict[str, List[Dict[str, str]]] = {
            "temperatures": [],
            "fans": [],
            "fan_controls": [],
        }
        _extract_lhm_sensors(data, parsed)
        return {"connected": True, "source": url, **parsed}
    except Exception as exc:
        return {
            "connected": False,
            "source": url,
            "temperatures": [],
            "fans": [],
            "fan_controls": [],
            "hint": f"Start LibreHardwareMonitor and enable Options -> Remote Web Server (port 8085). ({exc})",
        }


@mcp.tool()
def get_hardware_telemetry() -> Dict[str, Any]:
    """Read laptop battery, CPU/RAM load, and fan/temperature sensors (via LibreHardwareMonitor)."""
    batt = psutil.sensors_battery()
    battery_info = (
        {
            "percent": round(batt.percent, 1),
            "plugged_in": bool(batt.power_plugged),
            "secs_left": batt.secsleft,
        }
        if batt
        else {"available": False}
    )
    vm = psutil.virtual_memory()
    return {
        "status": "ok",
        "cpu_percent": psutil.cpu_percent(interval=0.2),
        "ram_percent": vm.percent,
        "ram_used_gb": round(vm.used / (1024**3), 2),
        "ram_total_gb": round(vm.total / (1024**3), 2),
        "battery": battery_info,
        "sensors": _fetch_lhm_sensors(),
    }


@mcp.tool()
def get_brightness() -> Dict[str, Any]:
    """Get the current laptop screen brightness percentage."""
    try:
        import screen_brightness_control as sbc

        levels = sbc.get_brightness()
        return {"status": "ok", "brightness": levels[0] if isinstance(levels, list) and levels else levels}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def set_brightness(level: int) -> Dict[str, Any]:
    """Set the laptop screen brightness (0 to 100)."""
    clamped = max(0, min(100, int(level)))
    try:
        import screen_brightness_control as sbc

        sbc.set_brightness(clamped)
        return {"status": "ok", "brightness": clamped}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


def _get_audio_endpoint():
    from ctypes import POINTER, cast
    from comtypes import CLSCTX_ALL
    from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

    devices = AudioUtilities.GetSpeakers()
    interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
    return cast(interface, POINTER(IAudioEndpointVolume))


@mcp.tool()
def get_volume() -> Dict[str, Any]:
    """Get current Windows master volume percentage and mute state."""
    try:
        ep = _get_audio_endpoint()
        level = round(ep.GetMasterVolumeLevelScalar() * 100)
        muted = bool(ep.GetMute())
        return {"status": "ok", "volume": level, "muted": muted}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def set_volume(level: Optional[int] = None, mute: Optional[bool] = None) -> Dict[str, Any]:
    """Set Windows master volume (0 to 100) and/or toggle mute."""
    try:
        ep = _get_audio_endpoint()
        if level is not None:
            clamped = max(0, min(100, int(level)))
            ep.SetMasterVolumeLevelScalar(clamped / 100.0, None)
        if mute is not None:
            ep.SetMute(1 if mute else 0, None)
        return {
            "status": "ok",
            "volume": round(ep.GetMasterVolumeLevelScalar() * 100),
            "muted": bool(ep.GetMute()),
        }
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def set_power_plan(mode: str = "balanced") -> Dict[str, Any]:
    """Switch Windows power plan: balanced, high_performance, or power_saver."""
    key = mode.strip().lower().replace(" ", "_")
    guid = POWER_PLANS.get(key)
    if not guid:
        return {"status": "error", "detail": f"Unknown mode '{mode}'. Use: {list(POWER_PLANS.keys())}"}
    try:
        proc = subprocess.run(
            ["powercfg", "/setactive", guid],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if proc.returncode != 0:
            return {"status": "error", "detail": proc.stderr.strip() or proc.stdout.strip()}
        return {"status": "ok", "mode": key, "guid": guid}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")

import ctypes
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List
import psutil
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-app-connections")

MEDIA_KEYS = {
    "play_pause": 0xB3,
    "next": 0xB0,
    "previous": 0xB1,
    "stop": 0xB2,
}

APP_ALIASES = {
    "whatsapp": ["cmd", "/c", "start", "", "whatsapp:"],
    "spotify": ["cmd", "/c", "start", "", "spotify:"],
    "vscode": ["code"],
    "chrome": ["cmd", "/c", "start", "", "chrome"],
    "brave": ["cmd", "/c", "start", "", "brave"],
    "edge": ["cmd", "/c", "start", "", "msedge"],
    "discord": ["cmd", "/c", "start", "", "discord:"],
    "terminal": ["wt"],
    "notepad": ["notepad"],
    "calculator": ["calc"],
    "explorer": ["explorer"],
    "settings": ["cmd", "/c", "start", "", "ms-settings:"],
    "taskmgr": ["taskmgr"],
}

PROCESS_ALIASES = {
    "vscode": ["code.exe"],
    "edge": ["msedge.exe"],
    "chrome": ["chrome.exe"],
    "brave": ["brave.exe"],
    "whatsapp": ["whatsapp.exe", "whatsapp.root.exe"],
    "spotify": ["spotify.exe"],
    "discord": ["discord.exe"],
    "terminal": ["windowsterminal.exe"],
    "notepad": ["notepad.exe"],
    "calculator": ["calculatorapp.exe", "calc.exe"],
}

PROTECTED_PROCESSES = {
    "system",
    "system idle process",
    "registry",
    "smss.exe",
    "csrss.exe",
    "wininit.exe",
    "services.exe",
    "lsass.exe",
    "svchost.exe",
    "dwm.exe",
    "explorer.exe",
}


def _find_window(title_query: str):
    import pygetwindow as gw

    q = title_query.strip().lower()
    for win in gw.getAllWindows():
        if win.title and q in win.title.lower():
            return win
    return None


def _query_installed_apps() -> List[Dict[str, str]]:
    """Query Windows Start Menu / UWP installed apps via Get-StartApps."""
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-Command", "Get-StartApps | ConvertTo-Json -Compress"],
        capture_output=True,
        text=True,
        timeout=15,
    )
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    raw = json.loads(proc.stdout)
    if isinstance(raw, dict):
        raw = [raw]
    return [
        {"name": str(item.get("Name", "")), "app_id": str(item.get("AppID", ""))}
        for item in raw
        if item.get("Name") and item.get("AppID")
    ]


@mcp.tool()
def list_installed_apps(query: str = "", limit: int = 40) -> Dict[str, Any]:
    """List installed Windows applications (Store/UWP and desktop), optionally filtered by name."""
    try:
        apps = _query_installed_apps()
        q = query.strip().lower()
        if q:
            apps = [a for a in apps if q in a["name"].lower()]
        return {"status": "ok", "count": len(apps), "apps": apps[: max(1, min(limit, 200))]}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def list_open_windows() -> Dict[str, Any]:
    """List currently open visible application windows."""
    try:
        import pygetwindow as gw

        active = gw.getActiveWindow()
        active_title = active.title if active else None
        windows: List[Dict[str, Any]] = []
        for win in gw.getAllWindows():
            if win.title and win.title.strip():
                windows.append(
                    {
                        "title": win.title.strip(),
                        "is_active": win.title == active_title,
                        "is_minimized": bool(win.isMinimized),
                        "is_maximized": bool(win.isMaximized),
                    }
                )
        return {"status": "ok", "count": len(windows), "windows": windows}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def control_window(title_query: str, action: str = "focus") -> Dict[str, Any]:
    """Control an open window by partial title: focus, minimize, maximize, restore, or close."""
    act = action.strip().lower()
    if act not in {"focus", "minimize", "maximize", "restore", "close"}:
        return {"status": "error", "detail": f"Invalid action '{action}'. Use focus, minimize, maximize, restore, or close."}
    try:
        win = _find_window(title_query)
        if not win:
            return {"status": "error", "detail": f"No window matching '{title_query}' found."}

        if act == "focus":
            if win.isMinimized:
                win.restore()
            win.activate()
        elif act == "minimize":
            win.minimize()
        elif act == "maximize":
            win.maximize()
        elif act == "restore":
            win.restore()
        elif act == "close":
            win.close()

        return {"status": "ok", "title": win.title, "action": act}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def snap_window(title_query: str, side: str = "left") -> Dict[str, Any]:
    """Snap a window to the left or right half of the primary screen."""
    target = side.strip().lower()
    if target not in {"left", "right"}:
        return {"status": "error", "detail": "Side must be 'left' or 'right'."}
    try:
        win = _find_window(title_query)
        if not win:
            return {"status": "error", "detail": f"No window matching '{title_query}' found."}

        user32 = ctypes.windll.user32
        screen_w = user32.GetSystemMetrics(0)
        screen_h = user32.GetSystemMetrics(1)
        half_w = screen_w // 2

        if win.isMinimized or win.isMaximized:
            win.restore()
        win.resizeTo(half_w, screen_h - 40)
        win.moveTo(0 if target == "left" else half_w, 0)
        win.activate()
        return {"status": "ok", "title": win.title, "side": target}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def media_control(action: str = "play_pause") -> Dict[str, Any]:
    """Control system media playback: play_pause, next, previous, or stop."""
    key = action.strip().lower()
    vk = MEDIA_KEYS.get(key)
    if vk is None:
        return {"status": "error", "detail": f"Invalid media action '{action}'. Use: {list(MEDIA_KEYS.keys())}"}
    try:
        user32 = ctypes.windll.user32
        user32.keybd_event(vk, 0, 0, 0)
        user32.keybd_event(vk, 0, 2, 0)
        return {"status": "ok", "action": key}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def open_vscode_workspace(folder_path: str) -> Dict[str, Any]:
    """Open a local project folder or file in VS Code."""
    path = Path(folder_path).expanduser().resolve()
    if not path.exists():
        return {"status": "error", "detail": f"Path does not exist: {path}"}
    try:
        subprocess.Popen(["cmd", "/c", "code", str(path)])
        return {"status": "ok", "path": str(path)}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def launch_app(app_name: str) -> Dict[str, Any]:
    """Launch any installed Windows application by alias, Start Menu name, or executable/URL."""
    raw = app_name.strip()
    key = raw.lower()
    cmd = APP_ALIASES.get(key)
    try:
        if cmd:
            subprocess.Popen(cmd)
            return {"status": "ok", "app": raw, "method": "alias"}

        # Dynamic lookup across all installed Windows apps
        installed = _query_installed_apps()
        match = next((a for a in installed if a["name"].lower() == key), None) or next(
            (a for a in installed if key in a["name"].lower()), None
        )
        if match:
            subprocess.Popen(["explorer.exe", f"shell:AppsFolder\\{match['app_id']}"])
            return {"status": "ok", "app": match["name"], "app_id": match["app_id"], "method": "start_apps"}

        os.startfile(raw)
        return {"status": "ok", "app": raw, "method": "startfile"}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def close_app(app_name: str, force: bool = False) -> Dict[str, Any]:
    """Closing protocol: gracefully closes matching windows, then terminates app processes safely."""
    q = app_name.strip().lower()
    if not q:
        return {"status": "error", "detail": "Application name is required."}

    target_names = set(PROCESS_ALIASES.get(q, []))
    if any(t in PROTECTED_PROCESSES for t in target_names) or q in PROTECTED_PROCESSES or f"{q}.exe" in PROTECTED_PROCESSES:
        return {"status": "blocked", "detail": f"'{app_name}' is a protected Windows system process."}

    closed_windows: List[str] = []
    try:
        import pygetwindow as gw

        for win in gw.getAllWindows():
            if win.title and q in win.title.lower():
                try:
                    win.close()
                    closed_windows.append(win.title.strip())
                except Exception:
                    pass
    except Exception:
        pass

    terminated_pids: List[int] = []
    current_pid = os.getpid()
    for proc in psutil.process_iter(["pid", "name"]):
        try:
            pid = proc.info["pid"]
            pname = (proc.info["name"] or "").lower()
            if pid == current_pid or pname in PROTECTED_PROCESSES:
                continue
            matched = (pname in target_names) or (q in pname.removesuffix(".exe"))
            if matched:
                if force:
                    proc.kill()
                else:
                    proc.terminate()
                terminated_pids.append(pid)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue

    if not closed_windows and not terminated_pids:
        return {"status": "not_found", "app": app_name, "detail": f"No running windows or processes matched '{app_name}'."}

    return {
        "status": "ok",
        "app": app_name,
        "force": force,
        "closed_windows": closed_windows,
        "terminated_pids": terminated_pids,
    }



@mcp.tool()
def play_spotify(query: str = "") -> Dict[str, Any]:
    """Play/resume Spotify, or open Spotify directly to a song/artist search."""
    import time
    from urllib.parse import quote

    q = query.strip()
    try:
        is_running = any((proc.info.get("name") or "").lower() == "spotify.exe" for proc in psutil.process_iter(["name"]))
        if q:
            subprocess.Popen(["cmd", "/c", "start", "", f"spotify:search:{quote(q)}"])
            time.sleep(2.5 if not is_running else 1.2)
            win = _find_window("spotify")
            if win:
                if win.isMinimized:
                    win.restore()
                win.activate()
            return {"status": "ok", "action": "search", "query": q, "detail": f"Opened Spotify search for '{q}'."}
        else:
            if not is_running:
                subprocess.Popen(["cmd", "/c", "start", "", "spotify:"])
                time.sleep(3.0)
            media_control("play_pause")
            return {"status": "ok", "action": "play_pause", "detail": "Triggered Spotify playback."}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}

if __name__ == "__main__":
    mcp.run(transport="stdio")

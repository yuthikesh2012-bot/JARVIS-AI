import ctypes
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-app-connections")

MEDIA_KEYS = {
    "play_pause": 0xB3,
    "next": 0xB0,
    "previous": 0xB1,
    "stop": 0xB2,
}

APP_ALIASES = {
    "vscode": ["code"],
    "chrome": ["cmd", "/c", "start", "", "chrome"],
    "edge": ["cmd", "/c", "start", "", "msedge"],
    "spotify": ["cmd", "/c", "start", "", "spotify:"],
    "terminal": ["wt"],
    "notepad": ["notepad"],
    "calculator": ["calc"],
    "explorer": ["explorer"],
}


def _find_window(title_query: str):
    import pygetwindow as gw

    q = title_query.strip().lower()
    for win in gw.getAllWindows():
        if win.title and q in win.title.lower():
            return win
    return None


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
    """Launch a known Windows application alias or executable/URL."""
    key = app_name.strip().lower()
    cmd = APP_ALIASES.get(key)
    try:
        if cmd:
            subprocess.Popen(cmd)
        else:
            os.startfile(app_name.strip())
        return {"status": "ok", "app": app_name.strip()}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")

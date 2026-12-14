import subprocess
import time
from typing import Dict, List
import httpx
from bs4 import BeautifulSoup
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-os-web")

ALLOWED_APPS: Dict[str, List[str]] = {
    "notepad": ["notepad.exe"],
    "calculator": ["calc.exe"],
    "explorer": ["explorer.exe"],
    "chrome": ["cmd", "/c", "start", "chrome"],
    "edge": ["cmd", "/c", "start", "msedge"],
    "vscode": ["cmd", "/c", "start", "code"],
    "terminal": ["wt.exe"],
}

@mcp.tool()
def launch_application(app_name: str) -> str:
    """Launch a whitelisted Windows application (notepad, calculator, explorer, chrome, edge, vscode, terminal)."""
    key = app_name.strip().lower()
    if key not in ALLOWED_APPS:
        return f"Application '{app_name}' is not in the allowed whitelist: {list(ALLOWED_APPS.keys())}"
    subprocess.Popen(ALLOWED_APPS[key], shell=False)
    time.sleep(0.8)
    return f"Launched {key}."

@mcp.tool()
def inspect_active_window(max_controls: int = 35) -> dict:
    """Inspect the active foreground window's Windows UI Automation (UIA) accessibility controls."""
    from pywinauto import Desktop

    desktop = Desktop(backend="uia")
    win = desktop.active()
    controls = []
    for ctrl in win.descendants():
        if len(controls) >= max_controls:
            break
        try:
            name = (ctrl.window_text() or "").strip()
            ctype = ctrl.friendly_class_name()
            if name and ctype in {"Button", "Edit", "Document", "MenuItem", "TabItem", "ComboBox", "CheckBox", "Hyperlink"}:
                controls.append({"type": ctype, "name": name[:80]})
        except Exception:
            continue
    return {
        "window_title": win.window_text(),
        "interactive_controls": controls,
    }

@mcp.tool()
def click_ui_control(control_name: str) -> str:
    """Click an interactive button, tab, or menu item by its exact or partial accessible name in the active window."""
    from pywinauto import Desktop

    desktop = Desktop(backend="uia")
    win = desktop.active()
    target = win.child_window(title_re=f".*{control_name}.*", found_index=0)
    target.click_input()
    return f"Clicked control matching '{control_name}' in '{win.window_text()}'."

@mcp.tool()
def type_into_control(text: str, control_name: str = "", press_enter: bool = False) -> str:
    """Type text into a named Edit/Document control in the active window, or into the currently focused field if control_name is empty."""
    import pyautogui
    from pywinauto import Desktop

    desktop = Desktop(backend="uia")
    win = desktop.active()
    if control_name:
        target = win.child_window(title_re=f".*{control_name}.*", found_index=0)
        target.click_input()
    pyautogui.write(text, interval=0.02)
    if press_enter:
        pyautogui.press("enter")
    return f"Typed text into '{control_name or 'focused control'}'."

@mcp.tool()
def web_search(query: str, max_results: int = 5) -> list[dict]:
    """Search the web for current news, facts, documentation, or real-time information."""
    from ddgs import DDGS

    results = []
    with DDGS() as ddgs:
        for r in ddgs.text(query, max_results=max_results):
            results.append(
                {
                    "title": r.get("title", ""),
                    "url": r.get("href", ""),
                    "snippet": r.get("body", ""),
                }
            )
    return results

@mcp.tool()
def read_webpage(url: str, max_chars: int = 4000) -> str:
    """Fetch a webpage URL and extract clean readable text."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) JARVIS-Assistant/2.0"}
    with httpx.Client(timeout=15.0, follow_redirects=True, headers=headers) as client:
        resp = client.get(url)
        resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    text = " ".join(soup.get_text(separator=" ").split())
    return text[:max_chars]

if __name__ == "__main__":
    mcp.run(transport="stdio")

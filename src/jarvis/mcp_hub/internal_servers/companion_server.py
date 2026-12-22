import json
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List
import psutil
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-personal-companion")

DATA_DIR = Path("data")
TASKS_FILE = DATA_DIR / "personal_tasks.json"
JOURNAL_FILE = DATA_DIR / "companion_journal.json"


def _load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


@mcp.tool()
def daily_briefing() -> Dict[str, Any]:
    """Generate a friendly, time-aware personal briefing with pending tasks, recent mood, and laptop status."""
    now = datetime.now()
    hour = now.hour
    if 5 <= hour < 12:
        greeting = "Good morning, Yuthikesh! Ready to crush the day?"
    elif 12 <= hour < 17:
        greeting = "Hey Yuthikesh! Hope your afternoon is going smoothly."
    elif 17 <= hour < 22:
        greeting = "Good evening, Yuthikesh! Wrapping up work or hitting a session?"
    else:
        greeting = "Burning the midnight oil, Yuthikesh? Don't forget to grab some rest soon."

    tasks = [t for t in _load_json(TASKS_FILE, []) if not t.get("done")]
    journal = _load_json(JOURNAL_FILE, [])
    last_checkin = journal[-1] if journal else None

    batt = psutil.sensors_battery()
    battery_info = f"{batt.percent}% ({'charging' if batt.power_plugged else 'on battery'})" if batt else "N/A"

    return {
        "status": "ok",
        "time": now.strftime("%I:%M %p, %A %b %d"),
        "greeting": greeting,
        "pending_tasks_count": len(tasks),
        "pending_tasks": tasks[:5],
        "last_checkin": last_checkin,
        "battery": battery_info,
    }


@mcp.tool()
def add_personal_task(title: str, due: str = "", priority: str = "normal") -> Dict[str, Any]:
    """Add a personal reminder or to-do item (priority: low, normal, high)."""
    clean = title.strip()
    if not clean:
        return {"status": "error", "detail": "Task title cannot be empty."}

    tasks: List[Dict[str, Any]] = _load_json(TASKS_FILE, [])
    task_id = max((t.get("id", 0) for t in tasks), default=0) + 1
    item = {
        "id": task_id,
        "title": clean,
        "due": due.strip(),
        "priority": priority.strip().lower() if priority.strip().lower() in {"low", "normal", "high"} else "normal",
        "done": False,
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }
    tasks.append(item)
    _save_json(TASKS_FILE, tasks)
    return {"status": "ok", "task": item}


@mcp.tool()
def list_personal_tasks(include_completed: bool = False) -> Dict[str, Any]:
    """List personal tasks and reminders."""
    tasks: List[Dict[str, Any]] = _load_json(TASKS_FILE, [])
    if not include_completed:
        tasks = [t for t in tasks if not t.get("done")]
    return {"status": "ok", "count": len(tasks), "tasks": tasks}


@mcp.tool()
def complete_personal_task(task_id: int) -> Dict[str, Any]:
    """Mark a personal task as completed by its numeric ID."""
    tasks: List[Dict[str, Any]] = _load_json(TASKS_FILE, [])
    for t in tasks:
        if t.get("id") == task_id:
            t["done"] = True
            t["completed_at"] = datetime.now().isoformat(timespec="seconds")
            _save_json(TASKS_FILE, tasks)
            return {"status": "ok", "task": t}
    return {"status": "error", "detail": f"Task #{task_id} not found."}


@mcp.tool()
def check_in_mood(mood: str, note: str = "") -> Dict[str, Any]:
    """Log a friendly check-in (mood, energy level, or what you're up to) for personal continuity."""
    journal: List[Dict[str, Any]] = _load_json(JOURNAL_FILE, [])
    entry = {
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "mood": mood.strip(),
        "note": note.strip(),
    }
    journal.append(entry)
    _save_json(JOURNAL_FILE, journal[-50:])
    return {"status": "ok", "entry": entry}


if __name__ == "__main__":
    mcp.run(transport="stdio")

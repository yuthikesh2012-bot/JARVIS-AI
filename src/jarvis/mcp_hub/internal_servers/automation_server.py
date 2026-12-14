import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-automation")
DB_PATH = Path("data/database/jarvis.db")
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

def _init_table() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("""
        CREATE TABLE IF NOT EXISTS scheduled_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            action_prompt TEXT NOT NULL,
            run_at TEXT NOT NULL,
            interval_minutes INTEGER DEFAULT 0,
            status TEXT DEFAULT 'pending'
        );
    """)
    conn.commit()
    return conn

@mcp.tool()
def schedule_task(title: str, delay_minutes: int, action_prompt: str = "", repeat_every_minutes: int = 0) -> str:
    """Schedule a one-off reminder or recurring autonomous task after delay_minutes."""
    run_at = (datetime.now(timezone.utc) + timedelta(minutes=max(1, delay_minutes))).isoformat()
    prompt = action_prompt.strip() or f"Remind Yuthikesh: {title}"
    with _init_table() as conn:
        cur = conn.execute(
            "INSERT INTO scheduled_tasks (title, action_prompt, run_at, interval_minutes, status) VALUES (?, ?, ?, ?, 'pending')",
            (title, prompt, run_at, max(0, repeat_every_minutes)),
        )
        task_id = cur.lastrowid
    mode = f"recurring every {repeat_every_minutes}m" if repeat_every_minutes > 0 else "one-time"
    return f"Scheduled task #{task_id} ('{title}', {mode}) in {delay_minutes} minute(s)."

@mcp.tool()
def list_scheduled_tasks() -> list[dict]:
    """Return all pending scheduled tasks and reminders."""
    with _init_table() as conn:
        rows = conn.execute(
            "SELECT id, title, action_prompt, run_at, interval_minutes FROM scheduled_tasks WHERE status = 'pending' ORDER BY run_at ASC"
        ).fetchall()
    return [dict(r) for r in rows]

@mcp.tool()
def cancel_scheduled_task(task_id: int) -> str:
    """Cancel a pending scheduled task by its numeric ID."""
    with _init_table() as conn:
        cur = conn.execute("UPDATE scheduled_tasks SET status = 'cancelled' WHERE id = ? AND status = 'pending'", (task_id,))
        if cur.rowcount == 0:
            return f"No pending task found with ID #{task_id}."
    return f"Cancelled scheduled task #{task_id}."

if __name__ == "__main__":
    mcp.run(transport="stdio")

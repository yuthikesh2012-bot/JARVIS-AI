import asyncio
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
import psutil

class ProactiveEngine:
    """Runs background task triggers and system health watchdogs without blocking user I/O."""

    def __init__(self, db_path: Path = Path("data/database/jarvis.db")):
        self.db_path = db_path
        self._last_battery_warn = 0.0
        self._last_ram_warn = 0.0

    def _poll_due_tasks(self) -> list[dict]:
        if not self.db_path.exists():
            return []
        now = datetime.now(timezone.utc)
        now_iso = now.isoformat()
        due = []
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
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
            rows = conn.execute(
                "SELECT * FROM scheduled_tasks WHERE status = 'pending' AND run_at <= ?",
                (now_iso,),
            ).fetchall()

            for r in rows:
                due.append(dict(r))
                if r["interval_minutes"] and r["interval_minutes"] > 0:
                    next_run = (now + timedelta(minutes=r["interval_minutes"])).isoformat()
                    conn.execute("UPDATE scheduled_tasks SET run_at = ? WHERE id = ?", (next_run, r["id"]))
                else:
                    conn.execute("UPDATE scheduled_tasks SET status = 'completed' WHERE id = ?", (r["id"],))
            conn.commit()
        return due

    def _check_vitals(self) -> list[str]:
        alerts = []
        loop_now = asyncio.get_running_loop().time()

        mem = psutil.virtual_memory().percent
        if mem >= 92.0 and (loop_now - self._last_ram_warn) > 600:
            self._last_ram_warn = loop_now
            alerts.append(f"High memory usage detected ({mem:.0f}% RAM in use).")

        batt = psutil.sensors_battery()
        if batt and not batt.power_plugged and batt.percent <= 20 and (loop_now - self._last_battery_warn) > 600:
            self._last_battery_warn = loop_now
            alerts.append(f"Battery low at {batt.percent}% (unplugged).")

        return alerts

    async def run_loop(self, stop_event: asyncio.Event) -> None:
        while not stop_event.is_set():
            try:
                for task in self._poll_due_tasks():
                    print(f"\n[JARVIS PROACTIVE TRIGGER] #{task['id']} {task['title']}: {task['action_prompt']}\nYou> ", end="", flush=True)
                for alert in self._check_vitals():
                    print(f"\n[JARVIS WATCHDOG ALERT] {alert}\nYou> ", end="", flush=True)
            except Exception:
                pass
            await asyncio.sleep(5.0)

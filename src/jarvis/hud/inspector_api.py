import sqlite3
from pathlib import Path
from typing import Any, Dict, List
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import HTMLResponse

router = APIRouter(tags=["inspector"])

DEFAULT_DB_CANDIDATES = [
    Path("data/jarvis_memory.db"),
    Path("data/memory.db"),
    Path("data/jarvis.db"),
]


def _resolve_db_path(override: Path | None = None) -> Path:
    if override is not None:
        return override
    for candidate in DEFAULT_DB_CANDIDATES:
        if candidate.exists():
            return candidate
    db_files = sorted(Path("data").glob("*.db")) if Path("data").exists() else []
    if db_files:
        return db_files[0]
    return DEFAULT_DB_CANDIDATES[0]


def _get_tables(conn: sqlite3.Connection) -> List[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    return [r[0] for r in rows]


@router.get("/api/inspector/memories")
def list_memories(
    q: str = Query(default="", description="Optional search filter"),
    limit: int = Query(default=50, ge=1, le=200),
    db_path: Path | None = None,
) -> Dict[str, Any]:
    path = _resolve_db_path(db_path)
    if not path.exists():
        return {"db": str(path), "items": [], "count": 0}

    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        tables = _get_tables(conn)
        target = next((t for t in ("memories", "memory", "facts", "documents") if t in tables), None)
        if not target:
            return {"db": str(path), "table": None, "items": [], "count": 0}

        cols = [r[1] for r in conn.execute(f"PRAGMA table_info({target})").fetchall()]
        text_cols = [c for c in cols if c not in {"id", "created_at", "timestamp"}] or cols

        if q.strip():
            like = f"%{q.strip()}%"
            where = " OR ".join(f"CAST({c} AS TEXT) LIKE ?" for c in text_cols)
            rows = conn.execute(
                f"SELECT * FROM {target} WHERE {where} ORDER BY rowid DESC LIMIT ?",
                (*([like] * len(text_cols)), limit),
            ).fetchall()
        else:
            rows = conn.execute(
                f"SELECT * FROM {target} ORDER BY rowid DESC LIMIT ?",
                (limit,),
            ).fetchall()

        items = [dict(r) for r in rows]
        return {"db": str(path), "table": target, "items": items, "count": len(items)}


@router.delete("/api/inspector/memories/{item_id}")
def delete_memory(item_id: int, db_path: Path | None = None) -> Dict[str, Any]:
    path = _resolve_db_path(db_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Memory database not found")

    with sqlite3.connect(path) as conn:
        tables = _get_tables(conn)
        target = next((t for t in ("memories", "memory", "facts", "documents") if t in tables), None)
        if not target:
            raise HTTPException(status_code=404, detail="No memory table found")

        cur = conn.execute(f"DELETE FROM {target} WHERE rowid = ?", (item_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Memory ID {item_id} not found")
        return {"status": "deleted", "id": item_id, "table": target}


@router.get("/api/inspector/audit")
def list_audit_logs(limit: int = Query(default=40, ge=1, le=200)) -> Dict[str, Any]:
    log_candidates = [Path("data/audit.log"), Path("logs/audit.log"), Path("data/jarvis.log")]
    for log_path in log_candidates:
        if log_path.exists():
            lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
            return {"source": str(log_path), "entries": lines[-limit:][::-1]}
    return {"source": None, "entries": []}


@router.get("/inspector", response_class=HTMLResponse)
def inspector_page() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>J.A.R.V.I.S. // Memory & Audit Inspector</title>
<style>
  body { background:#0b0b0e; color:#f3f4f6; font-family:Segoe UI,system-ui,sans-serif; margin:0; padding:24px; }
  h1 { color:#ef4444; letter-spacing:2px; font-size:20px; margin:0 0 16px; }
  .bar { display:flex; gap:10px; margin-bottom:16px; }
  input { flex:1; background:#141419; border:1px solid #3f1d24; color:#fff; padding:10px 12px; border-radius:8px; }
  button { background:#dc2626; color:#fff; border:none; padding:10px 16px; border-radius:8px; cursor:pointer; font-weight:600; }
  button:hover { background:#ef4444; }
  .grid { display:grid; grid-template-columns:2fr 1fr; gap:18px; }
  .card { background:rgba(20,20,25,0.85); border:1px solid #3f1d24; border-radius:12px; padding:16px; }
  .item { border-bottom:1px solid #27272a; padding:10px 0; display:flex; justify-content:space-between; gap:12px; align-items:flex-start; }
  .item:last-child { border-bottom:none; }
  pre { margin:0; white-space:pre-wrap; font-size:12px; color:#d4d4d8; }
  .del { background:#3f1d24; font-size:12px; padding:6px 10px; }
</style>
</head>
<body>
  <h1>J.A.R.V.I.S. // MEMORY &amp; SECURITY AUDIT INSPECTOR</h1>
  <div class="bar">
    <input id="q" placeholder="Search SQLite memories..." onkeydown="if(event.key==='Enter')loadAll()" />
    <button onclick="loadAll()">Search / Refresh</button>
    <button onclick="window.location.href='/'">Back to HUD</button>
  </div>
  <div class="grid">
    <div class="card"><h3>Stored Memories (<span id="mcount">0</span>)</h3><div id="memories"></div></div>
    <div class="card"><h3>Recent Audit Feed</h3><div id="audit"></div></div>
  </div>
<script>
async function loadAll() {
  const q = encodeURIComponent(document.getElementById('q').value || '');
  const m = await (await fetch('/api/inspector/memories?q=' + q)).json();
  document.getElementById('mcount').textContent = m.count || 0;
  const mEl = document.getElementById('memories');
  mEl.innerHTML = (m.items || []).map(row => {
    const id = row.id ?? row.rowid ?? '';
    return `<div class="item"><pre>${JSON.stringify(row, null, 2)}</pre>${id !== '' ? `<button class="del" onclick="delMem(${id})">Delete</button>` : ''}</div>`;
  }).join('') || '<pre>No matching memories found.</pre>';

  const a = await (await fetch('/api/inspector/audit')).json();
  document.getElementById('audit').innerHTML = (a.entries || []).map(e => `<div class="item"><pre>${e}</pre></div>`).join('') || '<pre>No audit entries yet.</pre>';
}
async function delMem(id) {
  await fetch('/api/inspector/memories/' + id, { method: 'DELETE' });
  loadAll();
}
loadAll();
</script>
</body>
</html>"""

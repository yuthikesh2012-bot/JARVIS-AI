import subprocess
import sys
from pathlib import Path
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-code-sandbox")
REPO_ROOT = Path(".").resolve()
WORKSPACE_DIR = Path("./data/workspace").resolve()
WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)

def _safe_path(filename: str) -> Path:
    target = (WORKSPACE_DIR / filename).resolve()
    if not str(target).startswith(str(WORKSPACE_DIR)):
        raise ValueError("Path traversal blocked: files must stay inside ./data/workspace.")
    return target

@mcp.tool()
def write_workspace_code(filename: str, code: str) -> str:
    """Create or overwrite a source code file inside ./data/workspace."""
    target = _safe_path(filename)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(code, encoding="utf-8")
    return f"Saved {len(code)} characters to ./data/workspace/{filename}"

@mcp.tool()
def read_workspace_code(filename: str) -> str:
    """Read the contents of a file inside ./data/workspace."""
    target = _safe_path(filename)
    if not target.exists():
        return f"File not found: {filename}"
    return target.read_text(encoding="utf-8", errors="ignore")

@mcp.tool()
def run_python_sandbox(filename: str, timeout_seconds: int = 15) -> dict:
    """Execute a Python script located in ./data/workspace inside a restricted subprocess."""
    target = _safe_path(filename)
    if not target.exists():
        return {"status": "error", "message": f"Script not found: {filename}"}

    capped_timeout = min(max(1, timeout_seconds), 30)
    try:
        proc = subprocess.run(
            [sys.executable, "-I", str(target)],
            cwd=str(WORKSPACE_DIR),
            capture_output=True,
            text=True,
            timeout=capped_timeout,
        )
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout[:4000],
            "stderr": proc.stderr[:4000],
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout", "message": f"Execution exceeded {capped_timeout}s limit."}

@mcp.tool()
def git_status() -> str:
    """Inspect git repository status in the JARVIS-AI project root."""
    proc = subprocess.run(["git", "status", "--short"], cwd=str(REPO_ROOT), capture_output=True, text=True)
    return proc.stdout.strip() or "Working tree clean (or git repository not initialized yet)."

@mcp.tool()
def git_commit_push(commit_message: str) -> dict:
    """Stage all tracked/untracked changes, commit with commit_message, and push to origin."""
    add_p = subprocess.run(["git", "add", "."], cwd=str(REPO_ROOT), capture_output=True, text=True)
    if add_p.returncode != 0:
        return {"status": "error", "step": "git add", "stderr": add_p.stderr}
    commit_p = subprocess.run(["git", "commit", "-m", commit_message], cwd=str(REPO_ROOT), capture_output=True, text=True)
    push_p = subprocess.run(["git", "push"], cwd=str(REPO_ROOT), capture_output=True, text=True)
    return {
        "commit_rc": commit_p.returncode,
        "commit_out": (commit_p.stdout + commit_p.stderr).strip(),
        "push_rc": push_p.returncode,
        "push_out": (push_p.stdout + push_p.stderr).strip(),
    }

if __name__ == "__main__":
    mcp.run(transport="stdio")

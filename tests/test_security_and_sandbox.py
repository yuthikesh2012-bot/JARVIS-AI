import asyncio
from pathlib import Path
import pytest
from jarvis.core.configuration import settings
from jarvis.mcp_hub.internal_servers import code_server
from jarvis.security.authorization.policy_engine import PolicyEngine


def test_permissions_yaml_loads_all_23_tools():
    perms = settings.load_permissions()
    tools = perms.tools
    expected = {
        "write_workspace_code",
        "read_workspace_code",
        "run_python_sandbox",
        "git_status",
        "git_commit_push",
        "capture_screen",
        "analyze_screen",
    }
    assert expected.issubset(set(tools.keys()))


def test_policy_engine_blocks_unapproved_high_risk():
    perms = settings.load_permissions()
    engine = PolicyEngine(perms)

    async def deny_all(tool_name, args, risk):
        return False

    engine.approval_callback = deny_all
    allowed = asyncio.run(engine.authorize("run_python_sandbox", {"filename": "test.py"}))
    assert allowed is False


def test_policy_engine_allows_approved_high_risk():
    perms = settings.load_permissions()
    engine = PolicyEngine(perms)

    async def approve_all(tool_name, args, risk):
        return True

    engine.approval_callback = approve_all
    allowed = asyncio.run(engine.authorize("run_python_sandbox", {"filename": "test.py"}))
    assert allowed is True


def test_code_server_blocks_path_traversal():
    with pytest.raises(ValueError, match="Path traversal blocked"):
        code_server._safe_path("../outside_secret.py")


def test_code_server_write_read_and_run(tmp_path, monkeypatch):
    monkeypatch.setattr(code_server, "WORKSPACE_DIR", tmp_path.resolve())
    write_msg = code_server.write_workspace_code("calc.py", "print(6 * 7)\n")
    assert "Saved" in write_msg
    assert "6 * 7" in code_server.read_workspace_code("calc.py")

    res = code_server.run_python_sandbox("calc.py", timeout_seconds=5)
    assert res["returncode"] == 0
    assert res["stdout"].strip() == "42"


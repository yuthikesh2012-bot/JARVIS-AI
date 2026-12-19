from types import SimpleNamespace
from jarvis.mcp_hub.internal_servers import apps_server


def test_control_window_validates_action_and_focuses(monkeypatch):
    bad = apps_server.control_window("Code", "explode")
    assert bad["status"] == "error"

    called = []

    class FakeWin:
        title = "JARVIS-AI - Visual Studio Code"
        isMinimized = False
        isMaximized = False

        def activate(self):
            called.append("activate")

    monkeypatch.setattr(apps_server, "_find_window", lambda q: FakeWin())
    ok = apps_server.control_window("Visual Studio", "focus")
    assert ok["status"] == "ok"
    assert called == ["activate"]


def test_media_control_rejects_unknown_action():
    res = apps_server.media_control("rewind_invalid")
    assert res["status"] == "error"


def test_open_vscode_workspace_checks_path_and_launches(monkeypatch, tmp_path):
    missing = apps_server.open_vscode_workspace(str(tmp_path / "nope"))
    assert missing["status"] == "error"

    launched = []
    monkeypatch.setattr(apps_server.subprocess, "Popen", lambda cmd: launched.append(cmd))
    ok = apps_server.open_vscode_workspace(str(tmp_path))
    assert ok["status"] == "ok"
    assert launched and "code" in launched[0]


def test_launch_app_uses_alias(monkeypatch):
    launched = []
    monkeypatch.setattr(apps_server.subprocess, "Popen", lambda cmd: launched.append(cmd))
    res = apps_server.launch_app("notepad")
    assert res["status"] == "ok"
    assert launched == [["notepad"]]

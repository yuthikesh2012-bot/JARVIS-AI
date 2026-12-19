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


def test_launch_app_uses_alias_and_dynamic_start_apps(monkeypatch):
    launched = []
    monkeypatch.setattr(apps_server.subprocess, "Popen", lambda cmd: launched.append(cmd))

    res_alias = apps_server.launch_app("whatsapp")
    assert res_alias["status"] == "ok"
    assert res_alias["method"] == "alias"

    monkeypatch.setattr(
        apps_server,
        "_query_installed_apps",
        lambda: [{"name": "Figma Desktop", "app_id": "Figma.App_123!App"}],
    )
    res_dyn = apps_server.launch_app("figma")
    assert res_dyn["status"] == "ok"
    assert res_dyn["method"] == "start_apps"
    assert any("shell:AppsFolder\\Figma.App_123!App" in arg for c in launched for arg in c)


def test_close_app_blocks_protected_and_terminates_target(monkeypatch):
    blocked = apps_server.close_app("explorer")
    assert blocked["status"] == "blocked"

    terminated = []

    class FakeProc:
        info = {"pid": 99999, "name": "Spotify.exe"}

        def terminate(self):
            terminated.append("terminate")

        def kill(self):
            terminated.append("kill")

    monkeypatch.setattr(apps_server.psutil, "process_iter", lambda attrs: [FakeProc()])
    res = apps_server.close_app("spotify", force=False)
    assert res["status"] == "ok"
    assert 99999 in res["terminated_pids"]
    assert terminated == ["terminate"]


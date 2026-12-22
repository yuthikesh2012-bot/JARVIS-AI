from jarvis.mcp_hub.internal_servers import companion_server


def test_personal_tasks_lifecycle(monkeypatch, tmp_path):
    monkeypatch.setattr(companion_server, "TASKS_FILE", tmp_path / "tasks.json")
    monkeypatch.setattr(companion_server, "JOURNAL_FILE", tmp_path / "journal.json")

    added = companion_server.add_personal_task("Push JARVIS blue theme", due="Tonight", priority="high")
    assert added["status"] == "ok"
    tid = added["task"]["id"]

    listed = companion_server.list_personal_tasks()
    assert listed["count"] == 1

    done = companion_server.complete_personal_task(tid)
    assert done["status"] == "ok"
    assert done["task"]["done"] is True
    assert companion_server.list_personal_tasks()["count"] == 0


def test_mood_checkin_and_briefing(monkeypatch, tmp_path):
    monkeypatch.setattr(companion_server, "TASKS_FILE", tmp_path / "tasks.json")
    monkeypatch.setattr(companion_server, "JOURNAL_FILE", tmp_path / "journal.json")

    ci = companion_server.check_in_mood("energized", "Customizing JARVIS HUD")
    assert ci["status"] == "ok"

    brief = companion_server.daily_briefing()
    assert brief["status"] == "ok"
    assert brief["last_checkin"]["mood"] == "energized"

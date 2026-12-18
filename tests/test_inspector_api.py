import sqlite3
from fastapi import FastAPI
from fastapi.testclient import TestClient
from jarvis.hud import inspector_api


def test_inspector_list_search_and_delete(tmp_path, monkeypatch):
    db = tmp_path / "jarvis_memory.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE memories (id INTEGER PRIMARY KEY, content TEXT)")
        conn.execute("INSERT INTO memories (content) VALUES (?)", ("Yuthikesh built JARVIS-AI",))
        conn.execute("INSERT INTO memories (content) VALUES (?)", ("Gym session at 6 PM",))
        conn.commit()

    monkeypatch.setattr(inspector_api, "_resolve_db_path", lambda override=None: db)

    app = FastAPI()
    app.include_router(inspector_api.router)
    client = TestClient(app)

    res = client.get("/api/inspector/memories?q=JARVIS")
    assert res.status_code == 200
    data = res.json()
    assert data["count"] == 1
    assert "JARVIS-AI" in data["items"][0]["content"]

    del_res = client.delete(f"/api/inspector/memories/{data['items'][0]['id']}")
    assert del_res.status_code == 200
    assert del_res.json()["status"] == "deleted"

    after = client.get("/api/inspector/memories").json()
    assert after["count"] == 1


def test_inspector_page_renders():
    app = FastAPI()
    app.include_router(inspector_api.router)
    client = TestClient(app)
    res = client.get("/inspector")
    assert res.status_code == 200
    assert "MEMORY &amp; SECURITY AUDIT INSPECTOR" in res.text

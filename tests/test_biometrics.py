from fastapi import FastAPI
from fastapi.testclient import TestClient
from jarvis.hud import biometric_api
from jarvis.security import biometrics


def test_windows_hello_endpoint_unlocks_session(monkeypatch):
    monkeypatch.setattr(
        biometrics,
        "verify_windows_hello",
        lambda reason="": {"verified": True, "method": "windows_hello", "result": "Verified", "detail": "ok"},
    )
    app = FastAPI()
    app.include_router(biometric_api.router)
    client = TestClient(app)

    client.post("/api/auth/lock")
    assert client.get("/api/auth/status").json()["unlocked"] is False

    res = client.post("/api/auth/windows-hello")
    assert res.status_code == 200
    assert res.json()["verified"] is True
    assert client.get("/api/auth/status").json()["unlocked"] is True


def test_face_verify_endpoint_handles_unenrolled(monkeypatch, tmp_path):
    monkeypatch.setattr(biometrics, "FACE_MODEL_PATH", tmp_path / "missing.yml")
    app = FastAPI()
    app.include_router(biometric_api.router)
    client = TestClient(app)

    res = client.post("/api/auth/face/verify")
    assert res.status_code == 200
    assert res.json()["verified"] is False


def test_lock_page_renders():
    app = FastAPI()
    app.include_router(biometric_api.router)
    client = TestClient(app)
    res = client.get("/lock")
    assert res.status_code == 200
    assert "J.A.R.V.I.S. // LOCKED" in res.text

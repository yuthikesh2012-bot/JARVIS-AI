import asyncio
import base64
from fastapi.testclient import TestClient
from jarvis.automation.scheduler_engine import ProactiveEngine
from jarvis.hud.server import app


def test_proactive_engine_vitals_returns_list():
    async def _run():
        engine = ProactiveEngine()
        return engine._check_vitals()

    alerts = asyncio.run(_run())
    assert isinstance(alerts, list)


def test_hud_fastapi_routes_registered():
    routes = {route.path for route in app.routes if hasattr(route, "path")}
    assert "/" in routes
    assert "/ws" in routes
    assert "/api/vault/files" in routes
    assert "/api/vault/upload" in routes


def test_vault_rejects_unsupported_extension():
    client = TestClient(app)
    b64 = base64.b64encode(b"binary").decode("ascii")
    res = client.post("/api/vault/upload", json={"filename": "malware.exe", "content_b64": b64})
    assert res.status_code == 400


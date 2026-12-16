from jarvis.automation.scheduler_engine import ProactiveEngine
from jarvis.hud.server import app


def test_proactive_engine_vitals_returns_list():
    engine = ProactiveEngine()
    alerts = engine._check_vitals()
    assert isinstance(alerts, list)


def test_hud_fastapi_routes_registered():
    routes = {route.path for route in app.routes}
    assert "/" in routes
    assert "/ws" in routes

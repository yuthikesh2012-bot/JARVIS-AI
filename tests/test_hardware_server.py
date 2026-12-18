from types import SimpleNamespace
from jarvis.mcp_hub.internal_servers import hardware_server


def test_extract_lhm_sensors_parses_fans_and_temps():
    sample = {
        "Text": "ThinkPad",
        "Children": [
            {"Text": "CPU Package", "Type": "Temperature", "Value": "54.0 °C"},
            {"Text": "System Fan", "Type": "Fan", "Value": "2850 RPM"},
            {"Text": "Fan Control", "Type": "Control", "Value": "45.0 %"},
        ],
    }
    out = {"temperatures": [], "fans": [], "fan_controls": []}
    hardware_server._extract_lhm_sensors(sample, out)
    assert out["temperatures"][0]["value"] == "54.0 °C"
    assert out["fans"][0]["value"] == "2850 RPM"
    assert out["fan_controls"][0]["value"] == "45.0 %"


def test_get_hardware_telemetry_returns_metrics(monkeypatch):
    monkeypatch.setattr(hardware_server, "_fetch_lhm_sensors", lambda: {"connected": False, "fans": [], "temperatures": []})
    res = hardware_server.get_hardware_telemetry()
    assert res["status"] == "ok"
    assert "cpu_percent" in res
    assert "ram_percent" in res
    assert "battery" in res


def test_set_power_plan_validates_and_invokes_powercfg(monkeypatch):
    bad = hardware_server.set_power_plan("turbo_invalid")
    assert bad["status"] == "error"

    monkeypatch.setattr(
        hardware_server.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0, stdout="", stderr=""),
    )
    ok = hardware_server.set_power_plan("high_performance")
    assert ok["status"] == "ok"
    assert ok["mode"] == "high_performance"

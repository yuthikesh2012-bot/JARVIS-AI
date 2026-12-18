from jarvis.core.configuration import settings
from jarvis.mcp_hub.internal_servers import iot_server


def test_iot_tools_registered_in_permissions():
    perms = settings.load_permissions()
    expected = {"list_serial_ports", "send_serial_command", "trigger_iot_webhook"}
    assert expected.issubset(set(perms.tools.keys()))
    assert perms.tools["send_serial_command"].risk == "high"
    assert perms.tools["trigger_iot_webhook"].risk == "high"


def test_list_serial_ports_returns_list():
    ports = iot_server.list_serial_ports()
    assert isinstance(ports, list)


def test_send_serial_command_handles_invalid_port():
    res = iot_server.send_serial_command("COM999", "PING")
    assert res["status"] == "error"

import json
import time
from typing import Any, Dict, List
import httpx
from mcp.server.mcpserver import MCPServer

mcp = MCPServer("jarvis-iot-bridge")


@mcp.tool()
def list_serial_ports() -> List[Dict[str, str]]:
    """List available USB serial / COM ports (Arduino, ESP32, etc.)."""
    try:
        from serial.tools import list_ports
    except ImportError:
        return [{"error": "pyserial is not installed"}]

    ports = []
    for p in list_ports.comports():
        ports.append({
            "device": p.device,
            "description": p.description or "",
            "hwid": p.hwid or "",
        })
    return ports


@mcp.tool()
def send_serial_command(
    port: str,
    command: str,
    baudrate: int = 9600,
    read_response: bool = True,
) -> Dict[str, Any]:
    """Send a newline-terminated command to a serial microcontroller and optionally read the reply."""
    try:
        import serial
    except ImportError:
        return {"status": "error", "detail": "pyserial is not installed"}

    clean_cmd = (command.strip() + "\n").encode("utf-8")
    try:
        with serial.Serial(port=port, baudrate=baudrate, timeout=2.0) as ser:
            time.sleep(0.2)
            ser.write(clean_cmd)
            ser.flush()
            reply = ""
            if read_response:
                raw = ser.readline()
                reply = raw.decode("utf-8", errors="ignore").strip()
        return {"status": "sent", "port": port, "baudrate": baudrate, "command": command.strip(), "reply": reply}
    except Exception as exc:
        return {"status": "error", "port": port, "detail": str(exc)}


@mcp.tool()
def trigger_iot_webhook(url: str, payload_json: str = "{}") -> Dict[str, Any]:
    """Send an HTTP POST JSON payload (as a JSON string) to a local smart-home or IoT webhook endpoint."""
    try:
        data = json.loads(payload_json) if payload_json.strip() else {}
    except json.JSONDecodeError as exc:
        return {"status": "error", "url": url, "detail": f"Invalid JSON payload: {exc}"}

    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(url, json=data)
            return {
                "status": "ok",
                "http_code": resp.status_code,
                "response": resp.text[:300],
            }
    except Exception as exc:
        return {"status": "error", "url": url, "detail": str(exc)}


if __name__ == "__main__":
    mcp.run(transport="stdio")

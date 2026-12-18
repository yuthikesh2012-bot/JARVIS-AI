from pathlib import Path
from jarvis.mcp_hub.internal_servers import screen_server


def test_analyze_screen_falls_back_to_ollama_when_gemini_fails(tmp_path, monkeypatch):
    fake_img = tmp_path / "latest_screen.png"
    fake_img.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    monkeypatch.setattr(screen_server, "_capture_to_file", lambda filename="latest_screen.png": fake_img)

    def fail_gemini(img_bytes, prompt):
        raise RuntimeError("503 UNAVAILABLE")

    monkeypatch.setattr(screen_server, "_analyze_with_gemini", fail_gemini)
    monkeypatch.setattr(screen_server, "_analyze_with_ollama_vision", lambda img_bytes, prompt: "Local vision sees VS Code.")

    res = screen_server.analyze_screen("What is on screen?")
    assert res["status"] == "ok"
    assert res["provider"] == "ollama-vision"
    assert "VS Code" in res["analysis"]


def test_analyze_screen_returns_error_when_both_providers_fail(tmp_path, monkeypatch):
    fake_img = tmp_path / "latest_screen.png"
    fake_img.write_bytes(b"\x89PNG\r\n\x1a\nfake")

    monkeypatch.setattr(screen_server, "_capture_to_file", lambda filename="latest_screen.png": fake_img)
    monkeypatch.setattr(screen_server, "_analyze_with_gemini", lambda b, p: (_ for _ in ()).throw(RuntimeError("Cloud down")))
    monkeypatch.setattr(screen_server, "_analyze_with_ollama_vision", lambda b, p: (_ for _ in ()).throw(RuntimeError("Ollama offline")))

    res = screen_server.analyze_screen("What is on screen?")
    assert res["status"] == "error"
    assert "Cloud down" in res["detail"]
    assert "Ollama offline" in res["detail"]

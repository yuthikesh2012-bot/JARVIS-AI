import base64
import os
from pathlib import Path
from typing import Any, Dict
import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import types
from mcp.server.mcpserver import MCPServer

load_dotenv(".env")
mcp = MCPServer("jarvis-screen-vision")

SCREEN_DIR = Path("./data/screenshots").resolve()
SCREEN_DIR.mkdir(parents=True, exist_ok=True)


def _capture_to_file(filename: str = "latest_screen.png") -> Path:
    from PIL import ImageGrab

    safe_name = Path(filename).name or "latest_screen.png"
    out_path = SCREEN_DIR / safe_name
    img = ImageGrab.grab()
    img.save(out_path, format="PNG")
    return out_path


def _analyze_with_gemini(img_bytes: bytes, prompt: str) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key or api_key == "paste_your_aistudio_key_here":
        raise RuntimeError("GEMINI_API_KEY not configured")

    model_id = os.getenv("FAST_MODEL", "gemini-3.5-flash-lite")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_id,
        contents=[
            types.Part.from_bytes(data=img_bytes, mime_type="image/png"),
            prompt,
        ],
    )
    return (response.text or "").strip() or "(No visual description returned)"


def _analyze_with_ollama_vision(img_bytes: bytes, prompt: str) -> str:
    base_url = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    vision_model = os.getenv("OLLAMA_VISION_MODEL", "llama3.2-vision")
    img_b64 = base64.b64encode(img_bytes).decode("ascii")

    with httpx.Client(timeout=60.0) as client:
        res = client.post(
            f"{base_url}/api/chat",
            json={
                "model": vision_model,
                "messages": [{"role": "user", "content": prompt, "images": [img_b64]}],
                "stream": False,
            },
        )
        res.raise_for_status()
        return res.json()["message"]["content"].strip()


@mcp.tool()
def capture_screen(filename: str = "latest_screen.png") -> Dict[str, Any]:
    """Capture the current desktop screen and save it to ./data/screenshots."""
    try:
        path = _capture_to_file(filename)
        return {"status": "ok", "path": str(path)}
    except Exception as exc:
        return {"status": "error", "detail": str(exc)}


@mcp.tool()
def analyze_screen(prompt: str = "Briefly describe what is currently on my screen.") -> Dict[str, Any]:
    """Capture the current screen and analyze it using Gemini vision with automatic Ollama local vision fallback."""
    try:
        path = _capture_to_file("latest_screen.png")
        img_bytes = path.read_bytes()
    except Exception as exc:
        return {"status": "error", "detail": f"Screen capture failed: {exc}"}

    try:
        analysis = _analyze_with_gemini(img_bytes, prompt)
        return {"status": "ok", "provider": "gemini", "path": str(path), "analysis": analysis}
    except Exception as gemini_err:
        try:
            analysis = _analyze_with_ollama_vision(img_bytes, prompt)
            return {
                "status": "ok",
                "provider": "ollama-vision",
                "path": str(path),
                "analysis": analysis,
            }
        except Exception as ollama_err:
            return {
                "status": "error",
                "detail": f"Gemini vision failed ({gemini_err}) and local Ollama vision failed ({ollama_err}).",
            }


if __name__ == "__main__":
    mcp.run(transport="stdio")

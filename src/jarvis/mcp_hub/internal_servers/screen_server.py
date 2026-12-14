import os
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
from mcp.server.mcpserver import MCPServer

load_dotenv(".env")
mcp = MCPServer("jarvis-screen-vision")

CAPTURE_DIR = Path("./data/captures").resolve()
CAPTURE_DIR.mkdir(parents=True, exist_ok=True)

def _grab_resized_png(max_width: int = 1440) -> tuple[Path, int, int]:
    import mss
    from PIL import Image

    with mss.mss() as sct:
        monitor = sct.monitors[1]
        raw = sct.grab(monitor)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")

    if img.width > max_width:
        ratio = max_width / float(img.width)
        img = img.resize((max_width, int(img.height * ratio)), Image.Resampling.LANCZOS)

    out_path = CAPTURE_DIR / "latest_screen.png"
    img.save(out_path, format="PNG", optimize=True)
    return out_path, img.width, img.height

@mcp.tool()
def capture_screen() -> dict:
    """Capture the primary desktop monitor to ./data/captures/latest_screen.png."""
    path, w, h = _grab_resized_png()
    return {
        "status": "captured",
        "path": str(path),
        "resolution": f"{w}x{h}",
        "timestamp": datetime.now().isoformat(timespec="seconds"),
    }

@mcp.tool()
def analyze_screen(question: str = "Describe what is currently visible on the screen and highlight any errors or key details.") -> str:
    """Capture the current screen and analyze its visual contents using Gemini multimodal vision."""
    api_key = os.getenv("GEMINI_API_KEY", "")
    if not api_key or api_key == "paste_your_aistudio_key_here":
        return "Screen vision requires a valid GEMINI_API_KEY in .env."

    path, _, _ = _grab_resized_png()
    image_bytes = path.read_bytes()

    client = genai.Client(api_key=api_key)
    models = [
        os.getenv("SMART_MODEL", "gemini-4-hydrogen"),
        os.getenv("FAST_MODEL", "gemini-3.5-flash-lite"),
    ]

    last_err = None
    for model_id in dict.fromkeys(models):
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type="image/png"),
                    f"You are J.A.R.V.I.S., engineered by Yuthikesh. Answer concisely based on this screenshot: {question}",
                ],
                config=types.GenerateContentConfig(temperature=0.2),
            )
            return response.text or "No visual analysis returned."
        except (errors.ServerError, errors.APIError) as exc:
            last_err = exc
            if getattr(exc, "code", 0) in {429, 500, 502, 503, 504}:
                continue
            raise

    return f"Vision analysis temporarily unavailable due to API load ({last_err})."

if __name__ == "__main__":
    mcp.run(transport="stdio")

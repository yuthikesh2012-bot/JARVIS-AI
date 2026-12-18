import threading
import webbrowser
from typing import Tuple
from PIL import Image, ImageDraw
import uvicorn

HUD_HOST = "127.0.0.1"
HUD_PORT = 8765
HUD_URL = f"http://{HUD_HOST}:{HUD_PORT}"


def create_tray_icon_image(size: int = 64) -> Image.Image:
    """Generate a red-and-black J.A.R.V.I.S. tactical icon in memory."""
    img = Image.new("RGBA", (size, size), (12, 12, 14, 255))
    draw = ImageDraw.Draw(img)
    pad = 6
    draw.ellipse((pad, pad, size - pad, size - pad), outline=(239, 68, 68, 255), width=4)
    inner = 18
    draw.ellipse((inner, inner, size - inner, size - inner), fill=(220, 38, 38, 255))
    core = 26
    draw.ellipse((core, core, size - core, size - core), fill=(255, 228, 230, 255))
    return img


def get_menu_labels() -> Tuple[str, str]:
    return ("Open Tactical HUD", "Quit J.A.R.V.I.S.")


def run_tray_daemon() -> None:
    """Run the J.A.R.V.I.S. HUD server in the background with a Windows system tray icon."""
    import pystray

    config = uvicorn.Config("jarvis.hud.server:app", host=HUD_HOST, port=HUD_PORT, log_level="warning")
    server = uvicorn.Server(config)

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    open_label, quit_label = get_menu_labels()

    def on_open(icon, item):
        webbrowser.open(HUD_URL)

    def on_quit(icon, item):
        server.should_exit = True
        icon.stop()

    menu = pystray.Menu(
        pystray.MenuItem(open_label, on_open, default=True),
        pystray.MenuItem(quit_label, on_quit),
    )

    icon = pystray.Icon(
        name="JARVIS-AI",
        icon=create_tray_icon_image(),
        title="J.A.R.V.I.S. Tactical HUD",
        menu=menu,
    )
    icon.run()


if __name__ == "__main__":
    run_tray_daemon()

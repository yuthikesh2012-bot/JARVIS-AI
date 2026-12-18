from jarvis.hud import tray


def test_create_tray_icon_image_returns_rgba_64():
    img = tray.create_tray_icon_image(64)
    assert img.size == (64, 64)
    assert img.mode == "RGBA"


def test_tray_menu_labels_defined():
    open_label, quit_label = tray.get_menu_labels()
    assert "HUD" in open_label
    assert "Quit" in quit_label

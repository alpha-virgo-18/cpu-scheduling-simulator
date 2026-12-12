"""User manual PDF and the in-app buttons that open it."""
import re

import pytest
from PySide6.QtGui import QDesktopServices

from reports.manual import build_user_manual


@pytest.fixture
def tiny_images(tmp_path):
    from PIL import Image
    paths = {}
    for key in ("dashboard", "signin", "simulation"):
        path = tmp_path / f"{key}.jpg"
        Image.new("RGB", (320, 200), (40, 90, 160)).save(path, "JPEG")
        paths[key] = path
    return paths


def test_manual_builds_with_contents_bookmarks_and_unicode_font(tmp_path, tiny_images):
    path = build_user_manual(tmp_path / "manual.pdf", tiny_images)
    data = path.read_bytes()
    assert data.startswith(b"%PDF") and len(re.findall(rb"/Type /Page[^s]", data)) >= 12
    assert b"/Outlines" in data  # clickable bookmarks for every heading
    assert b"DejaVuSans" in data  # arrows, minus signs and ≥ print correctly


def test_missing_screenshots_are_skipped(tmp_path):
    path = build_user_manual(tmp_path / "manual.pdf", {"dashboard": tmp_path / "missing.jpg"})
    assert path.exists()


def test_manual_buttons_open_the_pdf(app_window, tmp_path, monkeypatch):
    state, window, errors = app_window
    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url) or True)
    manual = tmp_path / "User_Manual.pdf"
    manual.write_bytes(b"%PDF-1.4 test")
    state.manual_path = manual
    window.manual_button.click()
    window.pages["settings"].manual_btn.click()
    window.pages["about"].manual_btn.click()
    assert len(opened) == 3 and opened[0].toLocalFile().endswith("User_Manual.pdf")
    state.manual_path = tmp_path / "nowhere.pdf"
    assert window.open_manual() is False
    assert any("build_manual.py" in e for e in errors)

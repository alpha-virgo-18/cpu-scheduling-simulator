"""The app logo (concept A): asset files, sidebar / sign-in / About, window icon, PDFs."""
import struct
import sys
from pathlib import Path

import pytest
from PySide6.QtGui import QGuiApplication

from gui import window_chrome
from gui.theme import APP_ICON, LOGO_SMALL_SVG, LOGO_SVG
from gui.widgets import LogoMark

ASSETS = Path(__file__).resolve().parents[1] / "assets"
GOLD = (229, 180, 67)  # #e5b443, the middle of the pins' gradient
ICO_SIZES = {16, 20, 24, 32, 40, 48, 64, 96, 128, 256}


def _ico_sizes(path: Path) -> set[int]:
    data = path.read_bytes()
    reserved, kind, count = struct.unpack_from("<HHH", data, 0)
    assert (reserved, kind) == (0, 1)  # an icon file
    sizes = set()
    for i in range(count):
        width = data[6 + 16 * i]
        sizes.add(width or 256)  # 0 means 256
    return sizes


def test_logo_assets_exist_and_are_valid(qapp):
    from PySide6.QtSvg import QSvgRenderer
    for path in (LOGO_SVG, LOGO_SMALL_SVG):
        assert QSvgRenderer(path).isValid(), path
    assert _ico_sizes(Path(APP_ICON)) == ICO_SIZES
    assert (ASSETS / "logo.png").stat().st_size > 1000


def test_small_icon_sizes_use_the_simplified_drawing(qapp):
    """16-32 px frames are drawn separately (thicker pins), not shrunk from 256 px."""
    from PIL import Image

    from tools.make_logo import _to_pil, drawing_for, render
    with Image.open(APP_ICON) as ico:
        frame = ico.ico.getimage((16, 16)).convert("RGBA")
    expected = _to_pil(render(drawing_for("a", 16), 16))
    assert frame.size == expected.size and frame.tobytes() == expected.tobytes()


def _has_colour(image, rgb, tolerance=40, minimum=4) -> bool:
    hits = 0
    for x in range(image.width()):
        for y in range(image.height()):
            c = image.pixelColor(x, y)
            if c.alpha() > 200 and all(abs(a - b) <= tolerance
                                       for a, b in zip((c.red(), c.green(), c.blue()), rgb)):
                hits += 1
    return hits >= minimum


@pytest.mark.parametrize("size", [16, 40, 80])
def test_logo_widget_draws_the_chip(qapp, size):
    mark = LogoMark(size)
    image = mark.grab().toImage()
    assert _has_colour(image, GOLD)  # gold pins
    assert mark.svg_path() == (LOGO_SVG if size >= 36 else LOGO_SMALL_SVG)
    mark.deleteLater()


def test_logo_appears_in_sidebar_sign_in_and_about(app_window):
    _state, window, _ = app_window
    assert isinstance(window.logo, LogoMark) and window.logo.width() == 40
    assert isinstance(window.auth.logo, LogoMark)
    about = window.pages["about"]
    assert isinstance(about.logo, LogoMark) and about.logo.isVisibleTo(about)


def test_window_icon_has_every_size(app_window):
    icon = QGuiApplication.windowIcon()
    assert not icon.isNull()
    sizes = {s.width() for s in icon.availableSizes()}
    assert {16, 32, 48, 256} <= sizes


@pytest.mark.skipif(sys.platform != "win32", reason="Windows taskbar identity")
def test_taskbar_identity(qapp):
    assert window_chrome.set_app_user_model_id() is True
    assert window_chrome.current_app_user_model_id() == window_chrome.APP_USER_MODEL_ID


def test_pdf_report_and_manual_carry_the_logo(tmp_path):
    from core.process import sample_processes
    from core.scheduler import run_algorithm
    from reports.exporter import export_pdf_report
    from reports.manual import build_user_manual
    report = tmp_path / "report.pdf"
    export_pdf_report(run_algorithm("fcfs", sample_processes()), report)
    manual = build_user_manual(tmp_path / "manual.pdf", {})
    for path in (report, manual):
        data = path.read_bytes()
        assert data.count(b"/Subtype /Image") >= 1, path.name
        assert b"/SMask" in data  # the logo keeps its transparent background


def test_missing_logo_is_skipped_with_a_warning(tmp_path, caplog):
    from reports import branding
    assert branding.logo_image(20, tmp_path / "none.png") is None
    assert "Logo not found" in caplog.text

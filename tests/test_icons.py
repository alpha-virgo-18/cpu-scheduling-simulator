"""Icons: every glyph exists in both Windows icon fonts, buttons and fields have names for
screen readers, icon-only buttons have tooltips, notices and sections carry their symbols."""
import ast
import os
from pathlib import Path

import pytest
from PySide6.QtGui import QRawFont
from PySide6.QtWidgets import (QAbstractSpinBox, QComboBox, QLineEdit, QPushButton, QWidget)

from gui.theme import Icons
from gui.widgets import AppButton, Toast, is_glyph, plain_text

PROJECT = Path(__file__).resolve().parents[1]
FONTS = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
ICON_FONT_FILES = {"Segoe Fluent Icons (Windows 11)": FONTS / "SegoeIcons.ttf",
                   "Segoe MDL2 Assets (Windows 10)": FONTS / "segmdl2.ttf"}


def _glyphs_in_gui_code() -> set[str]:
    """Every private-use character written anywhere in the GUI code (and main.py)."""
    found = set()
    for path in sorted((PROJECT / "gui").glob("*.py")) + [PROJECT / "main.py"]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                found |= {c for c in node.value if is_glyph(c)}
    return found


def test_the_scan_finds_the_icon_set():
    glyphs = _glyphs_in_gui_code()
    icon_set = {v for k, v in vars(Icons).items() if not k.startswith("_") and v}
    assert icon_set <= glyphs and len(glyphs) >= 60


@pytest.mark.parametrize("font_name", sorted(ICON_FONT_FILES))
def test_every_glyph_exists_in_both_icon_fonts(qapp, font_name):
    """Windows 10 has only MDL2 Assets: a glyph missing there would show as an empty box."""
    path = ICON_FONT_FILES[font_name]
    if not path.exists():
        pytest.skip(f"{path.name} is not installed on this computer")
    font = QRawFont(str(path), 16)
    assert font.isValid()
    missing = sorted(f"U+{ord(c):04X}" for c in _glyphs_in_gui_code()
                     if not font.supportsCharacter(ord(c)))
    assert missing == []


def _all_widgets(window) -> list[QWidget]:
    for key in window.pages:  # create every page
        window.navigate(key)
    return window.findChildren(QWidget)  # includes the sign-in screen and the sidebar


def test_buttons_have_names_and_icon_only_buttons_have_tooltips(app_window):
    _state, window, _ = app_window
    problems = []
    for btn in (w for w in _all_widgets(window) if isinstance(w, QPushButton)):
        text = btn.text()
        name = btn.accessibleName() or text  # Qt announces the text when no name is set
        if not plain_text(name) or any(is_glyph(c) for c in name):
            problems.append(f"no readable name: {text!r} ({btn.objectName()})")
        if not plain_text(text) and not btn.toolTip():
            problems.append(f"icon-only button without tooltip: {text!r}")
    assert problems == []


def test_text_fields_have_names(app_window):
    _state, window, _ = app_window
    unnamed = [w.placeholderText() for w in _all_widgets(window)
               if isinstance(w, QLineEdit) and not w.accessibleName()
               and not isinstance(w.parentWidget(), (QAbstractSpinBox, QComboBox))]
    assert unnamed == []


def test_accessible_name_follows_text_changes(qapp):
    btn = AppButton()
    btn.setText(f"{Icons.PLAY}  Play")
    assert btn.accessibleName() == "Play"
    btn.setText(f"{Icons.PAUSE}  Pause")
    assert btn.accessibleName() == "Pause"
    btn.setText(Icons.SIGN_OUT)
    btn.setToolTip("Sign out")
    assert btn.accessibleName() == "Sign out"
    btn.deleteLater()


def test_buttons_that_were_bare_now_have_icons(app_window):
    _state, window, _ = app_window
    wanted = {"Clear Form", "Clear All", "Cancel Edit", "End", "Time labels", "Process rows",
              "Clear My History", "Reset Settings to Defaults", "Sign In"}
    found = {}
    for btn in (w for w in _all_widgets(window) if isinstance(w, QPushButton)):
        if plain_text(btn.text()) in wanted:
            found[plain_text(btn.text())] = any(is_glyph(c) for c in btn.text())
    assert found == {name: True for name in wanted}


def test_section_cards_and_fields_show_their_symbols(app_window):
    _state, window, _ = app_window
    settings = window.pages["settings"]
    assert settings.appearance_card.icon_label.text() == Icons.PALETTE
    assert window.pages["analysis"].findChildren(QWidget)  # page built
    email = window.auth.sign_in_panel.fields["email"]
    password = window.auth.sign_in_panel.fields["password"]
    assert len(email.actions()) == 1 and len(password.actions()) == 1  # leading symbols
    assert email.accessibleName() == "E-mail"
    search = window.pages["processes"].search
    assert len(search.actions()) >= 1 and search.accessibleName() == "Search processes"


def test_empty_gantt_chart_explains_what_to_do(app_window):
    _state, window, _ = app_window
    page = window.pages["simulation"]
    empty = page.findChild(type(page.gantt.empty_label))
    assert empty is not None and empty.isVisibleTo(page)
    assert empty.icon.text() == Icons.ANALYSIS and "Run a simulation" in empty.text()


@pytest.mark.parametrize("signal, kind", [("notify", "success"), ("hint", "info"),
                                          ("warn", "warning")])
def test_notices_carry_a_symbol_for_their_kind(app_window, signal, kind):
    state, window, _ = app_window
    getattr(state, signal).emit("Something <b>happened</b>")
    toast = window.toast
    assert toast.kind == kind and toast.isVisible()
    assert Toast.KINDS[kind][0] in toast.text()
    assert "&lt;b&gt;" in toast.text()  # user text is escaped, never markup
    assert toast.accessibleName() == f"{kind.capitalize()}: Something <b>happened</b>"

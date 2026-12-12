"""In-app dialogs (gui/dialogs.py): drawn inside the window, modal, keyboard-friendly.

Also guards that no Windows message box or separate pop-up dialog class is left in the
GUI code.
"""
import ast
from pathlib import Path

import pytest
from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from gui import dialogs, window_chrome
from gui.account_dialogs import RecoveryCodeCard
from gui.dialogs import (NO_CANCEL, Choice, DialogCard, DialogLayer, DialogWindow, confirm_card,
                         open_dialog, run_dialog)

PROJECT = Path(__file__).resolve().parents[1]
BANNED = {"QMessageBox", "QInputDialog", "QErrorMessage"}


def _gui_sources():
    return sorted((PROJECT / "gui").glob("*.py")) + [PROJECT / "main.py"]


def test_no_windows_message_boxes_or_popup_dialogs_in_gui_code():
    found = []
    for path in _gui_sources():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in BANNED:
                found.append(f"{path.name}:{node.lineno} {node.id}")
            if isinstance(node, ast.alias) and node.name in BANNED:
                found.append(f"{path.name}: imports {node.name}")
            if isinstance(node, ast.ClassDef) and path.name != "dialogs.py":
                bases = {getattr(b, "id", getattr(b, "attr", "")) for b in node.bases}
                if "QDialog" in bases:
                    found.append(f"{path.name}:{node.lineno} class {node.name}(QDialog)")
    assert found == []


def _flush():
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QCoreApplication.processEvents()


def _focus(card):
    return card.window().focusWidget()


def test_confirm_dims_the_whole_window_and_defaults_to_cancel(app_window):
    _state, window, _ = app_window
    card = confirm_card("Delete processes", "Delete P1?")
    layer = open_dialog(window, card)
    assert isinstance(layer, DialogLayer) and layer.parentWidget() is window
    assert layer.geometry() == window.rect() and layer.isVisible()
    assert layer.rect().contains(card.geometry())
    assert _focus(card) is card.buttons[False]  # Cancel has the focus
    QTest.keyClick(card, Qt.Key_Return)
    assert card.is_finished and card.result is False
    assert not layer.isVisible()


def test_escape_cancels_and_enter_presses_the_focused_button(app_window):
    _state, window, _ = app_window
    card = confirm_card("Clear all processes", "Remove all?", ok_text="Clear All")
    open_dialog(window, card)
    QTest.keyClick(card, Qt.Key_Escape)
    assert card.result is False
    card = confirm_card("Clear all processes", "Remove all?", ok_text="Clear All")
    open_dialog(window, card)
    card.buttons[True].setFocus()
    QTest.keyClick(card, Qt.Key_Return)
    assert card.result is True


def test_tab_focus_stays_inside_the_dialog(app_window):
    _state, window, _ = app_window
    card = DialogCard("Choose", "Pick one", "question",
                      [Choice("A", "a", left=True), Choice("B", "b"), Choice("C", "c")],
                      default="c", cancel="b")
    open_dialog(window, card)
    seen = set()
    for _ in range(7):
        card.focusNextPrevChild(True)
        focus = _focus(card)
        assert card.isAncestorOf(focus)
        seen.add(focus)
    assert {card.buttons[v] for v in "abc"} <= seen
    card.focusNextPrevChild(False)
    assert card.isAncestorOf(_focus(card))
    card.dismiss()


def test_window_close_while_a_dialog_is_open_cancels_the_dialog(app_window):
    _state, window, _ = app_window
    card = confirm_card("Sign out", "Sign out?", ok_text="Sign Out", danger=False)
    open_dialog(window, card)
    assert window.close() is False  # Alt+F4 / X answers "Cancel" first
    assert card.result is False and window.isVisible()


def test_dialog_fits_the_minimum_window_and_follows_resizes(app_window):
    from gui.process_page import RandomGeneratorCard
    _state, window, _ = app_window
    window.resize(960, 560)
    QCoreApplication.processEvents()
    card = RandomGeneratorCard()
    layer = open_dialog(window, card)
    inner = layer.rect().adjusted(DialogLayer.MARGIN, DialogLayer.MARGIN,
                                  -DialogLayer.MARGIN, -DialogLayer.MARGIN)
    assert inner.contains(card.geometry())
    assert card.scroll.verticalScrollBar().maximum() > 0  # the form scrolls instead of clipping
    window.resize(1400, 900)
    QCoreApplication.processEvents()
    assert layer.geometry() == window.rect()
    assert abs(card.geometry().center().x() - layer.rect().center().x()) <= 1
    assert card.scroll.verticalScrollBar().maximum() == 0  # everything fits now
    card.dismiss()


def test_long_messages_scroll_inside_the_card(app_window):
    _state, window, _ = app_window
    message = "\n".join(f"Line {i}: a long explanation" for i in range(150))
    card = DialogCard("Import failed", message, "error", [Choice("OK", True, variant="primary")],
                      default=True, cancel=True)
    layer = open_dialog(window, card)
    assert card.geometry().bottom() <= layer.rect().bottom() - DialogLayer.MARGIN + 1
    assert card.scroll.verticalScrollBar().maximum() > 0
    card.dismiss()


def test_run_dialog_waits_for_the_answer(app_window):
    _state, window, _ = app_window
    card = confirm_card("Delete", "Delete it?")
    QTimer.singleShot(0, lambda: card.buttons[True].click())
    assert run_dialog(window, card) is True


def test_page_messages_open_inside_the_window(app_window, monkeypatch):
    import gui.process_page as process_page
    _state, window, _ = app_window
    monkeypatch.setattr(process_page, "show_error", dialogs.show_error)  # the real one
    seen = []

    def answer():
        layer = next(c for c in window.findChildren(DialogLayer) if c.isVisible())
        seen.append((layer.card.title, layer.geometry() == window.rect(),
                     layer.card.message_label.text(), layer.card.icon.kind))
        QTest.keyClick(layer.card, Qt.Key_Return)

    QTimer.singleShot(0, answer)
    window.pages["processes"]._edit_selected()  # nothing selected
    assert seen == [("Edit process", True, "Select exactly one process to edit.", "info")]
    _flush()
    assert not any(c.isVisible() for c in window.findChildren(DialogLayer))


def test_sign_out_confirmation_defaults_to_staying_signed_in(app_window, monkeypatch):
    import gui.main_window as main_window
    from core.process import sample_processes
    state, window, _ = app_window
    monkeypatch.setattr(main_window, "confirm", dialogs.confirm)  # the real one
    state.set_processes(sample_processes())
    QTimer.singleShot(0, lambda: QTest.keyClick(
        next(c for c in window.findChildren(DialogLayer) if c.isVisible()).card, Qt.Key_Return))
    window.sign_out()
    assert state.user is not None  # Enter = Cancel
    QTimer.singleShot(0, lambda: next(c for c in window.findChildren(DialogLayer)
                                      if c.isVisible()).card.buttons[True].click())
    window.sign_out()
    assert state.user is None


def test_recovery_code_cannot_be_skipped(app_window):
    _state, window, _ = app_window
    card = RecoveryCodeCard("AAAAA-BBBBB-CCCCC-DDDDD", "Save your recovery code")
    open_dialog(window, card)
    assert card.cancel_value is NO_CANCEL
    QTest.keyClick(card, Qt.Key_Escape)
    assert not card.is_finished
    assert window.close() is False and not card.is_finished  # closing waits for the answer
    assert not card.continue_btn.isEnabled()
    card.choose("continue")
    assert not card.is_finished
    QTest.keyClick(card, Qt.Key_Return)  # focus is on "Copy Code": Enter copies, stays open
    assert not card.is_finished and "Copied" in card.copy_btn.text()
    card.saved.setFocus()  # as when the user ticks the box
    card.saved.setChecked(True)
    QTest.keyClick(card, Qt.Key_Return)  # now Enter = Continue (the default button)
    assert card.is_finished and card.result == "continue"


def test_tour_prompt_keys(app_window):
    from gui.tutorial import TourPrompt
    _state, window, _ = app_window
    card = TourPrompt("Sam")
    open_dialog(window, card)
    QTest.keyClick(card, Qt.Key_Escape)
    assert card.result == "later"
    card = TourPrompt(None)
    open_dialog(window, card)
    assert card.title == "Welcome!"
    QTest.keyClick(card, Qt.Key_Return)
    assert card.result == "start"


def test_message_kinds():
    assert dialogs.error_kind("Export failed", "disk full") == "error"
    assert dialogs.error_kind("Cannot run simulation", "x") == "error"
    assert dialogs.error_kind("Edit process", "Select exactly one process") == "info"
    assert dialogs.error_kind("Compare", ValueError("bad")) == "error"


def test_dialog_card_uses_the_theme_colours(app_window):
    state, window, _ = app_window
    colours = {}
    for theme in ("light", "dark"):
        state.set_theme(theme)
        card = confirm_card("Delete", "Delete it?")
        open_dialog(window, card)
        image = card.grab().toImage()
        colours[theme] = image.pixelColor(12, image.height() // 2).name()
        card.dismiss()
    assert colours == {"light": "#ffffff", "dark": "#1a1d24"}


# --------------------------------------------------------------------------- own window
def test_without_a_window_the_dialog_gets_its_own_themed_window(qapp):
    card = confirm_card("History database damaged", "Start new?", ok_text="Back Up",
                        danger=False)
    host = open_dialog(None, card)
    assert isinstance(host, DialogWindow) and host.isWindow() and host.isVisible()
    assert host.windowModality() == Qt.ApplicationModal
    assert card.property("standalone") == "true"
    host.reject()  # Esc / the title bar's X
    assert card.result is False
    _flush()


def test_corrupt_database_prompt(qapp, tmp_path, monkeypatch):
    import main
    created = []
    original = main.corrupt_db_card

    def capture(path, reason):
        card = original(path, reason)
        created.append(card)
        QTimer.singleShot(0, card.buttons[True].click)
        return card

    monkeypatch.setattr(main, "corrupt_db_card", capture)
    assert main._ask_replace_corrupt_db(tmp_path / "cpu_scheduler.db", "file is not a database")
    card = created[0]
    assert card.default_value is True and card.cancel_value is False
    assert card.icon.kind == "warning" and card.details_box is not None
    _flush()


def test_crash_report_copies_details_and_stays_open(qapp):
    import main
    card = main.crash_report_card(ValueError, ValueError("boom"), "Traceback ... boom")
    host = open_dialog(None, card)
    card.choose("copy")
    assert QGuiApplication.clipboard().text() == "Traceback ... boom"
    assert not card.is_finished
    assert not card.details_box.isVisible()
    card.details_btn.click()
    assert card.details_box.isVisible()
    QTest.keyClick(card, Qt.Key_Escape)
    assert card.result == "close"
    assert not host.isVisible()
    _flush()


# --------------------------------------------------------------------------- title bar
def test_title_bar_follows_the_theme(app_window, monkeypatch):
    state, window, _ = app_window
    calls = []
    monkeypatch.setattr(window_chrome, "set_dark_title_bar",
                        lambda w, dark: calls.append((w, dark)) or True)
    state.set_theme("light")
    state.set_theme("dark")
    assert (window, False) in calls and calls[-1] == (window, True)


def test_title_bar_helper_does_nothing_off_windows(qapp):
    button = QPushButton()
    assert window_chrome.set_dark_title_bar(button, True) is False  # offscreen platform
    button.deleteLater()


@pytest.mark.parametrize("kind", sorted(dialogs.KINDS))
def test_every_kind_paints_its_shape_and_mark(qapp, kind):
    from gui.theme import current_theme_name, palette
    icon = dialogs.DialogIcon(kind)
    image = icon.grab().toImage()
    pixels = [image.pixelColor(x, y) for x in range(image.width())
              for y in range(image.height())]
    tone = getattr(palette(current_theme_name()), dialogs.KINDS[kind][0]).lower()
    assert sum(p.alpha() == 255 and p.name() == tone for p in pixels) > 200  # the shape
    assert sum(p.alpha() == 255 and p.name() in ("#ffffff", "#1b1b1b") for p in pixels) > 15

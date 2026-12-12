"""Test configuration: GUI tests run head-less on Qt's offscreen platform.

The ``qapp`` and ``app_window`` fixtures are shared by every GUI test module.
"""
import importlib
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("MPLBACKEND", "Agg")
# The offscreen platform ships without fonts; give it the Windows fonts so text metrics
# (and therefore layout widths checked by the tests) match what users actually see.
_WINDOWS_FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
if os.path.isdir(_WINDOWS_FONTS):
    os.environ.setdefault("QT_QPA_FONTDIR", _WINDOWS_FONTS)

GUI_MODULES = ["gui.widgets", "gui.process_page", "gui.algorithm_page", "gui.simulation_page",
               "gui.analysis_page", "gui.battle_page", "gui.history_page", "gui.settings_page",
               "gui.dashboard", "gui.export_actions", "gui.charts", "gui.main_window",
               "gui.auth_screen", "gui.account_dialogs", "gui.tutorial"]
TEST_PASSWORD = "password123"


@pytest.fixture(scope="session")
def qapp():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dialogs(monkeypatch):
    """Replace modal dialogs with recorders (confirmations are accepted)."""
    record = {"errors": [], "confirms": [], "codes": [], "legacy": "later"}
    for name in GUI_MODULES:
        module = importlib.import_module(name)
        if hasattr(module, "confirm"):
            monkeypatch.setattr(module, "confirm",
                                lambda _p, title, *a, **k: record["confirms"].append(title) or True)
        if hasattr(module, "show_error"):
            monkeypatch.setattr(module, "show_error",
                                lambda _p, title, err: record["errors"].append(f"{title}: {err}"))
    accounts_ui = importlib.import_module("gui.account_dialogs")
    monkeypatch.setattr(accounts_ui, "show_recovery_code",
                        lambda _p, code, *a, **k: record["codes"].append(code))
    monkeypatch.setattr(accounts_ui, "ask_import_legacy", lambda *a: record["legacy"])
    tutorial = importlib.import_module("gui.tutorial")
    record["tour"] = "later"
    record["tour_asked"] = []
    monkeypatch.setattr(tutorial, "ask_take_tour",
                        lambda _p, name: record["tour_asked"].append(name) or record["tour"])
    return record


@pytest.fixture
def app_window(qapp, tmp_path, dialogs):
    """Main window with a signed-in test account (fresh database per test)."""
    errors = dialogs["errors"]
    from PySide6.QtCore import QCoreApplication, QEvent
    from main import create_app_window
    state, window = create_app_window(tmp_path / "gui.db", tmp_path / "settings.json")
    state.sign_up("Test User", "tester@example.com", TEST_PASSWORD, TEST_PASSWORD)
    window.resize(1400, 900)
    window.show()
    qapp.processEvents()
    yield state, window, errors
    window.close()
    window.deleteLater()
    # No event loop runs in tests, so deferred deletes must be flushed explicitly;
    # otherwise every old window survives and slows down later tests.
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()

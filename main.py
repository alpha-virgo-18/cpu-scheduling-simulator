"""CPU Scheduling Simulator — application entry point.

Run with:  python main.py   (inside the project's virtual environment)
"""
from __future__ import annotations

import logging
import os
import sys
import traceback
from pathlib import Path
from typing import Callable

APP_NAME = "CPU Scheduling Simulator"
PROJECT_DIR = Path(__file__).resolve().parent
# True in the packaged app (PyInstaller); False when running from source.
FROZEN = bool(getattr(sys, "frozen", False))
# Read-only files shipped with the app (assets, manual, Google client of the public app).
BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", PROJECT_DIR))


def data_dir(frozen: bool = FROZEN, environ=os.environ) -> Path:
    """Folder for the database, settings and the "remember me" session.

    From source: the project folder, as always. Installed app: the user's own
    %LOCALAPPDATA%\\CPU Scheduling Simulator (programs cannot write to their install folder).
    """
    if not frozen:
        return PROJECT_DIR
    base = environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_NAME


DATA_DIR = data_dir()
DB_PATH = DATA_DIR / "cpu_scheduler.db"
SETTINGS_PATH = DATA_DIR / "settings.json"
SESSION_FILE = "session.json"  # "remember me" token, kept next to settings.json
GOOGLE_CLIENT_FILE = "config/google_oauth_client.json"  # see docs/GOOGLE_SIGN_IN_SETUP.md
MANUAL_PATH = BUNDLE_DIR / "docs" / "User_Manual.pdf"  # built by docs/build_manual.py


def google_client_path(settings_path: Path, frozen: bool = FROZEN,
                       bundle_dir: Path = BUNDLE_DIR) -> Path:
    """Google OAuth client file: next to the settings; the installed app falls back to the
    client shipped with it (a desktop client's secret is not confidential, see Google's
    documentation for installed apps)."""
    own = Path(settings_path).parent / GOOGLE_CLIENT_FILE
    if frozen and not own.exists():
        return Path(bundle_dir) / GOOGLE_CLIENT_FILE
    return own

if str(PROJECT_DIR) not in sys.path:
    sys.path.insert(0, str(PROJECT_DIR))


def crash_report_card(exc_type, exc, details: str):
    """The themed "Something went wrong" dialog (its own window; the app may be unstable)."""
    from PySide6.QtGui import QGuiApplication

    from gui.dialogs import Choice, DialogCard
    from gui.theme import Icons

    def copy_details() -> None:
        QGuiApplication.clipboard().setText(details)

    return DialogCard(
        "Something went wrong",
        f"An unexpected error occurred: {exc_type.__name__}: {exc}\n\n"
        "You can keep working, but save your work soon. “Copy Details” copies the technical "
        "report, for example to include in a bug report.",
        kind="error", details=details, width=520,
        choices=[Choice("Copy Details", "copy", icon=Icons.COPY, left=True, closes=False,
                        action=copy_details),
                 Choice("Close", "close", variant="primary")],
        default="close", cancel="close")


def _install_exception_hook() -> None:
    """Show unexpected errors to the user instead of failing silently."""
    from PySide6.QtWidgets import QApplication

    def hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        logging.getLogger("cpu_scheduler").error("Unhandled error:\n%s", text)
        if QApplication.instance() is not None:
            from gui.dialogs import run_dialog
            run_dialog(None, crash_report_card(exc_type, exc, text))

    sys.excepthook = hook


def _open_history(db_path: Path, on_corrupt_db: Callable[[Path, str], bool] | None):
    """Open the history database. Returns (history or None, message for the user or None).

    A damaged file is never deleted: if the user agrees it is renamed aside
    (cpu_scheduler.corrupt-<date>.db) and a new, empty database is created.
    """
    from database.history import CorruptDatabaseError, HistoryError, SimulationHistory

    log = logging.getLogger("cpu_scheduler")
    try:
        return SimulationHistory(db_path), None
    except CorruptDatabaseError as exc:
        log.error("%s", exc)
        if on_corrupt_db is None or not on_corrupt_db(db_path, str(exc)):
            return None, "History database is damaged — runs will not be saved this session."
        try:
            backup = SimulationHistory.backup_corrupt_file(db_path)
            return SimulationHistory(db_path), (f"The damaged history database was kept as "
                                                f"{backup.name}; a new one was created.")
        except HistoryError as exc2:
            log.error("%s", exc2)
            return None, f"History is unavailable: {exc2}"
    except HistoryError as exc:
        log.error("%s", exc)
        return None, "History database unavailable — runs will not be saved."


def create_app_window(db_path: Path = DB_PATH, settings_path: Path = SETTINGS_PATH,
                      on_corrupt_db: Callable[[Path, str], bool] | None = None):
    """Build the application state and main window (also used by GUI tests).

    ``on_corrupt_db(path, reason)`` is asked whether a damaged database may be moved aside
    and replaced; without it the app simply runs without history. Accounts share the same
    database; a valid "remember me" session signs the user in straight away, otherwise
    the sign-in screen is shown.
    """
    from PySide6.QtCore import QTimer
    from PySide6.QtWidgets import QApplication

    from database.accounts import AccountStore
    from gui.app_state import AppState
    from gui.main_window import MainWindow
    from gui.settings_store import load_settings

    # Fusion gives the style sheet full control (the native Windows 11 style adds its own
    # selection markers and focus decorations on top of the theme).
    QApplication.instance().setStyle("Fusion")
    from PySide6.QtGui import QIcon

    from gui.theme import APP_ICON
    QApplication.instance().setWindowIcon(QIcon(APP_ICON))  # title bar, taskbar, Alt+Tab
    settings = load_settings(settings_path)
    # Style sheet first: widgets are then styled once as they are created, instead of all
    # being re-styled when the sheet is applied afterwards (several seconds).
    from gui.theme import build_stylesheet, palette, set_chart_theme_name
    set_chart_theme_name(settings.theme)
    QApplication.instance().setStyleSheet(build_stylesheet(palette(settings.theme)))
    history, message = _open_history(db_path, on_corrupt_db)
    accounts = AccountStore(history.db_path) if history is not None else None
    state = AppState(settings, history, settings_path, accounts=accounts,
                     session_path=Path(settings_path).with_name(SESSION_FILE),
                     google_client_path=google_client_path(settings_path),
                     manual_path=MANUAL_PATH)
    window = MainWindow(state)
    state.restore_session()
    if message:
        state.startup_message = message
        # Shown once the window is on screen, otherwise the notice would vanish unseen.
        QTimer.singleShot(800, lambda: state.warn.emit(message))
    return state, window


def corrupt_db_card(path: Path, reason: str):
    """Asked at start-up (before the main window exists) when the database cannot be read."""
    from gui.dialogs import Choice, DialogCard

    return DialogCard(
        "History database damaged",
        f"The simulation history file “{path.name}” cannot be read.\n\n"
        "Keep the damaged file as a backup and start a new, empty history? Choose “Continue "
        "Without History” to leave the file untouched (nothing will be saved this session).",
        kind="warning", details=reason, width=520,
        choices=[Choice("Continue Without History", False),
                 Choice("Back Up and Start New", True, variant="primary")],
        default=True, cancel=False)


def _ask_replace_corrupt_db(path: Path, reason: str) -> bool:
    from gui.dialogs import run_dialog

    return run_dialog(None, corrupt_db_card(path, reason)) is True


def _prepare_packaged_app() -> None:
    """Installed app: create the data folder and log to a file (there is no console)."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    for name in ("stdout", "stderr"):  # windowed builds have none; libraries may still write
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))


def main() -> int:
    if "--self-test" in sys.argv:  # smoke test of a build; never touches the user's data
        import selftest
        index = sys.argv.index("--self-test")
        report = sys.argv[index + 1] if index + 1 < len(sys.argv) else "selftest.json"
        return selftest.run(Path(report))
    if FROZEN:
        _prepare_packaged_app()
        from logging.handlers import RotatingFileHandler
        handler = RotatingFileHandler(DATA_DIR / "app.log", maxBytes=1_000_000, backupCount=2,
                                      encoding="utf-8")
        logging.basicConfig(level=logging.INFO, handlers=[handler],
                            format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    else:
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    from gui.window_chrome import set_app_user_model_id
    set_app_user_model_id()  # our own taskbar button and icon instead of Python's
    app = QApplication(sys.argv)
    app.setApplicationName("CPU Scheduling Simulator")
    app.setFont(QFont("Segoe UI", 10))
    _install_exception_hook()
    _state, window = create_app_window(on_corrupt_db=_ask_replace_corrupt_db)
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

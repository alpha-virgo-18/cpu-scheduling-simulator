"""GUI tests for accounts: sign-in screen, sign-up, remember me, guest mode, per-user
history and settings, sign-out, password reset, lockout and importing older runs."""
import sqlite3

import pytest
from PySide6.QtCore import QCoreApplication, QEvent

from core.models import SchedulerConfig
from tests.helpers import CLASSIC
from tests.test_accounts import OLD_SCHEMA

PASSWORD = "password123"


@pytest.fixture
def fresh(qapp, tmp_path, dialogs):
    """Factory for windows that start signed out (several may share one folder)."""
    from main import create_app_window
    windows = []

    def make(folder=tmp_path):
        state, window = create_app_window(folder / "cpu_scheduler.db", folder / "settings.json")
        window.resize(1300, 860)
        window.show()
        qapp.processEvents()
        windows.append(window)
        return state, window

    yield make
    for window in windows:
        window.close()
        window.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


def fill(panel, **values):
    for key, value in values.items():
        panel.fields[key].setText(value)


def sign_up_via_form(window, name="Ayesha Khan", email="ayesha@example.com", remember=False):
    auth = window.auth
    auth.show_panel("sign_up")
    fill(auth.sign_up_panel, name=name, email=email, password=PASSWORD, confirm=PASSWORD)
    auth.remember_sign_up.setChecked(remember)
    auth._sign_up()


def sign_in_via_form(window, email="ayesha@example.com", password=PASSWORD, remember=False):
    auth = window.auth
    auth.show_panel("sign_in")
    fill(auth.sign_in_panel, email=email, password=password)
    auth.remember_sign_in.setChecked(remember)
    auth._sign_in()


def test_starts_on_the_sign_in_screen(fresh):
    state, window = fresh()
    assert state.mode == "signed_out" and window.root_stack.currentWidget() is window.auth
    assert window.windowTitle().endswith("Sign in")
    assert window.auth.sign_in_panel.isVisibleTo(window.auth)
    assert not window.auth.sign_up_panel.isVisibleTo(window.auth)


def test_sign_up_through_the_form(fresh, dialogs):
    state, window = fresh()
    sign_up_via_form(window)
    assert state.user is not None and state.user.email == "ayesha@example.com"
    assert len(dialogs["codes"]) == 1  # recovery code shown once
    assert window.root_stack.currentWidget() is window.shell
    assert window.pages["dashboard"].header.title_label.text() == "Welcome, Ayesha"
    assert window.account_name.full_text() == "Ayesha Khan" and window.avatar.text() == "AK"
    assert window.windowTitle().endswith("Ayesha Khan")


def test_sign_up_form_shows_field_errors(fresh):
    state, window = fresh()
    auth = window.auth
    auth.show_panel("sign_up")
    fill(auth.sign_up_panel, name="A", email="a@example.com", password=PASSWORD,
         confirm="different1")
    auth._sign_up()
    panel = auth.sign_up_panel
    assert state.user is None and "do not match" in panel.message.text()
    assert panel.fields["confirm"].property("invalid") == "true"
    fill(panel, email="not-an-email", confirm=PASSWORD)
    auth._sign_up()
    assert "valid e-mail" in panel.message.text()
    assert panel.fields["email"].property("invalid") == "true"


def test_sign_in_and_greeting(fresh):
    state, window = fresh()
    sign_up_via_form(window)
    window.sign_out()
    assert window.root_stack.currentWidget() is window.auth
    sign_in_via_form(window, password="wrong password")
    assert state.user is None
    assert "Incorrect e-mail or password" in window.auth.sign_in_panel.message.text()
    assert window.auth.sign_in_panel.fields["password"].text() == ""  # cleared after failure
    sign_in_via_form(window)
    assert state.user.first_name == "Ayesha"
    assert window.pages["dashboard"].header.title_label.text() == "Welcome back, Ayesha"


def test_lockout_message_on_the_form(fresh):
    state, window = fresh()
    sign_up_via_form(window)
    window.sign_out()
    for _ in range(5):
        sign_in_via_form(window, password="wrong password")
    assert "Too many failed attempts" in window.auth.sign_in_panel.message.text()
    sign_in_via_form(window)
    assert state.user is None  # locked even with the right password


def test_remember_me_restores_the_session(fresh, tmp_path):
    state, window = fresh()
    sign_up_via_form(window, remember=True)
    session_file = tmp_path / "session.json"
    assert session_file.exists() and "token" in session_file.read_text()
    state2, window2 = fresh()  # "restart" with the same files
    assert state2.user is not None and state2.user.email == "ayesha@example.com"
    assert window2.root_stack.currentWidget() is window2.shell
    window2.sign_out()
    assert not session_file.exists()
    state3, _ = fresh()
    assert state3.user is None and state3.mode == "signed_out"


def test_without_remember_me_nothing_is_kept(fresh, tmp_path):
    state, window = fresh()
    sign_up_via_form(window, remember=False)
    assert not (tmp_path / "session.json").exists()
    state2, _ = fresh()
    assert state2.mode == "signed_out"


def test_guest_mode_saves_nothing(fresh):
    state, window = fresh()
    window.auth._guest()
    assert state.mode == "guest" and window.root_stack.currentWidget() is window.shell
    assert window.pages["dashboard"].header.title_label.text() == "Welcome, guest"
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    assert state.history.count() == 0
    sim = window.pages["simulation"]
    assert not sim.save_btn.isEnabled() and "Sign in" in sim.save_btn.toolTip()
    history = window.pages["history"]
    window.navigate("history")
    assert history.guest_card.isVisibleTo(history) and not history.clear_btn.isEnabled()
    assert window.pages["settings"].account_name.text() == "Guest"
    assert window.sign_in_btn.isVisibleTo(window) and not window.sign_out_btn.isVisibleTo(window)


def test_history_is_private_per_account(fresh):
    state, window = fresh()
    sign_up_via_form(window, "Ali Raza", "ali@example.com")
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    state.run_simulation("rr")
    assert state.history_count() == 2
    window.sign_out()
    assert state.processes == [] and state.current_result is None  # workspace cleared
    sign_up_via_form(window, "Sara Ahmed", "sara@example.com")
    assert state.history_count() == 0
    window.navigate("history")
    assert window.pages["history"].table.rowCount() == 0
    window.navigate("analysis")
    assert window.pages["analysis"].selector.count() == 0
    state.set_processes(CLASSIC)
    state.run_simulation("sjf")
    window.pages["history"]._clear_all()  # "Clear My History"
    assert state.history_count() == 0
    assert state.history.count() == 2  # Ali's runs are untouched


def test_settings_are_per_account(fresh):
    state, window = fresh()
    sign_up_via_form(window)
    state.set_theme("light")
    state.set_config(SchedulerConfig(time_quantum=5))
    window.sign_out()
    assert state.settings.theme == "dark" and state.config.time_quantum == 2  # guest defaults
    sign_in_via_form(window)
    assert state.settings.theme == "light" and state.config.time_quantum == 5
    assert window.pages["algorithms"].quantum.value() == 5


def test_reset_password_with_recovery_code(fresh, dialogs):
    state, window = fresh()
    sign_up_via_form(window)
    code = dialogs["codes"][-1]
    window.sign_out()
    auth = window.auth
    auth.show_panel("forgot")
    fill(auth.forgot_panel, email="ayesha@example.com", code="WRONG-CODE0-00000-00000",
         password="new password 1", confirm="new password 1")
    auth._reset_password()
    assert "not correct" in auth.forgot_panel.message.text()
    fill(auth.forgot_panel, code=code)
    auth._reset_password()
    assert len(dialogs["codes"]) == 2 and dialogs["codes"][-1] != code  # new one-time code
    assert auth.sign_in_panel.isVisibleTo(auth)
    assert "Password changed" in auth.sign_in_panel.message.text()
    sign_in_via_form(window, password="new password 1")
    assert state.user is not None


def test_change_password_dialog(app_window):
    from gui.account_dialogs import ChangePasswordCard
    state, window, _ = app_window
    dialog = ChangePasswordCard(state)
    dialog.fields["current"].setText("wrong one")
    dialog.fields["password"].setText("another pass 1")
    dialog.fields["confirm"].setText("another pass 1")
    dialog.choose(True)  # Save Password
    assert "current password is not correct" in dialog.error.text()
    assert not dialog.is_finished  # stays open to fix the mistake
    dialog.fields["current"].setText("password123")
    dialog.choose(True)
    assert dialog.is_finished and dialog.result is True
    window.sign_out()
    assert state.sign_in("tester@example.com", "another pass 1") is not None


def _old_database(path):
    with sqlite3.connect(path) as conn:
        conn.executescript(OLD_SCHEMA)
    conn.close()


def test_runs_from_before_accounts_can_be_imported(fresh, tmp_path, dialogs):
    _old_database(tmp_path / "cpu_scheduler.db")
    state, window = fresh()
    assert list(tmp_path.glob("cpu_scheduler.pre-accounts-*.db"))  # backup written
    dialogs["legacy"] = "import"
    sign_up_via_form(window)
    window.offer_legacy_import()
    assert state.history_count() == 1
    assert state.legacy_runs_to_offer() == 0


def test_declined_import_is_not_offered_again(fresh, tmp_path, dialogs):
    _old_database(tmp_path / "cpu_scheduler.db")
    state, window = fresh()
    dialogs["legacy"] = "never"
    sign_up_via_form(window)
    window.offer_legacy_import()
    assert state.history_count() == 0 and state.legacy_runs_to_offer() == 0
    assert state.history.unowned_count() == 1  # still there (and in the backup)


def test_not_now_asks_again_later(fresh, tmp_path, dialogs):
    _old_database(tmp_path / "cpu_scheduler.db")
    state, window = fresh()
    dialogs["legacy"] = "later"
    sign_up_via_form(window)
    window.offer_legacy_import()
    assert state.legacy_runs_to_offer() == 1

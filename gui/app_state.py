"""Shared application state. Pages observe its signals instead of talking to each other.

AppState only *coordinates*: scheduling is delegated to core.scheduler, persistence to
database.history and database.accounts. It also knows who is using the app:

    signed_out  the sign-in screen is shown
    guest       everything works, but nothing is saved to history
    user        a signed-in account with its own private history and settings
"""
from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path
from typing import Sequence

from PySide6.QtCore import QObject, Signal

from auth.google_oauth import (GoogleClientConfig, GoogleProfile, GoogleSignInError,
                               load_client_config)
from auth.secure_store import SecureStoreError, read_session_token, write_session_token
from auth.validation import AccountError
from core.metrics import starvation_threshold as compute_threshold
from core.models import PriorityOrder, Process, ScheduleResult, SchedulerConfig
from core.process import ValidationError, validate_processes
from core.scheduler import ALGORITHMS, run_algorithm, run_all
from database.accounts import AccountStore, User
from database.history import HistoryEntry, HistoryError, SimulationHistory
from gui.settings_store import AppSettings, save_settings, settings_from_dict

log = logging.getLogger(__name__)

SIGNED_OUT, GUEST, USER = "signed_out", "guest", "user"


def config_from_settings(settings: AppSettings) -> SchedulerConfig:
    """The scheduling parameters stored in ``settings`` (out-of-range values are clamped)."""
    try:
        order = PriorityOrder(settings.priority_order)
    except ValueError:
        order = PriorityOrder.LOWER_IS_HIGHER
    return SchedulerConfig(time_quantum=max(1, settings.time_quantum),
                           context_switch_enabled=settings.context_switch_enabled,
                           context_switch_cost=max(0, settings.context_switch_cost),
                           priority_order=order,
                           mlfq_quanta=tuple(settings.mlfq_quanta),
                           mlfq_boost=max(0, settings.mlfq_boost),
                           aging_interval=max(0, settings.aging_interval))


_config_from = config_from_settings


class AppState(QObject):
    processes_changed = Signal()
    config_changed = Signal()
    starvation_changed = Signal()  # only the threshold for flagging long waits changed
    algorithm_changed = Signal()
    result_changed = Signal()
    history_changed = Signal()
    battle_changed = Signal()
    theme_changed = Signal(str)
    user_changed = Signal()  # signed in, signed out or continued as guest
    navigate_requested = Signal(str)
    notify = Signal(str)  # something was done ("Added P5.") - shown with a check mark
    hint = Signal(str)  # a pointer for the user ("Add processes first") - info symbol
    warn = Signal(str)  # a problem that did not stop the app - warning symbol

    def __init__(self, settings: AppSettings, history: SimulationHistory | None,
                 settings_path: Path | None = None, accounts: AccountStore | None = None,
                 session_path: Path | None = None, google_client_path: Path | None = None,
                 manual_path: Path | None = None):
        super().__init__()
        self.settings = settings  # the active settings (guest or signed-in user)
        self._guest_settings = AppSettings(**asdict(settings))  # settings.json
        self.history = history
        self.accounts = accounts
        self.settings_path = settings_path
        self.session_path = session_path
        self.google_client_path = google_client_path
        self.manual_path = manual_path  # docs/User_Manual.pdf
        self.mode = SIGNED_OUT
        self.user: User | None = None
        self.processes: list[Process] = []
        self.algorithm_key = settings.algorithm_key if settings.algorithm_key in ALGORITHMS else "fcfs"
        self.config = _config_from(settings)
        self.current_result: ScheduleResult | None = None
        self.current_result_id: int | None = None
        self.battle_results: dict[str, ScheduleResult] | None = None
        self._last_history_error = ""
        self.startup_message: str | None = None  # e.g. history problems found at launch

    # ------------------------------------------------------------------ who is using the app
    @property
    def can_save_history(self) -> bool:
        return self.user is not None and self.history is not None

    def restore_session(self) -> bool:
        """Sign in from the "remember me" file if its token is still valid."""
        token = self._read_session_token()
        if not token or self.accounts is None:
            return False
        try:
            user = self.accounts.user_for_session(token)
        except HistoryError as exc:
            log.error("%s", exc)
            return False
        if user is None:
            self._delete_session_file()  # expired or revoked
            return False
        self._begin_user_session(user)
        return True

    def sign_in(self, email: str, password: str, remember: bool = False) -> User:
        user = self._require_accounts().sign_in(email, password)
        self._remember(user, remember)
        self._begin_user_session(user)
        return user

    def sign_up(self, display_name: str, email: str, password: str, confirm: str,
                remember: bool = False) -> tuple[User, str]:
        """Create an account and sign in; returns the user and the one-time recovery code."""
        user, code = self._require_accounts().sign_up(display_name, email, password, confirm)
        self._remember(user, remember)
        self._begin_user_session(user)
        return user, code

    # ------------------------------------------------------------------ Google
    @property
    def google_configured(self) -> bool:
        """True when the OAuth client file exists (validity is checked when it is used)."""
        return (self.accounts is not None and self.google_client_path is not None
                and self.google_client_path.exists())

    def google_config(self) -> GoogleClientConfig:
        if self.accounts is None:
            raise GoogleSignInError("Accounts are unavailable because the database could not "
                                    "be opened.", "config")
        if self.google_client_path is None:
            raise GoogleSignInError("Google sign-in is not set up on this computer.", "config")
        return load_client_config(self.google_client_path)

    def sign_in_with_google(self, profile: GoogleProfile, remember: bool = False) -> User:
        """May raise GoogleLinkRequired when the e-mail belongs to a password account."""
        user = self._require_accounts().sign_in_with_google(
            profile.sub, profile.email, profile.name, profile.picture, profile.email_verified)
        self._remember(user, remember)
        self._begin_user_session(user)
        return user

    def link_google(self, email: str, password: str, profile: GoogleProfile,
                    remember: bool = False) -> User:
        user = self._require_accounts().link_google(email, password, profile.sub,
                                                    profile.picture)
        self._remember(user, remember)
        self._begin_user_session(user)
        return user

    def reset_password(self, email: str, recovery_code: str, new: str, confirm: str) -> str:
        return self._require_accounts().reset_password(email, recovery_code, new, confirm)

    def change_password(self, current: str, new: str, confirm: str) -> None:
        if self.user is None:
            raise AccountError("Sign in first.")
        self._require_accounts().change_password(self.user.id, current, new, confirm)

    def continue_as_guest(self) -> None:
        self._end_user_session()
        self.mode = GUEST
        self.user_changed.emit()

    def sign_out(self) -> None:
        """End the session (and the remembered sign-in) and return to the sign-in screen."""
        token = self._read_session_token()
        if token and self.accounts is not None:
            try:
                self.accounts.end_session(token)
            except HistoryError as exc:
                log.error("%s", exc)
        self._delete_session_file()
        self._end_user_session()
        self.mode = SIGNED_OUT
        self.user_changed.emit()

    def _require_accounts(self) -> AccountStore:
        if self.accounts is None:
            raise AccountError("Accounts are unavailable because the database could not be "
                               "opened. You can continue as a guest.")
        return self.accounts

    def _remember(self, user: User, remember: bool) -> None:
        if not remember or self.session_path is None:
            self._delete_session_file()
            return
        token = self._require_accounts().create_session(user.id)
        try:  # encrypted for this Windows user (DPAPI); never stored in plain text
            write_session_token(self.session_path, token)
        except (OSError, SecureStoreError) as exc:
            log.error("Could not save the sign-in: %s", exc)
            self.warn.emit("Signed in, but “Remember me” could not be saved.")

    def _read_session_token(self) -> str | None:
        if self.session_path is None:
            return None
        return read_session_token(self.session_path)

    def _delete_session_file(self) -> None:
        if self.session_path is not None:
            try:
                self.session_path.unlink(missing_ok=True)
            except OSError as exc:
                log.error("Could not remove the saved sign-in: %s", exc)

    def _begin_user_session(self, user: User) -> None:
        if self.user is None:  # coming from guest / signed out: keep their settings aside
            self._guest_settings = AppSettings(**asdict(self.settings))
        self.user = user
        self.mode = USER
        stored = self._load_user_settings(user)
        self._apply_settings(settings_from_dict(stored, base=self._guest_settings))
        if not stored:  # first sign-in: start from the current preferences
            self.persist_settings()
        self._reset_workspace()
        self.user_changed.emit()

    def _end_user_session(self) -> None:
        if self.user is not None:
            self.user = None
            self._apply_settings(self._guest_settings)
        self._reset_workspace()

    def _load_user_settings(self, user: User) -> dict:
        try:
            return self._require_accounts().load_settings(user.id)
        except HistoryError as exc:
            self._report_history_error(exc)
            return {}

    def _apply_settings(self, new: AppSettings) -> None:
        old_theme = self.settings.theme
        for key, value in asdict(new).items():
            setattr(self.settings, key, value)
        self.config = _config_from(self.settings)
        key = self.settings.algorithm_key
        self.algorithm_key = key if key in ALGORITHMS else "fcfs"
        self.config_changed.emit()
        self.starvation_changed.emit()
        self.algorithm_changed.emit()
        if self.settings.theme != old_theme:
            self.theme_changed.emit(self.settings.theme)

    def _reset_workspace(self) -> None:
        """A different person is now using the app: start from an empty workspace."""
        self.processes = []
        self.current_result = None
        self.current_result_id = None
        self.battle_results = None
        self._last_history_error = ""
        self.processes_changed.emit()
        self.result_changed.emit()
        self.battle_changed.emit()
        self.history_changed.emit()

    # ------------------------------------------------------------------ runs saved before accounts
    def legacy_runs_to_offer(self) -> int:
        """Runs from before accounts that the signed-in user may import (0 = nothing to ask)."""
        if not self.can_save_history:
            return 0
        try:
            if self.history.legacy_import_state() != "pending":
                return 0
            return self.history.unowned_count()
        except HistoryError as exc:
            self._report_history_error(exc)
            return 0

    def import_legacy_runs(self) -> int:
        moved = self._require_history().claim_unowned(self.user.id)
        self.history_changed.emit()
        return moved

    def decline_legacy_runs(self) -> None:
        self._require_history().set_legacy_import_state("declined")

    # ------------------------------------------------------------------ processes
    def set_processes(self, processes: Sequence[Process]) -> None:
        processes = list(processes)
        if processes:
            validate_processes(processes)
        self.processes = processes
        self.processes_changed.emit()

    def add_process(self, process: Process) -> None:
        self.set_processes(self.processes + [process])

    def update_process(self, old_pid: str, process: Process) -> None:
        if old_pid not in {p.pid for p in self.processes}:
            raise ValidationError(f"Process '{old_pid}' no longer exists.")
        self.set_processes([process if p.pid == old_pid else p for p in self.processes])

    def remove_processes(self, pids: Sequence[str]) -> None:
        doomed = set(pids)
        self.set_processes([p for p in self.processes if p.pid not in doomed])

    def clear_processes(self) -> None:
        self.set_processes([])

    def result_matches_processes(self) -> bool:
        """True when the current result was computed from the current workload."""
        return (self.current_result is not None
                and list(self.current_result.processes) == self.processes)

    # ------------------------------------------------------------------ configuration
    def set_algorithm(self, key: str) -> None:
        if key not in ALGORITHMS:
            raise ValidationError(f"Unknown algorithm '{key}'.")
        if key != self.algorithm_key:
            self.algorithm_key = key
            self.settings.algorithm_key = key
            self.persist_settings()
            self.algorithm_changed.emit()

    def set_config(self, config: SchedulerConfig) -> None:
        if config != self.config:
            self.config = config
            self.settings.time_quantum = config.time_quantum
            self.settings.context_switch_enabled = config.context_switch_enabled
            self.settings.context_switch_cost = config.context_switch_cost
            self.settings.priority_order = config.priority_order.value
            self.settings.mlfq_quanta = list(config.mlfq_quanta)
            self.settings.mlfq_boost = config.mlfq_boost
            self.settings.aging_interval = config.aging_interval
            self.persist_settings()
            self.config_changed.emit()

    def set_starvation_threshold(self, value: int) -> None:
        """0 = automatic (twice the average wait), otherwise a fixed number of time units."""
        value = max(0, int(value))
        if value != self.settings.starvation_threshold:
            self.settings.starvation_threshold = value
            self.persist_settings()
            self.starvation_changed.emit()

    def starvation_threshold(self, *results: ScheduleResult) -> float:
        """Threshold for flagging starving processes, shared by all ``results`` compared."""
        waits = [r.waiting_time for result in results for r in result.process_results]
        return compute_threshold(waits, self.settings.starvation_threshold)

    def set_theme(self, name: str) -> None:
        if name != self.settings.theme:
            self.settings.theme = name
            self.persist_settings()
            self.theme_changed.emit(name)

    def set_tutorial_preference(self, value: str) -> None:
        """"ask" (offer the tour), "never" (don't show again) or "done" (taken or skipped)."""
        if value not in ("ask", "never", "done"):
            raise ValueError(value)
        if self.settings.tutorial != value:
            self.settings.tutorial = value
            self.persist_settings()

    def persist_settings(self) -> None:
        """Signed-in users keep settings in their account; guests use settings.json."""
        if self.user is not None and self.accounts is not None:
            try:
                self.accounts.save_settings(self.user.id, asdict(self.settings))
            except HistoryError as exc:
                self._report_history_error(exc)
            return
        self._guest_settings = AppSettings(**asdict(self.settings))
        if self.settings_path is None:
            return
        try:
            save_settings(self.settings, self.settings_path)
        except OSError as exc:
            log.error("Could not save settings: %s", exc)
            self.warn.emit(f"Could not save settings: {exc}")

    # ------------------------------------------------------------------ simulation
    def run_simulation(self, key: str | None = None,
                       config: SchedulerConfig | None = None) -> ScheduleResult:
        """Run one algorithm on the current workload; raises ValidationError on bad input."""
        key = key or self.algorithm_key
        result = run_algorithm(key, self.processes, config or self.config)
        self.set_current_result(result, saved_id=None)
        if self.settings.autosave_history and self.can_save_history:
            try:
                self.current_result_id = self.history.save(result, owner=self.user.id)
                self.history_changed.emit()
            except HistoryError as exc:
                log.error("%s", exc)
                self.warn.emit(f"Simulation ran, but saving to history failed: {exc}")
        return result

    def set_current_result(self, result: ScheduleResult, saved_id: int | None) -> None:
        self.current_result = result
        self.current_result_id = saved_id
        self.result_changed.emit()

    def save_current_result(self) -> int | None:
        if self.current_result is None:
            return None
        if self.current_result_id is None:
            self.current_result_id = self._require_history().save(self.current_result,
                                                                  owner=self.user.id)
            self.history_changed.emit()
        return self.current_result_id

    def run_battle(self) -> dict[str, ScheduleResult]:
        self.battle_results = run_all(self.processes, self.config)
        self.battle_changed.emit()
        return self.battle_results

    def open_history_entry(self, sim_id: int) -> ScheduleResult:
        result = self.load_history(sim_id)
        self.set_current_result(result, saved_id=sim_id)
        return result

    # ------------------------------------------------------------------ history access
    # Pages read and change history only through these methods. They always act on the
    # signed-in user's own runs, report database problems consistently, and never let
    # an exception escape unhandled.
    def _require_history(self) -> SimulationHistory:
        if self.user is None:
            raise HistoryError("Sign in to save simulations to your personal history.")
        if self.history is None:
            raise HistoryError("The history database is not available, so runs cannot be "
                               "saved or opened.")
        return self.history

    def _report_history_error(self, exc: HistoryError) -> None:
        log.error("%s", exc)
        if str(exc) != self._last_history_error:  # one toast per distinct problem
            self._last_history_error = str(exc)
            self.warn.emit(str(exc))

    def history_entries(self, limit: int | None = None) -> list[HistoryEntry]:
        """The user's saved runs, newest first; empty (plus a notice) if the database fails."""
        if not self.can_save_history:
            return []
        try:
            entries = self.history.list_entries(limit, owner=self.user.id)
        except HistoryError as exc:
            self._report_history_error(exc)
            return []
        self._last_history_error = ""
        return entries

    def history_count(self) -> int:
        if not self.can_save_history:
            return 0
        try:
            return self.history.count(owner=self.user.id)
        except HistoryError as exc:
            self._report_history_error(exc)
            return 0

    def load_history(self, sim_id: int) -> ScheduleResult:
        return self._require_history().load(sim_id, owner=self.user.id)

    def delete_history(self, sim_ids: Sequence[int]) -> int:
        """Delete saved runs; the open result becomes unsaved if it was among them."""
        history = self._require_history()
        deleted = 0
        try:
            for sim_id in sim_ids:
                deleted += int(history.delete(sim_id, owner=self.user.id))
        finally:
            if self.current_result_id in set(sim_ids):
                self.current_result_id = None
            self.history_changed.emit()
        return deleted

    def clear_history(self) -> int:
        """Delete all of the signed-in user's saved runs (other accounts are untouched)."""
        history = self._require_history()
        try:
            return history.clear(owner=self.user.id)
        finally:
            self.current_result_id = None
            self.history_changed.emit()

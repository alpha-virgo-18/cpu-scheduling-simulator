"""Settings: appearance, behaviour defaults and data management."""
from __future__ import annotations

from dataclasses import asdict

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QGridLayout, QHBoxLayout, QLineEdit,
                               QRadioButton, QVBoxLayout)

from database.history import HistoryError
from gui import account_dialogs
from gui.app_state import AppState, config_from_settings
from gui.settings_store import AppSettings
from gui.theme import Icons
from gui.widgets import BasePage, Card, button, confirm, label, show_error


class SettingsPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Settings", "Your preferences are saved to your account "
                                     "(guests: settings.json in the project folder).")
        self.state = state

        account = Card("Account", icon=Icons.CONTACT)
        top = QHBoxLayout()
        top.setSpacing(12)
        self.account_avatar = label("?")
        self.account_avatar.setObjectName("Avatar")
        self.account_avatar.setFixedSize(34, 34)
        self.account_avatar.setAlignment(Qt.AlignCenter)
        top.addWidget(self.account_avatar)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.account_name = label("", "card-title")
        self.account_name.setTextFormat(Qt.PlainText)
        self.account_detail = label("", "muted", wrap=True)
        self.account_detail.setTextFormat(Qt.PlainText)
        names.addWidget(self.account_name)
        names.addWidget(self.account_detail)
        top.addLayout(names, 1)
        account.add(top)
        account_actions = QHBoxLayout()
        self.password_btn = button("Change Password…", self._change_password, icon=Icons.KEY)
        self.sign_out_btn = button("Sign Out", lambda: self.window().sign_out(),
                                   icon=Icons.SIGN_OUT)
        self.sign_in_btn = button("Sign In or Create Account", lambda: self.window().sign_out(),
                                  variant="primary", icon=Icons.CONTACT)
        for widget in (self.password_btn, self.sign_out_btn, self.sign_in_btn):
            account_actions.addWidget(widget)
        account_actions.addStretch(1)
        account.add(account_actions)
        self.body.addWidget(account)

        appearance = self.appearance_card = Card("Appearance", icon=Icons.PALETTE)
        row = QHBoxLayout()
        self.dark_radio = QRadioButton("Dark theme")
        self.light_radio = QRadioButton("Light theme")
        group = QButtonGroup(self)
        group.addButton(self.dark_radio)
        group.addButton(self.light_radio)
        row.addWidget(self.dark_radio)
        row.addWidget(self.light_radio)
        row.addStretch(1)
        appearance.add(row)
        self.dark_radio.toggled.connect(lambda on: on and state.set_theme("dark"))
        self.light_radio.toggled.connect(lambda on: on and state.set_theme("light"))
        self.body.addWidget(appearance)

        behaviour = Card("Simulation behaviour", icon=Icons.SLIDERS)
        self.autosave = QCheckBox("Automatically save every simulation run to history")
        self.time_labels = QCheckBox("Show segment time labels on new Gantt charts")
        self.process_rows = QCheckBox("Show per-process rows on new Gantt charts")
        for box in (self.autosave, self.time_labels, self.process_rows):
            behaviour.add(box)
            box.toggled.connect(self._save_flags)
        behaviour.add(label("Time quantum, priority interpretation, context-switch overhead, "
                            "MLFQ levels, aging and the starvation threshold are configured on "
                            "the Scheduling Algorithms page.", "small", wrap=True))
        open_row = QHBoxLayout()
        open_row.addWidget(button("Open Scheduling Algorithms",
                                  lambda: state.navigate_requested.emit("algorithms"),
                                  icon=Icons.ALGORITHMS))
        open_row.addStretch(1)
        behaviour.add(open_row)
        self.body.addWidget(behaviour)

        help_card = Card("Help", "New here, or need a reminder of where things are?",
                         icon=Icons.HELP)
        help_row = QHBoxLayout()
        help_row.addWidget(button("Replay the Tour", lambda: self.window().start_tour(),
                                  icon=Icons.HELP))
        self.manual_btn = button("Open User Manual", lambda: self.window().open_manual(),
                                 icon=Icons.BOOK)
        help_row.addWidget(self.manual_btn)
        help_row.addStretch(1)
        help_card.add(help_row)
        self.tour_note = label("", "small", wrap=True)
        help_card.add(self.tour_note)
        self.body.addWidget(help_card)

        data = Card("Data", icon=Icons.ARCHIVE)
        info = QGridLayout()
        info.setHorizontalSpacing(12)
        info.setVerticalSpacing(6)
        # Paths go in read-only fields: they scroll and can be copied, and a long path
        # never forces the page wider than the window.
        self.db_path_field = QLineEdit()
        self.settings_path_field = QLineEdit()
        for field, name in ((self.db_path_field, "History database location"),
                            (self.settings_path_field, "Settings file location")):
            field.setReadOnly(True)
            field.setAccessibleName(name)
        self.count_label = label("", "muted")
        for row, (text, widget) in enumerate((("History database", self.db_path_field),
                                              ("Saved simulations", self.count_label),
                                              ("Settings file", self.settings_path_field))):
            info.addWidget(label(text, "stat-label"), row, 0)
            info.addWidget(widget, row, 1)
        info.setColumnStretch(1, 1)
        data.add(info)
        actions = QHBoxLayout()
        self.delete_history_btn = button("Delete My History", self._clear_history,
                                         variant="danger", icon=Icons.DELETE)
        actions.addWidget(self.delete_history_btn)
        actions.addWidget(button("Reset Settings to Defaults", self._reset_settings,
                                 icon=Icons.RESET))
        actions.addStretch(1)
        data.add(actions)
        self.body.addWidget(data)
        self.body.addStretch(1)

        state.theme_changed.connect(lambda _n: self._load())
        state.history_changed.connect(self._load)
        state.user_changed.connect(self._load)
        self._load()

    def on_page_shown(self) -> None:
        self._load()

    def _load_account(self) -> None:
        user = self.state.user
        if user is not None:
            methods = [m for m, on in (("password", user.has_password),
                                       ("Google", user.google_linked)) if on]
            self.account_name.setText(user.display_name)
            self.account_detail.setText(f"{user.email} · signs in with {' and '.join(methods)}")
            self.account_avatar.setText(user.initials)
            self.password_btn.setText(f"{Icons.KEY}  " + ("Change Password…" if user.has_password
                                                           else "Set a Password…"))
        else:
            self.account_name.setText("Guest")
            self.account_detail.setText("You are using a guest session. Nothing is saved; sign "
                                        "in or create an account to keep your history and "
                                        "preferences.")
            self.account_avatar.setText("?")
        self.account_avatar.setProperty("guest", "false" if user else "true")
        self.account_avatar.style().unpolish(self.account_avatar)
        self.account_avatar.style().polish(self.account_avatar)
        for widget in (self.password_btn, self.sign_out_btn):
            widget.setVisible(user is not None)
        self.sign_in_btn.setVisible(user is None)

    def _change_password(self) -> None:
        if account_dialogs.change_password(self, self.state):
            self.state.notify.emit("Your password was changed.")

    def _load(self) -> None:
        self._load_account()
        tour = self.state.settings.tutorial
        self.tour_note.setText({"never": "The welcome tour is turned off; you can still replay it "
                                         "here.",
                                "done": "You have seen the welcome tour.",
                                "ask": "The welcome tour will be offered when you next start "
                                       "the app."}[tour])
        s = self.state.settings
        widgets = (self.dark_radio, self.light_radio, self.autosave, self.time_labels,
                   self.process_rows)
        for w in widgets:
            w.blockSignals(True)
        self.dark_radio.setChecked(s.theme == "dark")
        self.light_radio.setChecked(s.theme == "light")
        self.autosave.setChecked(s.autosave_history)
        self.time_labels.setChecked(s.show_time_labels)
        self.process_rows.setChecked(s.show_process_rows)
        for w in widgets:
            w.blockSignals(False)
        self.delete_history_btn.setEnabled(self.state.user is not None)
        history = self.state.history
        self.db_path_field.setText(str(history.db_path.resolve()) if history else "unavailable")
        self.count_label.setText(str(self.state.history_count()))
        self.settings_path_field.setText(str(self.state.settings_path or "not saved"))

    def _save_flags(self) -> None:
        s = self.state.settings
        s.autosave_history = self.autosave.isChecked()
        s.show_time_labels = self.time_labels.isChecked()
        s.show_process_rows = self.process_rows.isChecked()
        self.state.persist_settings()

    def _clear_history(self) -> None:
        if self.state.history_count() == 0:
            self.state.hint.emit("There are no saved simulations to delete.")
            return
        if confirm(self, "Delete my history", "Delete all of your saved simulations? Other "
                   "accounts are not affected. This cannot be undone.", ok_text="Delete All"):
            try:
                self.state.clear_history()
            except HistoryError as exc:
                show_error(self, "Delete history failed", exc)
                return
            self.state.notify.emit("History cleared.")

    def _reset_settings(self) -> None:
        if not confirm(self, "Reset settings", "Restore all preferences to their defaults?",
                       ok_text="Reset"):
            return
        defaults = AppSettings()
        theme_changed = defaults.theme != self.state.settings.theme
        for key, value in asdict(defaults).items():
            if key != "theme":
                setattr(self.state.settings, key, value)
        # Apply the defaults now (not only after a restart), so every page agrees.
        self.state.set_config(config_from_settings(defaults))
        self.state.starvation_changed.emit()
        self.state.set_algorithm(defaults.algorithm_key)
        self.state.persist_settings()
        if theme_changed:
            self.state.set_theme(defaults.theme)
        self._load()
        self.state.notify.emit("All settings were reset to their defaults.")

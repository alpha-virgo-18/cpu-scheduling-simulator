"""Dialogs for accounts: recovery code, change password, importing older runs.

All of them are in-app dialogs (gui/dialogs.py). The module-level functions are what the
rest of the GUI calls, so tests can replace them without opening real dialogs.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLineEdit, QWidget

from auth.validation import AccountError
from database.history import HistoryError
from gui.dialogs import NO_CANCEL, Choice, DialogCard, ask, run_dialog
from gui.theme import Icons
from gui.widgets import button, label


class RecoveryCodeCard(DialogCard):
    """Shows a one-time recovery code; Continue unlocks once the user confirms saving it."""

    def __init__(self, code: str, title: str):
        super().__init__(title,
                         "If you ever forget your password, this code lets you choose a new "
                         "one. It is shown only now and can be used once (you will then get a "
                         "new code). Keep it somewhere safe, for example in your notes or on "
                         "paper.", kind="info", glyph=Icons.KEY,
                         choices=[Choice("Continue", "continue", variant="primary")],
                         default="continue", cancel=NO_CANCEL, width=500)
        self.code_label = label(code, "code", selectable=True)
        self.code_label.setTextFormat(Qt.PlainText)
        self.code_label.setAlignment(Qt.AlignCenter)
        self.add(self.code_label)
        row = QHBoxLayout()
        self.copy_btn = button("Copy Code", self._copy, icon=Icons.COPY)
        self.copy_btn.setAutoDefault(False)
        row.addWidget(self.copy_btn)
        row.addStretch(1)
        self.add(row)
        self.saved = QCheckBox("I have saved my recovery code somewhere safe")
        self.add(self.saved)
        self.continue_btn = self.buttons["continue"]
        self.continue_btn.setEnabled(False)
        self.saved.toggled.connect(self.continue_btn.setEnabled)
        self.initial_focus = self.copy_btn

    def _copy(self) -> None:
        QGuiApplication.clipboard().setText(self.code_label.text())
        self.copy_btn.setText(f"{Icons.CHECK}  Copied")

    def choose(self, value: object) -> None:
        if self.saved.isChecked():
            super().choose(value)


def show_recovery_code(parent: QWidget | None, code: str,
                       title: str = "Save your recovery code") -> None:
    run_dialog(parent, RecoveryCodeCard(code, title))


class ChangePasswordCard(DialogCard):
    """Change (or, for Google-only accounts, set) the signed-in user's password."""

    def __init__(self, state):
        has_password = state.user is not None and state.user.has_password
        title = "Change Password" if has_password else "Set a Password"
        message = ("" if has_password else "Your account signs in with Google. A password "
                   "lets you also sign in with your e-mail address.")
        super().__init__(title, message, kind="info", glyph=Icons.LOCK,
                         choices=[Choice("Cancel", False),
                                  Choice("Save Password", True, variant="primary",
                                         icon=Icons.SAVE)],
                         default=True, cancel=False, width=440)
        self.state = state
        self.fields: dict[str, QLineEdit] = {}
        entries = ([("current", "Current password")] if has_password else []) + [
            ("password", "New password (at least 8 characters)"),
            ("confirm", "Confirm new password")]
        for key, text in entries:
            self.add(label(text, "field-label"))
            edit = QLineEdit()
            edit.setEchoMode(QLineEdit.Password)
            edit.setAccessibleName(text)
            self.add(edit)
            self.fields[key] = edit
        self.error = label("", "error", wrap=True)
        self.error.hide()
        self.add(self.error)
        self.initial_focus = next(iter(self.fields.values()))

    def choose(self, value: object) -> None:
        if value is True and not self._submit():
            return  # stay open and show what is wrong
        super().choose(value)

    def _submit(self) -> bool:
        current = self.fields["current"].text() if "current" in self.fields else ""
        try:
            self.state.change_password(current, self.fields["password"].text(),
                                       self.fields["confirm"].text())
        except AccountError as exc:
            self._show_error(exc.message, exc.field)
            return False
        except HistoryError as exc:
            self._show_error(str(exc), None)
            return False
        return True

    def _show_error(self, message: str, field: str | None) -> None:
        self.error.setText(message)
        self.error.show()
        for key, edit in self.fields.items():
            edit.setProperty("invalid", "true" if key == field else "false")
            edit.style().unpolish(edit)
            edit.style().polish(edit)
        target = self.fields.get(field or "")
        if target is not None:
            target.setFocus()
            target.selectAll()
        self.changed.emit()


def change_password(parent: QWidget | None, state) -> bool:
    """Run the change-password dialog; True when the password was changed."""
    return run_dialog(parent, ChangePasswordCard(state)) is True


def ask_import_legacy(parent: QWidget | None, count: int, backup_name: str | None) -> str:
    """Ask what to do with runs saved before accounts: "import", "later" or "never"."""
    runs = f"{count} simulation{'s were' if count != 1 else ' was'}"
    backup = (f"\n\nA backup copy of the old database was kept as {backup_name}."
              if backup_name else "")
    return ask(parent, "Simulations from before accounts",
               f"{runs} saved before accounts were added. Import them into your account?\n\n"
               "Imported runs become private to you. If you choose “Don't Import”, they stay "
               "hidden and are not offered again." + backup,
               [Choice("Don't Import", "never", variant="ghost", left=True),
                Choice("Not Now", "later"),
                Choice("Import", "import", variant="primary", icon=Icons.IMPORT)],
               default="import", cancel="later", kind="question", width=500)

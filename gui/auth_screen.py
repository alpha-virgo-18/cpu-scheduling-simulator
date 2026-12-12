"""Sign-in screen shown before the app: Sign In, Create Account and Reset Password.

All account logic lives in AppState / database.accounts; this module only collects
input and shows readable, field-specific errors.
"""
from __future__ import annotations

import webbrowser

from PySide6.QtCore import QSize, Qt, QThread, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QCheckBox, QFrame, QHBoxLayout, QLineEdit, QPushButton,
                               QScrollArea, QSizePolicy, QVBoxLayout, QWidget)

from auth.google_oauth import SETUP_GUIDE, GoogleSignInError, GoogleSignInFlow
from auth.validation import MIN_PASSWORD_LENGTH, AccountError
from database.accounts import GoogleLinkRequired
from database.history import HistoryError
from gui import account_dialogs
from gui.theme import GOOGLE_LOGO, Icons
from gui.widgets import LogoMark, button, field_icon, label

# Symbols at the start of the form fields, by field key.
FIELD_GLYPHS = {"email": Icons.MAIL, "name": Icons.CONTACT, "code": Icons.KEY}

CARD_WIDTH = 440


class AuthPanel(QFrame):
    """One card of the sign-in screen with labelled fields and an inline error line."""

    def __init__(self, title: str, subtitle: str):
        super().__init__()
        self.setObjectName("AuthCard")
        self.setFixedWidth(CARD_WIDTH)
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(32, 28, 32, 26)
        self.layout_.setSpacing(10)
        self.layout_.addWidget(label(title, "auth-title"))
        self.subtitle = label(subtitle, "muted", wrap=True)
        self.layout_.addWidget(self.subtitle)
        self.layout_.addSpacing(4)
        self.fields: dict[str, QLineEdit] = {}
        self.message = label("", "error", wrap=True)
        self.message.hide()
        self.on_submit = None

    def add_field(self, key: str, text: str, placeholder: str = "",
                  password: bool = False) -> QLineEdit:
        self.layout_.addWidget(label(text, "field-label"))
        edit = QLineEdit()
        edit.setPlaceholderText(placeholder)
        edit.setMinimumHeight(34)
        edit.setAccessibleName(text)
        glyph = FIELD_GLYPHS.get(key, Icons.LOCK if password else None)
        if glyph:
            field_icon(edit, glyph)
        edit.returnPressed.connect(lambda: self.on_submit and self.on_submit())
        if password:
            edit.setEchoMode(QLineEdit.Password)
            row = QHBoxLayout()
            row.setSpacing(6)
            row.addWidget(edit, 1)
            toggle = button("", icon=Icons.VIEW, tooltip="Show or hide the password",
                            checkable=True)
            toggle.setFocusPolicy(Qt.NoFocus)
            toggle.toggled.connect(lambda on, e=edit: e.setEchoMode(
                QLineEdit.Normal if on else QLineEdit.Password))
            row.addWidget(toggle)
            self.layout_.addLayout(row)
        else:
            self.layout_.addWidget(edit)
        self.fields[key] = edit
        return edit

    def add_message_line(self) -> None:
        self.layout_.addWidget(self.message)

    def show_error(self, message: str, field: str | None = None) -> None:
        self.message.setProperty("role", "error")
        self._show_message(message)
        for key, edit in self.fields.items():
            edit.setProperty("invalid", "true" if key == field else "false")
            edit.style().unpolish(edit)
            edit.style().polish(edit)
        if field in self.fields:
            self.fields[field].setFocus()

    def show_success(self, message: str) -> None:
        self.clear_errors()
        self.message.setProperty("role", "success")
        self._show_message(message)

    def _show_message(self, message: str) -> None:
        self.message.setText(message)
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
        self.message.show()

    def clear_errors(self) -> None:
        self.message.hide()
        for edit in self.fields.values():
            edit.setProperty("invalid", "false")
            edit.style().unpolish(edit)
            edit.style().polish(edit)


def _link(text: str, on_click) -> QWidget:
    return button(text, on_click, variant="link")


def _footer(text: str, link_text: str, on_click) -> QHBoxLayout:
    row = QHBoxLayout()
    row.addStretch(1)
    row.addWidget(label(text, "muted"))
    row.addWidget(_link(link_text, on_click))
    row.addStretch(1)
    return row


class GoogleWaitThread(QThread):
    """Waits for Google's redirect off the GUI thread, so the window stays responsive."""

    succeeded = Signal(object)  # GoogleProfile
    failed = Signal(object)  # GoogleSignInError

    def __init__(self, flow, parent=None):
        super().__init__(parent)
        self.flow = flow

    def run(self) -> None:
        try:
            profile = self.flow.wait()
        except GoogleSignInError as exc:
            self.failed.emit(exc)
        except Exception as exc:  # noqa: BLE001 - reported to the user, never swallowed
            self.failed.emit(GoogleSignInError(f"Google sign-in failed: {exc}"))
        else:
            self.succeeded.emit(profile)


def google_button(on_click) -> QPushButton:
    """“Continue with Google” button following Google's sign-in branding."""
    btn = QPushButton("Continue with Google")
    btn.setObjectName("GoogleButton")
    btn.setIcon(QIcon(GOOGLE_LOGO))
    btn.setIconSize(QSize(18, 18))
    btn.setMinimumHeight(38)
    btn.setCursor(Qt.PointingHandCursor)
    btn.clicked.connect(on_click)
    return btn


def _centered(widget: QWidget) -> QHBoxLayout:
    """Centre a fixed-width widget. (Adding a word-wrapped label with an alignment flag
    makes Qt ignore its height-for-width, which clips the second line.)"""
    row = QHBoxLayout()
    row.addStretch(1)
    row.addWidget(widget)
    row.addStretch(1)
    return row


def _or_divider() -> QHBoxLayout:
    row = QHBoxLayout()
    for side in (0, 1):
        line = QFrame()
        line.setObjectName("Divider")
        line.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        row.addWidget(line, 1)
        if side == 0:
            row.addWidget(label("or", "small"))
    return row


class AuthScreen(QWidget):
    """Full-window sign-in experience shown while nobody is signed in."""

    def __init__(self, state):
        super().__init__()
        self.state = state
        self.setObjectName("AuthScreen")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setObjectName("AuthScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        outer.addWidget(scroll)
        body = QWidget()
        body.setObjectName("AuthBody")
        scroll.setWidget(body)
        column = QVBoxLayout(body)
        column.setContentsMargins(24, 24, 24, 24)
        column.setSpacing(18)
        column.addStretch(1)
        column.addLayout(self._brand())

        self.unavailable = label("", "warning-banner", wrap=True)
        self.unavailable.setFixedWidth(CARD_WIDTH)
        self.unavailable.hide()
        column.addLayout(_centered(self.unavailable))

        self.flow_factory = GoogleSignInFlow  # tests replace this with a fake flow
        self._google_flow = None
        self._google_worker: GoogleWaitThread | None = None
        self._google_url = ""
        self._google_return = "sign_in"
        self._google_remember = False
        self._pending_profile = None
        self.sign_in_panel = self._build_sign_in()
        self.sign_up_panel = self._build_sign_up()
        self.forgot_panel = self._build_forgot()
        self.google_panel = self._build_google_wait()
        self.link_panel = self._build_link()
        self.panels = {"sign_in": self.sign_in_panel, "sign_up": self.sign_up_panel,
                       "forgot": self.forgot_panel, "google": self.google_panel,
                       "link": self.link_panel}
        for panel in self.panels.values():
            column.addLayout(_centered(panel))  # keeps wrapped text at its full height
        note = label("Accounts are stored only on this computer, in cpu_scheduler.db. "
                     "Passwords are saved as secure hashes, never as plain text.", "small",
                     wrap=True)
        note.setAlignment(Qt.AlignCenter)
        note.setFixedWidth(CARD_WIDTH)
        column.addLayout(_centered(note))
        column.addStretch(1)
        self.reset()

    # ------------------------------------------------------------------ layout
    def _brand(self) -> QVBoxLayout:
        brand = QVBoxLayout()
        brand.setSpacing(6)
        self.logo = LogoMark(72)
        brand.addWidget(self.logo, 0, Qt.AlignHCenter)
        title = label("CPU Scheduling Simulator", "brand-title")
        title.setAlignment(Qt.AlignCenter)
        brand.addWidget(title)
        subtitle = label("Visualize, compare and learn CPU scheduling algorithms", "muted")
        subtitle.setAlignment(Qt.AlignCenter)
        brand.addWidget(subtitle)
        return brand

    def _build_sign_in(self) -> AuthPanel:
        panel = AuthPanel("Sign in", "Welcome back. Sign in to see your saved simulations.")
        panel.add_field("email", "E-mail", "name@example.com")
        panel.add_field("password", "Password", "Your password", password=True)
        row = QHBoxLayout()
        self.remember_sign_in = QCheckBox("Remember me on this computer")
        row.addWidget(self.remember_sign_in)
        row.addStretch(1)
        row.addWidget(_link("Forgot password?", lambda: self.show_panel("forgot")))
        panel.layout_.addLayout(row)
        panel.add_message_line()
        panel.on_submit = self._sign_in
        self.sign_in_btn = button("Sign In", self._sign_in, variant="primary")
        self.sign_in_btn.setMinimumHeight(38)
        panel.layout_.addWidget(self.sign_in_btn)
        panel.layout_.addLayout(_or_divider())
        self.google_btn = google_button(lambda: self._start_google("sign_in"))
        panel.layout_.addWidget(self.google_btn)
        self.google_note = label(f"Google sign-in is not set up on this computer (see "
                                 f"{SETUP_GUIDE}).", "small", wrap=True)
        self.google_note.setAlignment(Qt.AlignCenter)
        panel.layout_.addWidget(self.google_note)
        self.guest_btn = button("Continue as Guest", self._guest, icon=Icons.CONTACT)
        self.guest_btn.setMinimumHeight(36)
        panel.layout_.addWidget(self.guest_btn)
        guest_note = label("Guests can use every feature, but simulations are not saved.",
                           "small", wrap=True)
        guest_note.setAlignment(Qt.AlignCenter)
        panel.layout_.addWidget(guest_note)
        panel.layout_.addSpacing(4)
        panel.layout_.addLayout(_footer("New here?", "Create an account",
                                        lambda: self.show_panel("sign_up")))
        return panel

    def _build_sign_up(self) -> AuthPanel:
        panel = AuthPanel("Create your account", "Your simulations are saved privately to "
                                                 "your account on this computer.")
        panel.add_field("name", "Name", "e.g. Ayesha Khan")
        panel.add_field("email", "E-mail", "name@example.com")
        panel.add_field("password", "Password", f"At least {MIN_PASSWORD_LENGTH} characters",
                        password=True)
        panel.add_field("confirm", "Confirm password", "Type the password again",
                        password=True)
        self.remember_sign_up = QCheckBox("Remember me on this computer")
        panel.layout_.addWidget(self.remember_sign_up)
        panel.add_message_line()
        panel.on_submit = self._sign_up
        create = button("Create Account", self._sign_up, variant="primary", icon=Icons.ADD_USER)
        create.setMinimumHeight(38)
        panel.layout_.addWidget(create)
        panel.layout_.addLayout(_or_divider())
        self.google_signup_btn = google_button(lambda: self._start_google("sign_up"))
        panel.layout_.addWidget(self.google_signup_btn)
        panel.layout_.addSpacing(4)
        panel.layout_.addLayout(_footer("Already have an account?", "Sign in",
                                        lambda: self.show_panel("sign_in")))
        return panel

    def _build_forgot(self) -> AuthPanel:
        panel = AuthPanel("Reset your password",
                          "Enter the recovery code you saved when you created your account. "
                          "You will receive a new recovery code afterwards.")
        panel.add_field("email", "E-mail", "name@example.com")
        panel.add_field("code", "Recovery code", "XXXXX-XXXXX-XXXXX-XXXXX")
        panel.add_field("password", "New password", f"At least {MIN_PASSWORD_LENGTH} characters",
                        password=True)
        panel.add_field("confirm", "Confirm new password", "Type the password again",
                        password=True)
        panel.add_message_line()
        panel.on_submit = self._reset_password
        reset = button("Reset Password", self._reset_password, variant="primary",
                       icon=Icons.KEY)
        reset.setMinimumHeight(38)
        panel.layout_.addWidget(reset)
        panel.layout_.addWidget(label("Without the recovery code a password cannot be "
                                      "recovered, because it is never stored. Accounts that "
                                      "use Google sign-in have no password to reset.", "small",
                                      wrap=True))
        panel.layout_.addLayout(_footer("Remembered it?", "Back to sign in",
                                        lambda: self.show_panel("sign_in")))
        return panel

    def _build_google_wait(self) -> AuthPanel:
        panel = AuthPanel("Continue in your browser",
                          "Google's sign-in page has opened in your web browser. Sign in there, "
                          "then come back to this window.")
        status = label("Waiting for Google…", "muted")
        panel.layout_.addWidget(status)
        panel.add_message_line()
        row = QHBoxLayout()
        row.addWidget(_link("Open the page again", self._reopen_google_page))
        row.addStretch(1)
        row.addWidget(button("Cancel", self.cancel_google, icon=Icons.CLOSE))
        panel.layout_.addLayout(row)
        panel.layout_.addWidget(label("The app never sees your Google password. It receives your "
                                      "name, e-mail address and profile picture only.", "small",
                                      wrap=True))
        return panel

    def _build_link(self) -> AuthPanel:
        panel = AuthPanel("Link your Google account", "")
        panel.add_field("password", "Password of your existing account", "Your password",
                        password=True)
        panel.add_message_line()
        panel.on_submit = self._link_google
        link = button("Link and Sign In", self._link_google, variant="primary", icon=Icons.LOCK)
        link.setMinimumHeight(38)
        panel.layout_.addWidget(link)
        panel.layout_.addLayout(_footer("Not you?", "Back to sign in",
                                        lambda: self.show_panel("sign_in")))
        return panel

    # ------------------------------------------------------------------ state
    def show_panel(self, name: str) -> None:
        for key, panel in self.panels.items():
            panel.setVisible(key == name)
            panel.clear_errors()
        email = self.panels["sign_in"].fields["email"].text()
        if name != "sign_in" and email and "email" in self.panels[name].fields:
            self.panels[name].fields["email"].setText(email)
        if self.panels[name].fields:
            next(iter(self.panels[name].fields.values())).setFocus()

    def reset(self) -> None:
        """Fresh screen: passwords cleared, Sign In panel shown."""
        for panel in self.panels.values():
            for key, edit in panel.fields.items():
                if key in ("password", "confirm", "code"):
                    edit.clear()
        available = self.state.accounts is not None
        self.unavailable.setText("Accounts are unavailable because the database could not be "
                                 "opened. You can still use the simulator as a guest.")
        self.unavailable.setVisible(not available)
        for panel in self.panels.values():
            for edit in panel.fields.values():
                edit.setEnabled(available)
        self.sign_in_btn.setEnabled(available)
        configured = self.state.google_configured
        for btn in (self.google_btn, self.google_signup_btn):
            btn.setEnabled(configured)
            btn.setToolTip("" if configured else
                           f"Google sign-in is not set up on this computer (see {SETUP_GUIDE}).")
        self.google_note.setVisible(available and not configured)
        self.cancel_google()
        self._pending_profile = None
        self.show_panel("sign_in")

    # ------------------------------------------------------------------ actions
    def _values(self, panel: AuthPanel) -> dict[str, str]:
        return {key: edit.text() for key, edit in panel.fields.items()}

    def _sign_in(self) -> None:
        panel = self.sign_in_panel
        values = self._values(panel)
        try:
            self.state.sign_in(values["email"], values["password"],
                               remember=self.remember_sign_in.isChecked())
        except AccountError as exc:
            panel.show_error(exc.message, exc.field)
            if exc.field is None or exc.field == "password":
                panel.fields["password"].clear()
            return
        except HistoryError as exc:
            panel.show_error(str(exc))
            return
        panel.fields["password"].clear()

    def _sign_up(self) -> None:
        panel = self.sign_up_panel
        values = self._values(panel)
        try:
            _user, code = self.state.sign_up(values["name"], values["email"],
                                             values["password"], values["confirm"],
                                             remember=self.remember_sign_up.isChecked())
        except AccountError as exc:
            panel.show_error(exc.message, exc.field)
            return
        except HistoryError as exc:
            panel.show_error(str(exc))
            return
        for key in ("password", "confirm"):
            panel.fields[key].clear()
        account_dialogs.show_recovery_code(self.window(), code)

    def _reset_password(self) -> None:
        panel = self.forgot_panel
        values = self._values(panel)
        try:
            new_code = self.state.reset_password(values["email"], values["code"],
                                                 values["password"], values["confirm"])
        except AccountError as exc:
            panel.show_error(exc.message, exc.field)
            return
        except HistoryError as exc:
            panel.show_error(str(exc))
            return
        account_dialogs.show_recovery_code(self.window(), new_code,
                                           "Your new recovery code")
        email = values["email"]
        self.show_panel("sign_in")
        self.sign_in_panel.fields["email"].setText(email)
        self.sign_in_panel.show_success("Password changed. Sign in with your new password.")
        self.sign_in_panel.fields["password"].setFocus()

    def _guest(self) -> None:
        self.state.continue_as_guest()

    # ------------------------------------------------------------------ Google
    def _start_google(self, source: str) -> None:
        panel = self.panels[source]
        try:
            config = self.state.google_config()
            flow = self.flow_factory(config)
            self._google_url = flow.start()  # opens the system browser
        except GoogleSignInError as exc:
            panel.show_error(exc.message)
            return
        self._google_flow = flow
        self._google_return = source
        remember = self.remember_sign_in if source == "sign_in" else self.remember_sign_up
        self._google_remember = remember.isChecked()
        self.show_panel("google")
        worker = GoogleWaitThread(flow, self)
        worker.succeeded.connect(self._google_succeeded)
        worker.failed.connect(self._google_failed)
        worker.finished.connect(worker.deleteLater)
        self._google_worker = worker
        worker.start()

    def _reopen_google_page(self) -> None:
        if self._google_url:
            webbrowser.open(self._google_url)

    def cancel_google(self) -> None:
        """Stop waiting for Google (also used when the window closes)."""
        if self._google_flow is not None:
            self._google_flow.cancel()
        worker = self._google_worker
        if worker is not None:
            try:
                worker.wait(3000)
            except RuntimeError:  # already deleted after finishing
                pass
        self._google_worker = None

    def _google_failed(self, exc: GoogleSignInError) -> None:
        self._google_flow = None
        self._google_worker = None
        self.show_panel(self._google_return)
        self.panels[self._google_return].show_error(exc.message)

    def _google_succeeded(self, profile) -> None:
        self._google_flow = None
        self._google_worker = None
        try:
            self.state.sign_in_with_google(profile, remember=self._google_remember)
        except GoogleLinkRequired as exc:
            self._pending_profile = profile
            self.link_panel.subtitle.setText(
                f"An account for {exc.email} already exists on this computer. Enter its "
                "password once to link Google sign-in to it. After that, “Continue with "
                "Google” signs you straight in.")
            self.show_panel("link")
        except (AccountError, HistoryError) as exc:
            self.show_panel(self._google_return)
            self.panels[self._google_return].show_error(str(exc))

    def _link_google(self) -> None:
        profile = self._pending_profile
        if profile is None:
            self.show_panel("sign_in")
            return
        panel = self.link_panel
        try:
            self.state.link_google(profile.email, panel.fields["password"].text(), profile,
                                   remember=self._google_remember)
        except AccountError as exc:
            panel.show_error(exc.message, exc.field)
            panel.fields["password"].clear()
            return
        except HistoryError as exc:
            panel.show_error(str(exc))
            return
        self._pending_profile = None
        panel.fields["password"].clear()

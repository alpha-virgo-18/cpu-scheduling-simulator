"""Main window: the sign-in screen, or the app (sidebar navigation + stacked pages).

Pages are created (and their modules imported) the first time they are opened, so the
sign-in screen appears quickly and theme changes only re-style pages that exist.
"""
from __future__ import annotations

import importlib
from collections.abc import Mapping

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel,
                               QMainWindow, QPushButton, QScrollArea, QStackedWidget,
                               QVBoxLayout, QWidget)

from database.history import HistoryError
from gui import account_dialogs, tutorial, window_chrome
from gui.app_state import SIGNED_OUT, AppState
from gui.auth_screen import AuthScreen
from gui.theme import Icons, build_stylesheet, palette, set_chart_theme_name
from gui.widgets import (AppButton, BasePage, ElidedLabel, LogoMark, Toast, button, confirm,
                         show_error)

APP_TITLE = "CPU Scheduling Simulator"

# (section, key, title, glyph, "module:PageClass")
NAVIGATION = [
    ("WORKSPACE", "dashboard", "Dashboard", Icons.DASHBOARD, "gui.dashboard:DashboardPage"),
    ("WORKSPACE", "processes", "Process Manager", Icons.PROCESSES, "gui.process_page:ProcessPage"),
    ("WORKSPACE", "algorithms", "Scheduling Algorithms", Icons.ALGORITHMS,
     "gui.algorithm_page:AlgorithmPage"),
    ("WORKSPACE", "simulation", "Simulation", Icons.SIMULATION,
     "gui.simulation_page:SimulationPage"),
    ("ANALYSIS", "analysis", "Performance Analysis", Icons.ANALYSIS,
     "gui.analysis_page:AnalysisPage"),
    ("ANALYSIS", "battle", "Algorithm Battle", Icons.BATTLE, "gui.battle_page:BattlePage"),
    ("ANALYSIS", "history", "Simulation History", Icons.HISTORY, "gui.history_page:HistoryPage"),
    ("APPLICATION", "settings", "Settings", Icons.SETTINGS, "gui.settings_page:SettingsPage"),
    ("APPLICATION", "about", "About", Icons.ABOUT, "gui.about_page:AboutPage"),
]


class LazyPages(Mapping):
    """``window.pages[key]`` creates the page on first access; iteration lists every key."""

    def __init__(self, factory):
        self._factory = factory
        self._keys = [entry[1] for entry in NAVIGATION]
        self._created: dict[str, BasePage] = {}

    def __getitem__(self, key: str) -> BasePage:
        if key not in self._keys:
            raise KeyError(key)
        if key not in self._created:
            self._created[key] = self._factory(key)
        return self._created[key]

    def __iter__(self):
        return iter(self._keys)

    def __len__(self) -> int:
        return len(self._keys)

    def created(self) -> dict[str, BasePage]:
        return dict(self._created)


class MainWindow(QMainWindow):
    def __init__(self, state: AppState):
        super().__init__()
        self.state = state
        self.setWindowTitle(APP_TITLE)
        # Fits 1366 x 768 laptops (also at 125 % scaling); pages scroll vertically.
        self.setMinimumSize(960, 560)
        self.resize(1440, 900)

        central = QWidget()
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        self.root_stack = QStackedWidget()
        central_layout.addWidget(self.root_stack)
        self.setCentralWidget(central)

        self.auth = AuthScreen(state)
        self.shell = QWidget()
        self.shell.setObjectName("AppRoot")
        layout = QHBoxLayout(self.shell)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.root_stack.addWidget(self.auth)
        self.root_stack.addWidget(self.shell)

        self.stack = QStackedWidget()
        self.pages = LazyPages(self._create_page)
        self.nav_buttons: dict[str, QPushButton] = {}
        layout.addWidget(self._build_sidebar())
        layout.addWidget(self.stack, 1)

        self.toast = Toast(central)
        # Prompts shown right after entering the app (importing older runs, the tour). The
        # timer is owned by the window so it never fires after the window is gone.
        self._welcome_timer = QTimer(self)
        self._welcome_timer.setSingleShot(True)
        self._welcome_timer.setInterval(0)
        self._welcome_timer.timeout.connect(self._welcome_prompts)
        self.tour: tutorial.TourOverlay | None = None
        self._tour_offered: set[str] = set()  # who was asked during this launch
        state.navigate_requested.connect(self.navigate)
        state.notify.connect(self._notice_done)
        state.hint.connect(self._notice_hint)
        state.warn.connect(self._notice_problem)
        state.theme_changed.connect(self.apply_theme)
        state.user_changed.connect(self._on_user_changed)
        # Windows resets title bars when its own light/dark setting changes: re-apply ours.
        self._title_bar_timer = QTimer(self)
        self._title_bar_timer.setSingleShot(True)
        self._title_bar_timer.setInterval(0)
        self._title_bar_timer.timeout.connect(self._apply_title_bar)
        QGuiApplication.styleHints().colorSchemeChanged.connect(self._title_bar_timer.start)
        self.apply_theme(state.settings.theme)
        self._on_user_changed()

    # ------------------------------------------------------------------ sidebar
    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(236)
        outer = QVBoxLayout(sidebar)
        outer.setContentsMargins(0, 0, 0, 14)
        outer.setSpacing(2)
        # Brand + navigation scroll on short screens; account, theme and footer stay pinned.
        nav_area = QWidget()
        nav_area.setObjectName("SidebarNav")
        col = QVBoxLayout(nav_area)
        col.setContentsMargins(14, 18, 14, 6)
        col.setSpacing(2)
        nav_scroll = QScrollArea()
        nav_scroll.setObjectName("SidebarScroll")
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.NoFrame)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        nav_scroll.setWidget(nav_area)
        outer.addWidget(nav_scroll, 1)
        pinned = QVBoxLayout()
        pinned.setContentsMargins(14, 6, 14, 0)
        pinned.setSpacing(2)
        outer.addLayout(pinned)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        logo = LogoMark(40)
        self.logo = logo
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel("CPU Scheduler")
        title.setObjectName("AppTitle")
        subtitle = QLabel("Process Scheduling Simulator")
        subtitle.setObjectName("AppSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        brand.addWidget(logo)
        brand.addLayout(titles, 1)
        col.addLayout(brand)
        col.addSpacing(14)

        group = QButtonGroup(self)
        group.setExclusive(True)
        current_section = None
        for section, key, title_text, glyph, _page in NAVIGATION:
            if section != current_section:
                current_section = section
                heading = QLabel(section)
                heading.setObjectName("NavSection")
                col.addWidget(heading)
            btn = AppButton()
            btn.setText(f"{glyph}   {title_text}")  # accessible name: the title only
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self.navigate(k))
            group.addButton(btn)
            self.nav_buttons[key] = btn
            col.addWidget(btn)
        col.addStretch(1)

        pinned.addWidget(self._build_account_box())
        pinned.addSpacing(6)
        self.manual_button = AppButton()
        self.manual_button.setText(f"{Icons.BOOK}   User Manual")
        self.manual_button.setObjectName("NavButton")
        self.manual_button.setCursor(Qt.PointingHandCursor)
        self.manual_button.setToolTip("Open the user manual (PDF)")
        self.manual_button.clicked.connect(self.open_manual)
        pinned.addWidget(self.manual_button)
        self.theme_button = AppButton()
        self.theme_button.setObjectName("NavButton")
        self.theme_button.setCursor(Qt.PointingHandCursor)
        self.theme_button.clicked.connect(self._toggle_theme)
        pinned.addWidget(self.theme_button)
        footer = QLabel("Educational simulation —\nnot the real Windows scheduler")
        footer.setObjectName("AppSubtitle")
        footer.setContentsMargins(12, 6, 0, 0)
        pinned.addWidget(footer)
        return sidebar

    def _build_account_box(self) -> QFrame:
        box = QFrame()
        box.setObjectName("AccountBox")
        row = QHBoxLayout(box)
        row.setContentsMargins(10, 8, 6, 8)
        row.setSpacing(9)
        self.avatar = QLabel("?")
        self.avatar.setObjectName("Avatar")
        self.avatar.setFixedSize(34, 34)
        self.avatar.setAlignment(Qt.AlignCenter)
        row.addWidget(self.avatar)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.account_name = ElidedLabel()
        self.account_name.setObjectName("AccountName")
        self.account_email = ElidedLabel()
        self.account_email.setObjectName("AccountEmail")
        names.addWidget(self.account_name)
        names.addWidget(self.account_email)
        row.addLayout(names, 1)
        self.sign_out_btn = button("", self.sign_out, icon=Icons.SIGN_OUT, tooltip="Sign out")
        self.sign_in_btn = button("Sign In", self.sign_out, variant="ghost", icon=Icons.CONTACT,
                                  tooltip="Sign in or create an account to save your work")
        row.addWidget(self.sign_out_btn)
        row.addWidget(self.sign_in_btn)
        return box

    def _update_account_box(self) -> None:
        user = self.state.user
        if user is not None:
            name, detail, avatar = user.display_name, user.email, user.initials
        else:
            name, detail, avatar = "Guest", "Work is not saved", "?"
        self.account_name.setText(name)
        self.account_email.setText(detail)
        self.avatar.setText(avatar)
        self.avatar.setProperty("guest", "false" if user else "true")
        self.avatar.style().unpolish(self.avatar)
        self.avatar.style().polish(self.avatar)
        self.sign_out_btn.setVisible(user is not None)
        self.sign_in_btn.setVisible(user is None)

    # ------------------------------------------------------------------ accounts
    def _on_user_changed(self) -> None:
        if self.tour is not None:  # a different person: the old tour no longer applies
            self.tour.dismiss()
            self.tour = None
        if self.state.mode == SIGNED_OUT:
            self.auth.reset()
            self.root_stack.setCurrentWidget(self.auth)
            self.setWindowTitle(f"{APP_TITLE} — Sign in")
            return
        self._update_account_box()
        self.root_stack.setCurrentWidget(self.shell)
        user = self.state.user
        self.setWindowTitle(f"{APP_TITLE} — {user.display_name if user else 'Guest'}")
        QApplication.setOverrideCursor(Qt.WaitCursor)  # first page loads the chart library
        try:
            self.navigate("dashboard")
        finally:
            QApplication.restoreOverrideCursor()
        self._welcome_timer.start()

    def _welcome_prompts(self) -> None:
        if self.state.user is not None:
            self.offer_legacy_import()
        self.offer_tour()

    # ------------------------------------------------------------------ tour
    def offer_tour(self) -> None:
        """Ask once per person per launch while their preference is "ask"."""
        if self.state.mode == SIGNED_OUT or self.state.settings.tutorial != "ask":
            return
        who = f"user:{self.state.user.id}" if self.state.user else "guest"
        if who in self._tour_offered:
            return
        self._tour_offered.add(who)
        name = self.state.user.first_name if self.state.user else None
        choice = tutorial.ask_take_tour(self, name)
        if choice == "start":
            self.start_tour()
        elif choice == "never":
            self.state.set_tutorial_preference("never")

    def start_tour(self) -> None:
        if self.tour is not None or self.state.mode == SIGNED_OUT:
            return
        self.tour = tutorial.TourOverlay(self, tutorial.build_steps(self))
        self.tour.finished.connect(self._tour_finished)
        self.tour.start()

    def open_manual(self) -> bool:
        """Open docs/User_Manual.pdf in the system's PDF viewer."""
        path = self.state.manual_path
        if path is None or not path.exists():
            show_error(self, "User manual", "The user manual was not found. Rebuild it with:\n"
                       "venv\\Scripts\\python.exe docs\\build_manual.py")
            return False
        if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
            show_error(self, "User manual", f"No program for PDF files was found. Open the "
                                            f"manual yourself:\n{path}")
            return False
        return True

    def _tour_finished(self, _how: str) -> None:
        self.tour = None
        if self.state.settings.tutorial == "ask":
            self.state.set_tutorial_preference("done")

    def offer_legacy_import(self) -> None:
        """Offer runs saved before accounts existed to the signed-in user (once decided)."""
        count = self.state.legacy_runs_to_offer()
        if not count:
            return
        backup = self.state.history.pre_accounts_backup() if self.state.history else None
        choice = account_dialogs.ask_import_legacy(self, count, backup)
        try:
            if choice == "import":
                moved = self.state.import_legacy_runs()
                self.state.notify.emit(f"Imported {moved} earlier simulation(s) into your history.")
            elif choice == "never":
                self.state.decline_legacy_runs()
        except HistoryError as exc:
            self.state.warn.emit(str(exc))

    def sign_out(self) -> None:
        """Sign out (users) or leave the guest session; unsaved work is confirmed first."""
        has_work = bool(self.state.processes or self.state.current_result)
        if self.state.user is None:
            if has_work and not confirm(self, "Leave guest session",
                                        "Guest work is not saved and will be cleared. "
                                        "Continue to the sign-in screen?", ok_text="Continue",
                                        danger=False):
                return
        elif has_work and not confirm(self, "Sign out",
                                      f"Sign out of {self.state.user.display_name}? The current "
                                      "workload will be cleared (saved runs stay in your "
                                      "history).", ok_text="Sign Out", danger=False):
            return
        self.state.sign_out()

    def closeEvent(self, event):  # noqa: N802 (Qt naming)
        self.auth.cancel_google()  # stop a pending browser sign-in and its loopback listener
        super().closeEvent(event)

    # Notices: done (check mark), hint (info symbol), problem (warning symbol).
    def _notice_done(self, text: str) -> None:
        self.toast.show_message(text, kind="success")

    def _notice_hint(self, text: str) -> None:
        self.toast.show_message(text, kind="info")

    def _notice_problem(self, text: str) -> None:
        self.toast.show_message(text, kind="warning")

    def showEvent(self, event):  # noqa: N802 (Qt naming)
        super().showEvent(event)
        self._apply_title_bar()

    def _apply_title_bar(self) -> None:
        if self.isVisible():
            window_chrome.set_dark_title_bar(self, self.state.settings.theme == "dark")

    # ------------------------------------------------------------------ actions
    def _create_page(self, key: str) -> BasePage:
        target = next(entry[4] for entry in NAVIGATION if entry[1] == key)
        module_name, class_name = target.split(":")
        page = getattr(importlib.import_module(module_name), class_name)(self.state)
        page.page_key = key
        self.stack.addWidget(page)
        return page

    def navigate(self, key: str) -> None:
        if key not in self.pages:
            return
        page = self.pages[key]
        self.nav_buttons[key].setChecked(True)
        self.stack.setCurrentWidget(page)
        page.on_page_shown()

    def current_page_key(self) -> str:
        page = self.stack.currentWidget()
        return page.page_key if page is not None else ""

    def _toggle_theme(self) -> None:
        self.state.set_theme("light" if self.state.settings.theme == "dark" else "dark")

    def apply_theme(self, name: str) -> None:
        set_chart_theme_name(name)
        app = QApplication.instance()
        sheet = build_stylesheet(palette(name))
        if app.styleSheet() != sheet:  # re-styling every widget takes a moment; skip if same
            QApplication.setOverrideCursor(Qt.WaitCursor)
            try:
                app.setStyleSheet(sheet)
            finally:
                QApplication.restoreOverrideCursor()
        if name == "dark":
            self.theme_button.setText(f"{Icons.SUN}   Light mode")
        else:
            self.theme_button.setText(f"{Icons.MOON}   Dark mode")
        self._apply_title_bar()
        for page in self.pages.created().values():
            page.apply_theme(name)

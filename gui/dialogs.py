"""In-app dialogs: confirmations, messages and small forms drawn inside the app window.

A dialog is a card on a dimmed layer that covers the whole window, so nothing behind it
can be clicked. ``run_dialog`` waits for the answer (it runs a local event loop, as
``QDialog.exec`` does), so callers read like ordinary functions::

    if confirm(self, "Delete processes", "Delete P1?"):
        ...

Keyboard: Esc cancels, Enter presses the focused button or else the default button, and
Tab / Shift+Tab stay inside the dialog. Before the main window is on screen (a damaged
database at start-up, a crash report) the same card is shown in a small themed window of
its own.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import shiboken6
from PySide6.QtCore import QEvent, QEventLoop, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter
from PySide6.QtWidgets import (QDialog, QFrame, QGraphicsDropShadowEffect, QHBoxLayout,
                               QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from gui import window_chrome
from gui.theme import ICON_FALLBACK_FONT, ICON_FONT, Icons, current_theme_name, palette
from gui.widgets import button, label

NO_CANCEL = object()  # Esc and closing the window do nothing: the user must choose a button
APP_NAME = "CPU Scheduling Simulator"

# kind -> (palette colour, filled shape, symbol on top, symbol colour or None for white)
KINDS = {
    "info": ("accent", Icons.SHAPE_CIRCLE, Icons.MARK_EXCLAMATION, None),  # drawn upside down
    "question": ("accent", Icons.SHAPE_CIRCLE, Icons.MARK_QUESTION, None),
    "success": ("success", Icons.SHAPE_CIRCLE, Icons.MARK_CHECK, None),
    "warning": ("warning", Icons.SHAPE_TRIANGLE, Icons.MARK_EXCLAMATION, "#1b1b1b"),
    "danger": ("danger", Icons.SHAPE_CIRCLE, Icons.MARK_EXCLAMATION, None),
    "error": ("danger", Icons.SHAPE_CIRCLE, Icons.MARK_CROSS, None),
}


@dataclass
class Choice:
    """One button of a dialog. ``value`` is what the dialog returns when it is pressed."""
    text: str
    value: object
    variant: str | None = None  # "primary", "danger", "ghost" or None
    icon: str | None = None
    left: bool = False  # placed at the left edge (secondary choices such as "Don't Show Again")
    closes: bool = True  # False: run ``action`` and keep the dialog open
    action: Callable[[], None] | None = None


class DialogIcon(QWidget):
    """A layered message icon: a filled circle/triangle with a symbol, in the kind's colour."""

    SIZE = 40

    def __init__(self, kind: str, glyph: str | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self.kind = kind if kind in KINDS else "info"
        self.glyph = glyph  # custom symbol (e.g. a key) on a circle instead of the kind's mark
        self.setFixedSize(self.SIZE, self.SIZE)

    def paintEvent(self, _event):  # noqa: N802 (Qt naming)
        tone_name, shape, mark, ink = KINDS[self.kind]
        tone = QColor(getattr(palette(current_theme_name()), tone_name))
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        font = QFont()
        font.setFamilies([ICON_FONT, ICON_FALLBACK_FONT])
        font.setPixelSize(self.SIZE)
        painter.setFont(font)
        rect = QRectF(self.rect())
        if self.glyph:
            shape, mark, ink = Icons.SHAPE_CIRCLE, None, None
        painter.setPen(tone)
        painter.drawText(rect, Qt.AlignCenter, shape)
        painter.setPen(QColor(ink or "#ffffff"))
        if self.glyph:  # a regular icon glyph, smaller, centred on the circle
            font.setPixelSize(int(self.SIZE * 0.5))
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignCenter, self.glyph)
        elif self.kind == "info":  # Fluent's "info" is the exclamation mark turned over
            painter.translate(rect.center())
            painter.rotate(180)
            painter.drawText(rect.translated(-rect.center()), Qt.AlignCenter, mark)
        else:
            painter.drawText(rect, Qt.AlignCenter, mark)


class DialogCard(QFrame):
    """The dialog itself: icon, title, message or form content, and buttons."""

    finished = Signal()
    changed = Signal()  # content changed size (an error appeared, details shown, ...)

    def __init__(self, title: str, message: str = "", kind: str = "info",
                 choices: list[Choice] | tuple[Choice, ...] = (), default: object = None,
                 cancel: object = None, width: int = 460, details: str | None = None,
                 glyph: str | None = None):
        super().__init__()
        self.setObjectName("DialogCard")
        self.title = title
        self.default_value = default
        self.cancel_value = cancel
        self.preferred_width = width
        self.result: object = None if cancel is NO_CANCEL else cancel
        self.is_finished = False
        self.initial_focus: QWidget | None = None
        self.setAccessibleName(title)
        if message:
            self.setAccessibleDescription(message)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(16)
        header = QHBoxLayout()
        header.setSpacing(14)
        self.icon = DialogIcon(kind, glyph) if kind else None
        if self.icon is not None:
            header.addWidget(self.icon, 0, Qt.AlignTop)
        self.title_label = label(title, "dialog-title", wrap=True)
        self.title_label.setTextFormat(Qt.PlainText)
        self.title_label.setMinimumHeight(DialogIcon.SIZE)
        header.addWidget(self.title_label, 1)
        layout.addLayout(header)
        self._header = header

        body_widget = QWidget()
        body_widget.setObjectName("DialogBody")
        self.body = QVBoxLayout(body_widget)
        self.body.setContentsMargins(0, 0, 0, 0)
        self.body.setSpacing(10)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("DialogScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setWidget(body_widget)
        layout.addWidget(self.scroll)

        self.message_label = None
        if message:
            self.message_label = label(message, "dialog-text", wrap=True, selectable=True)
            self.message_label.setTextFormat(Qt.PlainText)  # user text is never markup
            self.body.addWidget(self.message_label)
        self.details_box = None
        if details:
            self.details_btn = button("Show Details", self._toggle_details, variant="link")
            self.details_box = QPlainTextEdit(details)
            self.details_box.setReadOnly(True)
            self.details_box.setMinimumHeight(170)
            self.details_box.hide()
            row = QHBoxLayout()
            row.addWidget(self.details_btn)
            row.addStretch(1)
            self.body.addLayout(row)
            self.body.addWidget(self.details_box)

        self.buttons: dict[object, QPushButton] = {}
        self._choices: dict[object, Choice] = {}
        self._button_row = QHBoxLayout()
        self._button_row.setSpacing(8)
        for choice in [c for c in choices if c.left]:
            self._button_row.addWidget(self._make_button(choice))
        self._button_row.addStretch(1)
        for choice in [c for c in choices if not c.left]:
            self._button_row.addWidget(self._make_button(choice))
        layout.addLayout(self._button_row)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(48)
        shadow.setOffset(0, 14)
        shadow.setColor(QColor(0, 0, 0, 120))
        self.setGraphicsEffect(shadow)

    # ------------------------------------------------------------------ building
    def _make_button(self, choice: Choice) -> QPushButton:
        btn = button(choice.text, lambda _c=False, v=choice.value: self.choose(v),
                     variant=choice.variant, icon=choice.icon)
        btn.setAutoDefault(False)  # Enter is handled by the card (focused or default button)
        self.buttons[choice.value] = btn
        self._choices[choice.value] = choice
        return btn

    def add(self, item) -> None:
        """Add a widget or layout below the message (form fields, a table, ...)."""
        if isinstance(item, QWidget):
            self.body.addWidget(item)
        else:
            self.body.addLayout(item)

    def _toggle_details(self) -> None:
        show = not self.details_box.isVisible()
        self.details_box.setVisible(show)
        self.details_btn.setText("Hide Details" if show else "Show Details")
        self.changed.emit()

    # ------------------------------------------------------------------ result
    def choose(self, value: object) -> None:
        """A button was pressed. Subclasses may validate first (e.g. a password form)."""
        choice = self._choices.get(value)
        if choice is not None and choice.action is not None:
            choice.action()
        if choice is None or choice.closes:
            self.finish(value)

    def finish(self, value: object) -> None:
        if self.is_finished:
            return
        self.is_finished = True
        self.result = value
        self.finished.emit()

    def cancel(self) -> None:
        """Esc, or the window being closed."""
        if self.cancel_value is not NO_CANCEL:
            self.finish(self.cancel_value)

    def dismiss(self) -> None:
        """Close from code (e.g. screenshots), with the cancel value when there is one."""
        self.finish(None if self.cancel_value is NO_CANCEL else self.cancel_value)

    # ------------------------------------------------------------------ keyboard
    def focus_initial(self) -> None:
        target = self.initial_focus or self.buttons.get(self.default_value)
        if target is None or not target.isEnabled():
            chain = self.focus_chain()
            target = chain[0] if chain else self
        target.setFocus(Qt.OtherFocusReason)

    def focus_chain(self) -> list[QWidget]:
        """Widgets inside the card that Tab can reach, in tab order."""
        chain = []
        widget = self.nextInFocusChain()
        # The chain is a ring through the whole window; it comes back to the card. (Python
        # wrappers are temporary, so ids cannot be used to detect repeats; a step limit can.)
        for _ in range(20_000):
            if widget is None or widget is self:
                break
            if (self.isAncestorOf(widget) and widget.isVisibleTo(self) and widget.isEnabled()
                    and widget.focusPolicy() & Qt.TabFocus):
                chain.append(widget)
            widget = widget.nextInFocusChain()
        return chain

    def focusNextPrevChild(self, forward: bool) -> bool:  # noqa: N802 (Qt naming)
        """Tab and Shift+Tab cycle inside the dialog instead of reaching the page behind."""
        chain = self.focus_chain()
        if not chain:
            return True
        current = self.window().focusWidget()
        index = chain.index(current) if current in chain else (-1 if forward else 0)
        target = chain[(index + (1 if forward else -1)) % len(chain)]
        target.setFocus(Qt.TabFocusReason if forward else Qt.BacktabFocusReason)
        return True

    def keyPressEvent(self, event):  # noqa: N802 (Qt naming)
        key = event.key()
        if key == Qt.Key_Escape:
            self.cancel()
        elif key in (Qt.Key_Return, Qt.Key_Enter):
            focus = self.window().focusWidget()
            if isinstance(focus, QPushButton) and self.isAncestorOf(focus):
                target = focus
            else:
                target = self.buttons.get(self.default_value)
            if target is not None and target.isEnabled():
                target.click()
        else:
            super().keyPressEvent(event)
            return
        event.accept()

    # ------------------------------------------------------------------ size
    def fit(self, max_width: int, max_height: int) -> QSize:
        """Size for the available space; the body scrolls when it does not fit."""
        width = max(240, min(self.preferred_width, max_width))
        margins = self.layout().contentsMargins()
        spacing = self.layout().spacing()
        inner = width - margins.left() - margins.right()
        title_width = inner - (DialogIcon.SIZE + self._header.spacing() if self.icon else 0)
        header_h = max(DialogIcon.SIZE, self.title_label.heightForWidth(title_width))
        buttons_h = self._button_row.sizeHint().height()
        fixed = margins.top() + margins.bottom() + header_h + buttons_h + 2 * spacing
        body = self.scroll.widget()
        body_h = body.heightForWidth(inner) if body.hasHeightForWidth() else -1
        if body_h < 0:
            body_h = body.sizeHint().height()
        body_h = max(body_h, body.minimumSizeHint().height())
        allowed = max(60, max_height - fixed)
        scrolls = body_h > allowed
        if scrolls:
            body_h = allowed
        # A Tab stop only when there is something to scroll with the arrow keys.
        self.scroll.setFocusPolicy(Qt.StrongFocus if scrolls else Qt.NoFocus)
        self.scroll.setFixedHeight(body_h)
        return QSize(width, fixed + body_h)


class DialogLayer(QWidget):
    """Dims the whole window and holds a dialog card in its centre (modal inside the window)."""

    MARGIN = 24

    def __init__(self, window: QWidget, card: DialogCard):
        super().__init__(window)
        self.setObjectName("DialogLayer")
        self.window_ = window
        self.card = card
        card.setParent(self)
        self._previous_focus = window.focusWidget()
        self._relayout = QTimer(self)  # owned: never fires after the layer is gone
        self._relayout.setSingleShot(True)
        self._relayout.setInterval(0)
        self._relayout.timeout.connect(self.place)
        card.changed.connect(self._relayout.start)
        card.finished.connect(self.close_layer)
        window.installEventFilter(self)

    def open(self) -> None:
        self.place()
        self.show()
        self.raise_()
        self.card.show()
        self.card.focus_initial()

    def place(self) -> None:
        self.setGeometry(self.window_.rect())
        bounds = self.rect().adjusted(self.MARGIN, self.MARGIN, -self.MARGIN, -self.MARGIN)
        size = self.card.fit(bounds.width(), bounds.height())
        x = bounds.left() + (bounds.width() - size.width()) // 2
        y = bounds.top() + (bounds.height() - size.height()) // 2
        self.card.setGeometry(QRect(x, y, size.width(), size.height()))

    def close_layer(self) -> None:
        self.window_.removeEventFilter(self)
        self.hide()
        previous = self._previous_focus
        if previous is not None and shiboken6.isValid(previous) and previous.isVisible():
            previous.setFocus(Qt.OtherFocusReason)
        self.deleteLater()

    def eventFilter(self, obj, event):  # noqa: N802 (Qt naming)
        if obj is self.window_ and self.isVisible():
            if event.type() == QEvent.Resize:
                self.place()
            elif event.type() == QEvent.Close:  # Alt+F4 / the X button: answer "Cancel" first
                event.ignore()
                self.card.cancel()
                return True
        return False

    def paintEvent(self, _event):  # noqa: N802 (Qt naming)
        painter = QPainter(self)
        dark = current_theme_name() == "dark"
        painter.fillRect(self.rect(), QColor(0, 0, 0, 150) if dark else QColor(15, 23, 42, 110))

    # The layer is modal: clicks, wheel and double-clicks on the dimmed area do nothing.
    def mousePressEvent(self, event):  # noqa: N802
        event.accept()

    def mouseReleaseEvent(self, event):  # noqa: N802
        event.accept()

    def mouseDoubleClickEvent(self, event):  # noqa: N802
        event.accept()

    def wheelEvent(self, event):  # noqa: N802
        event.accept()


class DialogWindow(QDialog):
    """A dialog card in a small window of its own (used when no app window is on screen)."""

    # A window without a parent belongs to Python: keep it referenced until it closes,
    # otherwise it could be garbage-collected (and vanish) while it is still on screen.
    _open: set[DialogWindow] = set()

    def __init__(self, card: DialogCard):
        super().__init__(None)
        self.setObjectName("DialogWindow")
        self.card = card
        self.setWindowTitle(card.title or APP_NAME)
        self.setWindowFlag(Qt.WindowContextHelpButtonHint, False)
        card.setProperty("standalone", "true")
        card.setGraphicsEffect(None)  # the window has its own frame and shadow
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(card)
        card.changed.connect(self._fit)
        card.finished.connect(self._finished)

    def _fit(self) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        max_height = screen.availableGeometry().height() - 120 if screen else 700
        self.setFixedSize(self.card.fit(self.card.preferred_width, max_height))

    def open(self) -> None:  # noqa: A003 (Qt naming)
        DialogWindow._open.add(self)
        self._fit()
        self.setWindowModality(Qt.ApplicationModal)
        self.show()
        window_chrome.set_dark_title_bar(self, current_theme_name() == "dark")
        self.raise_()
        self.activateWindow()
        self.card.focus_initial()

    def reject(self) -> None:  # Esc reaching the window
        self.card.cancel()

    def closeEvent(self, event):  # noqa: N802 (Qt naming)
        if not self.card.is_finished:
            self.card.cancel()
        if self.card.is_finished:
            event.accept()
        else:
            event.ignore()

    def _finished(self) -> None:
        self.hide()
        DialogWindow._open.discard(self)
        self.deleteLater()


# --------------------------------------------------------------------------- running
def open_dialog(parent: QWidget | None, card: DialogCard) -> DialogLayer | DialogWindow:
    """Show ``card`` without waiting: inside ``parent``'s window when it is on screen."""
    window = parent.window() if parent is not None else None
    if window is not None and window.isVisible():
        host = DialogLayer(window, card)
    else:
        host = DialogWindow(card)
    host.open()
    return host


def run_dialog(parent: QWidget | None, card: DialogCard) -> object:
    """Show ``card`` and wait for the answer (the value of the button pressed)."""
    host = open_dialog(parent, card)  # noqa: F841 (kept referenced while waiting)
    if not card.is_finished:
        loop = QEventLoop()
        card.finished.connect(loop.quit)
        loop.exec()
    return card.result


# --------------------------------------------------------------------------- common dialogs
def ask(parent: QWidget | None, title: str, message: str, choices: list[Choice],
        default: object, cancel: object, kind: str = "question", **kwargs) -> object:
    return run_dialog(parent, DialogCard(title, message, kind, choices, default=default,
                                         cancel=cancel, **kwargs))


def show_message(parent: QWidget | None, title: str, message: str, kind: str = "info",
                 details: str | None = None) -> None:
    card = DialogCard(title, message, kind, [Choice("OK", True, variant="primary")],
                      default=True, cancel=True, details=details)
    run_dialog(parent, card)


def error_text(error: Exception | str) -> str:
    from core.process import ValidationError  # pure-Python core; imported here to stay light
    if isinstance(error, ValidationError):
        details = error.errors
        if len(details) == 1:
            return details[0]
        return ("Please fix the following:\n\n• " + "\n• ".join(details[:15])
                + ("\n…" if len(details) > 15 else ""))
    return str(error)


def error_kind(title: str, error: Exception | str) -> str:
    """Real failures get the red error icon; hints such as "Select a row first" the info icon."""
    words = ("failed", "cannot", "could not", "error", "unavailable", "not found")
    if isinstance(error, Exception) or any(w in title.lower() for w in words):
        return "error"
    return "info"


def show_error(parent: QWidget | None, title: str, error: Exception | str) -> None:
    show_message(parent, title, error_text(error), error_kind(title, error))


def confirm_card(title: str, text: str, ok_text: str = "Delete",
                 danger: bool = True) -> DialogCard:
    """Cancel is the default (Enter) and the Esc answer: these actions discard something."""
    choices = [Choice("Cancel", False),
               Choice(ok_text, True, variant="danger" if danger else "primary")]
    return DialogCard(title, text, "danger" if danger else "warning", choices,
                      default=False, cancel=False)


def confirm(parent: QWidget | None, title: str, text: str, ok_text: str = "Delete",
            danger: bool = True) -> bool:
    """Ask before an action that discards something; True when the user confirmed."""
    return run_dialog(parent, confirm_card(title, text, ok_text, danger)) is True

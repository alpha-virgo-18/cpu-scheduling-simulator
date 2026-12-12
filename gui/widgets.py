"""Reusable UI building blocks so pages do not repeat layout/styling code."""
from __future__ import annotations

from typing import Callable, Iterable, Sequence

from PySide6.QtCore import (QEasingCurve, QPoint, QPropertyAnimation, QRect, QRectF, QSize, Qt,
                            QTimer, Signal)
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QGraphicsOpacityEffect, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLayout, QLineEdit,
                               QPushButton, QScrollArea, QSizePolicy, QStyledItemDelegate,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from core.models import natural_key


def label(text: str = "", role: str | None = None, wrap: bool = False,
          selectable: bool = False) -> QLabel:
    widget = QLabel(text)
    if role:
        widget.setProperty("role", role)
    widget.setWordWrap(wrap)
    if selectable:
        widget.setTextInteractionFlags(Qt.TextSelectableByMouse)
    return widget


def icon_label(glyph: str) -> QLabel:
    widget = label(glyph, "icon")
    widget.setFixedWidth(26)
    widget.setAccessibleName("")  # decorative: the text next to it says what it is
    return widget


def is_glyph(char: str) -> bool:
    """Icon-font glyphs live in Unicode's private-use area."""
    return 0xE000 <= ord(char) <= 0xF8FF


def plain_text(text: str) -> str:
    """``text`` without icon glyphs, e.g. what a screen reader should announce."""
    return " ".join("".join(c for c in text if not is_glyph(c)).split())


class AppButton(QPushButton):
    """Push button whose accessible name is its label without the icon glyph (or, for an
    icon-only button, its tooltip), kept in step whenever the text or tooltip changes."""

    def setText(self, text: str) -> None:  # noqa: N802 (Qt naming)
        super().setText(text)
        self.sync_accessible_name()

    def setToolTip(self, text: str) -> None:  # noqa: N802 (Qt naming)
        super().setToolTip(text)
        self.sync_accessible_name()

    def sync_accessible_name(self) -> None:
        self.setAccessibleName(plain_text(self.text()) or self.toolTip())


def button(text: str, on_click: Callable | None = None, variant: str | None = None,
           icon: str | None = None, tooltip: str | None = None,
           checkable: bool = False) -> QPushButton:
    """Create a themed button. ``icon`` is a Segoe icon glyph placed before the text.

    Icon-only buttons need a ``tooltip``: it is also what screen readers announce."""
    btn = AppButton(text)
    if icon and text:
        # The icon font has no Latin letters, so Qt draws the glyph from the icon font
        # and falls back to the UI font for the label text.
        btn.setText(f"{icon}  {text}")
        btn.setProperty("icontext", True)  # style sheet rule: icon font first, then UI font
    elif icon:
        btn.setText(icon)
        btn.setProperty("iconbutton", True)
    if variant:
        btn.setProperty("variant", variant)
    if tooltip:
        btn.setToolTip(tooltip)
    btn.sync_accessible_name()
    btn.setCheckable(checkable)
    btn.setCursor(Qt.PointingHandCursor)
    if on_click is not None:
        btn.clicked.connect(lambda _checked=False: on_click())
    return btn


FIELD_ICON_COLOUR = "#8a909c"  # reads on both themes' input backgrounds


def glyph_icon(glyph: str, colour: str = FIELD_ICON_COLOUR, size: int = 16) -> QIcon:
    """An icon-font glyph as a QIcon (for places that take icons, such as text fields)."""
    from gui.theme import ICON_FALLBACK_FONT, ICON_FONT
    scale = 3  # drawn large and scaled down: sharp at 100-300 % display scaling
    pixmap = QPixmap(size * scale, size * scale)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
    font = QFont()
    font.setFamilies([ICON_FONT, ICON_FALLBACK_FONT])
    font.setPixelSize(int(size * scale * 0.8))
    painter.setFont(font)
    painter.setPen(QColor(colour))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, glyph)
    painter.end()
    return QIcon(pixmap)


def field_icon(edit: QLineEdit, glyph: str) -> QLineEdit:
    """Put a small glyph at the start of a text field (e-mail, password, search, ...)."""
    edit.addAction(glyph_icon(glyph), QLineEdit.LeadingPosition)
    return edit


def hbox(*items, spacing: int = 8, margins=(0, 0, 0, 0), stretch_at: int | None = None) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(spacing)
    layout.setContentsMargins(*margins)
    for i, item in enumerate(items):
        if stretch_at is not None and i == stretch_at:
            layout.addStretch(1)
        _add(layout, item)
    if stretch_at is not None and stretch_at >= len(items):
        layout.addStretch(1)
    return layout


def vbox(*items, spacing: int = 8, margins=(0, 0, 0, 0)) -> QVBoxLayout:
    layout = QVBoxLayout()
    layout.setSpacing(spacing)
    layout.setContentsMargins(*margins)
    for item in items:
        _add(layout, item)
    return layout


def _add(layout, item) -> None:
    if item is None:
        layout.addStretch(1)
    elif isinstance(item, QLayout):
        layout.addLayout(item)
    else:
        layout.addWidget(item)


def divider() -> QFrame:
    line = QFrame()
    line.setObjectName("Divider")
    return line


class Card(QFrame):
    """Rounded surface with optional title, subtitle and header actions."""

    def __init__(self, title: str | None = None, subtitle: str | None = None,
                 parent: QWidget | None = None, padding: int = 16, icon: str | None = None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(padding, padding, padding, padding)
        self.layout_.setSpacing(10)
        self.header_actions = QHBoxLayout()
        self.header_actions.setSpacing(6)
        self.title_label: QLabel | None = None
        self.subtitle_label: QLabel | None = None
        self.icon_label: QLabel | None = None
        if title or subtitle:
            text_col = QVBoxLayout()
            text_col.setSpacing(2)
            if title:
                self.title_label = label(title, "card-title")
                text_col.addWidget(self.title_label)
            if subtitle:
                self.subtitle_label = label(subtitle, "card-subtitle", wrap=True)
                text_col.addWidget(self.subtitle_label)
            header = QHBoxLayout()
            if icon:  # a section symbol before the heading (settings sections, insights)
                self.icon_label = icon_label(icon)
                self.icon_label.setProperty("role", "card-icon")
                header.addWidget(self.icon_label, 0, Qt.AlignTop)
            header.addLayout(text_col, 1)
            header.addLayout(self.header_actions)
            self.layout_.addLayout(header)

    def add(self, item, stretch: int = 0):
        if isinstance(item, QLayout):
            self.layout_.addLayout(item, stretch)
        else:
            self.layout_.addWidget(item, stretch)
        return item

    def add_action(self, widget: QWidget) -> QWidget:
        self.header_actions.addWidget(widget)
        return widget


class StatCard(Card):
    """KPI tile: label, large value and a caption explaining the number."""

    def __init__(self, title: str, glyph: str | None = None, caption: str = "",
                 parent: QWidget | None = None):
        super().__init__(parent=parent, padding=14)
        top = QHBoxLayout()
        top.setSpacing(6)
        if glyph:
            top.addWidget(icon_label(glyph))
        self.name_label = label(title, "stat-label")
        top.addWidget(self.name_label, 1)
        self.layout_.addLayout(top)
        self.value_label = label("—", "stat-value")
        self.value_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        # Single line (shortened with "…"): a wrapping caption makes grid rows reserve
        # height for a second line that never appears.
        self.caption_label = ElidedLabel(caption)
        self.caption_label.setProperty("role", "stat-caption")
        self.layout_.addWidget(self.value_label)
        self.layout_.addWidget(self.caption_label)
        self.layout_.setSpacing(4)
        self.setMinimumWidth(150)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_value(self, value: str, caption: str | None = None) -> None:
        self.value_label.setText(value)
        if caption is not None:
            self.caption_label.setText(caption)


class SelectableCard(QFrame):
    clicked = Signal()

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("SelectableCard")
        self.setCursor(Qt.PointingHandCursor)
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(14, 12, 14, 12)
        self.layout_.setSpacing(4)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):  # noqa: N802 (Qt naming)
        if event.button() == Qt.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)


class PageHeader(QWidget):
    """Page title and subtitle with action buttons on the right.

    When the window is narrow the actions move below the title and wrap onto several
    lines, so the page never needs horizontal scrolling.
    """

    def __init__(self, title: str, subtitle: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 4)
        self._grid.setHorizontalSpacing(16)
        self._grid.setVerticalSpacing(10)
        self._text = QWidget()
        text = QVBoxLayout(self._text)
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(2)
        self.title_label = label(title, "page-title")
        self.title_label.setTextFormat(Qt.PlainText)  # may contain the user's name
        text.addWidget(self.title_label)
        self.subtitle_label = label(subtitle, "page-subtitle", wrap=True)
        self.subtitle_label.setVisible(bool(subtitle))
        text.addWidget(self.subtitle_label)
        self._actions = QWidget()
        self.actions = FlowLayout(self._actions, spacing=8)
        self._stacked = None
        self._place(stacked=False)

    def add_action(self, widget: QWidget) -> QWidget:
        self.actions.addWidget(widget)
        return widget

    def _place(self, stacked: bool) -> None:
        if stacked == self._stacked:
            return
        self._stacked = stacked
        self._grid.removeWidget(self._text)
        self._grid.removeWidget(self._actions)
        if stacked:
            self._grid.addWidget(self._text, 0, 0)
            self._grid.addWidget(self._actions, 1, 0)
            self._grid.setColumnStretch(0, 1)
        else:
            self._grid.addWidget(self._text, 0, 0)
            self._grid.addWidget(self._actions, 0, 1, Qt.AlignTop | Qt.AlignRight)
            self._grid.setColumnStretch(0, 1)

    def resizeEvent(self, event):  # noqa: N802 (Qt naming)
        needed = (self.title_label.sizeHint().width() + 16 + self.actions.sizeHint().width())
        self._place(stacked=event.size().width() < needed + 40)
        super().resizeEvent(event)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        # Narrow enough to never force horizontal scrolling; height follows the layout.
        return QSize(max(self.title_label.minimumSizeHint().width(),
                         self.actions.minimumSize().width()),
                     super().minimumSizeHint().height())


class ResponsiveGrid(QWidget):
    """Grid of equally important widgets (tiles, cards) that reflows its column count.

    Uses as many columns as fit at ``min_column_width`` (up to ``max_columns``), choosing
    only counts that fill every row (six tiles: 6, 3, 2 or 1 per row — never 5 + 1).
    With ``fill_rows=False`` the last row may be partly empty (seven cards: 3 + 3 + 1).
    """

    def __init__(self, widgets: Sequence[QWidget], min_column_width: int, max_columns: int,
                 spacing: int = 12, parent: QWidget | None = None, fill_rows: bool = True):
        super().__init__(parent)
        self._fill_rows = fill_rows
        self._widgets = list(widgets)
        self._min_width = min_column_width
        self._max_columns = max_columns
        self._grid = QGridLayout(self)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(spacing)
        self._columns = 0
        # Never taller than needed: extra height would spread the rows apart.
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)
        # Owned by the widget so a pending update dies with it (a bare singleShot would call
        # into a deleted widget).
        self._geometry_timer = QTimer(self)
        self._geometry_timer.setSingleShot(True)
        self._geometry_timer.setInterval(0)
        self._geometry_timer.timeout.connect(self.updateGeometry)
        self._arrange(max_columns)

    @property
    def columns(self) -> int:
        return self._columns

    def _columns_for(self, width: int) -> int:
        gap = self._grid.spacing()
        fit = max(1, min(self._max_columns, (width + gap) // (self._min_width + gap)))
        count = max(len(self._widgets), 1)
        if not self._fill_rows:
            return min(fit, count)
        return next(c for c in range(fit, 0, -1) if count % c == 0 or c == 1)

    def _arrange(self, columns: int) -> None:
        if columns == self._columns:
            return
        for widget in self._widgets:
            self._grid.removeWidget(widget)
        for i, widget in enumerate(self._widgets):
            self._grid.addWidget(widget, i // columns, i % columns)
        for c in range(self._max_columns):
            self._grid.setColumnStretch(c, 1 if c < columns else 0)
        self._columns = columns
        # The row count changed; tell the parent layout now (this often runs inside a
        # resize event, where Qt would otherwise keep the old height).
        self.updateGeometry()
        self._geometry_timer.start()

    def resizeEvent(self, event):  # noqa: N802 (Qt naming)
        self._arrange(self._columns_for(event.size().width()))
        super().resizeEvent(event)

    def minimumSizeHint(self) -> QSize:  # noqa: N802
        width = max((w.minimumSizeHint().width() for w in self._widgets), default=0)
        return QSize(width, self._grid.minimumSize().height())


class BasePage(QWidget):
    """Scrollable page with a header. Subclasses add widgets to ``self.body``."""

    page_key = ""

    def __init__(self, title: str, subtitle: str = "", scrollable: bool = True,
                 parent: QWidget | None = None):
        super().__init__(parent)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        content = QWidget()
        content.setObjectName("PageBody")
        self.body = QVBoxLayout(content)
        self.body.setContentsMargins(28, 22, 28, 24)
        self.body.setSpacing(16)
        self.header = PageHeader(title, subtitle)
        self.body.addWidget(self.header)
        if scrollable:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setFrameShape(QFrame.NoFrame)
            scroll.setWidget(content)
            outer.addWidget(scroll)
        else:
            outer.addWidget(content)

    def on_page_shown(self) -> None:
        """Called by the main window whenever the page becomes visible."""

    def apply_theme(self, theme_name: str) -> None:
        """Re-draw theme-dependent content (charts)."""


class EmptyState(QWidget):
    """What an area shows before there is anything in it: a large symbol, a title, a hint."""

    def __init__(self, glyph: str, title: str, hint: str, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 18, 12, 18)
        layout.setSpacing(4)
        self.icon = label(glyph, "empty-icon")
        self.icon.setAlignment(Qt.AlignCenter)
        self.title = label(title, "card-title")
        self.title.setAlignment(Qt.AlignCenter)
        self.hint = label(hint, "muted")
        self.hint.setAlignment(Qt.AlignCenter)
        for widget in (self.icon, self.title, self.hint):
            layout.addWidget(widget)
        self.setAccessibleName(f"{title}. {hint}")

    def text(self) -> str:
        return f"{self.title.text()} {self.hint.text()}"


_logo_renderers: dict[str, object] = {}


def _logo_renderer(path: str):
    """One shared SVG renderer per logo file (parsed once)."""
    if path not in _logo_renderers:
        from PySide6.QtSvg import QSvgRenderer
        _logo_renderers[path] = QSvgRenderer(path)
    return _logo_renderers[path]


class LogoMark(QWidget):
    """The app logo, drawn from its SVG so it is sharp at every size and display scaling.

    Sizes below 36 px use the simplified drawing (fewer, thicker pins)."""

    def __init__(self, size: int, parent: QWidget | None = None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAccessibleName("CPU Scheduling Simulator logo")

    def svg_path(self) -> str:
        from gui.theme import LOGO_SMALL_SVG, LOGO_SVG
        return LOGO_SVG if self.width() >= 36 else LOGO_SMALL_SVG

    def paintEvent(self, _event):  # noqa: N802 (Qt naming)
        renderer = _logo_renderer(self.svg_path())
        if not renderer.isValid():  # missing file: leave the space empty rather than crash
            return
        painter = QPainter(self)
        painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        renderer.render(painter, QRectF(self.rect()))


class ElidedLabel(QLabel):
    """Single-line label that shortens its text with "…" to fit, showing the rest as a tooltip."""

    def __init__(self, text: str = "", parent: QWidget | None = None):
        super().__init__(parent)
        self.setTextFormat(Qt.PlainText)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setMinimumWidth(20)
        self._full = ""
        self.setText(text)

    def full_text(self) -> str:
        return self._full

    def setText(self, text: str) -> None:  # noqa: N802 (Qt naming)
        self._full = text
        self._elide()

    def resizeEvent(self, event):  # noqa: N802
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        shown = self.fontMetrics().elidedText(self._full, Qt.ElideRight, max(self.width(), 20))
        super().setText(shown)
        self.setToolTip(self._full if shown != self._full else "")


class FlowLayout(QLayout):
    """Lays widgets out left to right and wraps onto new lines when the width runs out."""

    def __init__(self, parent: QWidget | None = None, spacing: int = 6):
        super().__init__(parent)
        self._items = []
        self.setContentsMargins(0, 0, 0, 0)
        self.setSpacing(spacing)

    def addItem(self, item):  # noqa: N802 (Qt naming)
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int):  # noqa: N802
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int):  # noqa: N802
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self):  # noqa: N802
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._arrange(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:  # noqa: N802
        super().setGeometry(rect)
        self._arrange(rect, apply=True)

    def sizeHint(self) -> QSize:  # noqa: N802
        """Preferred size: everything on one line (wraps only when space is short)."""
        width = sum(item.sizeHint().width() for item in self._items)
        width += self.spacing() * max(len(self._items) - 1, 0)
        height = max((item.sizeHint().height() for item in self._items), default=0)
        return QSize(width, height)

    def minimumSize(self) -> QSize:  # noqa: N802
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        return size

    def _arrange(self, rect: QRect, apply: bool) -> int:
        x, y, line_height = rect.x(), rect.y(), 0
        gap = self.spacing()
        for item in self._items:
            hint = item.sizeHint()
            if x > rect.x() and x + hint.width() > rect.right() + 1:
                x, y, line_height = rect.x(), y + line_height + gap, 0
            if apply:
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + gap
            line_height = max(line_height, hint.height())
        return y + line_height - rect.y()


class Chip(QLabel):
    """Coloured pill showing a process ID (colour + text, never colour alone).

    ``slot`` is the process's palette slot (0-7) or "more"; colours come from the theme.
    """

    def __init__(self, text: str, slot: int | str, parent=None):
        super().__init__(text, parent)
        self.setTextFormat(Qt.PlainText)  # IDs are user data, never markup
        self.setProperty("role", "chip")
        self.setProperty("slot", str(slot))
        self.setAlignment(Qt.AlignCenter)


class ChipRow(QWidget):
    """Wrapping row of chips with an empty-state text.

    At most ``max_chips`` chips are shown; the rest are summarised in a "+N more" chip
    whose tooltip lists them, so a queue of hundreds of processes stays compact.
    """

    def __init__(self, empty_text: str = "—", max_chips: int = 24, parent=None):
        super().__init__(parent)
        self._layout = FlowLayout(self)
        self._empty_text = empty_text
        self._max_chips = max_chips
        self.set_items([])

    def set_items(self, items: Iterable[tuple[str, int]]) -> None:
        """items: (text, palette slot)."""
        while self._layout.count():
            child = self._layout.takeAt(0)
            widget = child.widget()
            if widget is not None:
                widget.hide()  # deleteLater() only runs when control returns to the event loop
                widget.setParent(None)
                widget.deleteLater()
        items = list(items)
        if not items:
            self._layout.addWidget(label(self._empty_text, "small"))
        shown, hidden = items[:self._max_chips], items[self._max_chips:]
        for text, slot in shown:
            self._layout.addWidget(Chip(text, slot, self))
        if hidden:
            more = Chip(f"+{len(hidden)} more", "more", parent=self)
            names = ", ".join(text for text, _slot in hidden[:80])
            more.setToolTip(names + (" …" if len(hidden) > 80 else ""))
            self._layout.addWidget(more)
        self._layout.invalidate()
        self.updateGeometry()


class Toast(QLabel):
    """Small transient notification shown at the bottom of the main window."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)
        self._effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._effect)
        self._anim = QPropertyAnimation(self._effect, b"opacity", self)
        self._anim.setDuration(300)
        self._anim.setEasingCurve(QEasingCurve.InOutQuad)
        self._anim.finished.connect(self._after_anim)

    # kind -> (filled glyph, palette colour). The toast is drawn in inverted colours, so
    # its symbol uses the colour of the *other* theme to stay readable.
    KINDS = {"success": ("", "success"), "info": ("", "accent_text"),
             "warning": ("", "warning")}

    def show_message(self, text: str, msec: int | None = None, kind: str = "success") -> None:
        import html

        from gui.theme import ICON_FALLBACK_FONT, ICON_FONT, current_theme_name, palette
        msec = msec or max(2600, 55 * len(text))  # longer notices stay up long enough to read
        glyph, tone = self.KINDS.get(kind, self.KINDS["info"])
        inverted = palette("light" if current_theme_name() == "dark" else "dark")
        self.kind = kind
        self.setTextFormat(Qt.RichText)
        self.setText(f'<span style="font-family:\'{ICON_FONT}\',\'{ICON_FALLBACK_FONT}\'; '
                     f'color:{getattr(inverted, tone)};">{glyph}</span>&nbsp;&nbsp;'
                     f'{html.escape(text)}')
        self.setAccessibleName(f"{kind.capitalize()}: {text}")
        self.adjustSize()
        parent = self.parentWidget()
        self.move((parent.width() - self.width()) // 2 + 110, parent.height() - self.height() - 28)
        self._anim.stop()
        self._effect.setOpacity(1.0)
        self.show()
        self.raise_()
        self._timer.start(msec)

    def _fade_out(self) -> None:
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _after_anim(self) -> None:
        if self._effect.opacity() == 0.0:
            self.hide()


# --------------------------------------------------------------------------- tables

class NumericItem(QTableWidgetItem):
    """Table item that sorts numerically while displaying formatted text."""

    def __init__(self, value: float | int | None, text: str | None = None):
        super().__init__(text if text is not None else ("—" if value is None else str(value)))
        self._value = value
        self.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def __lt__(self, other):  # noqa: D401
        if isinstance(other, NumericItem):
            a = float("-inf") if self._value is None else self._value
            b = float("-inf") if other._value is None else other._value
            return a < b
        return super().__lt__(other)


class TextItem(QTableWidgetItem):
    """Text item with natural sort order (P2 before P10)."""

    def __lt__(self, other):
        if isinstance(other, QTableWidgetItem):
            return natural_key(self.text()) < natural_key(other.text())
        return super().__lt__(other)


class ProgressDelegate(QStyledItemDelegate):
    """Paints a slim progress bar from an item's UserRole value (0.0 – 1.0)."""

    def __init__(self, colors: Callable[[], tuple[str, str]], parent=None):
        super().__init__(parent)
        self._colors = colors  # returns (track colour, fill colour)

    def paint(self, painter: QPainter, option, index) -> None:
        fraction = index.data(Qt.UserRole)
        if fraction is None:
            return
        track, fill = self._colors()
        rect = option.rect.adjusted(8, 0, -8, 0)
        bar = QRectF(rect.x(), rect.center().y() - 3, rect.width(), 6)
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(track))
        painter.drawRoundedRect(bar, 3, 3)
        if fraction > 0:
            painter.setBrush(QColor(fill))
            painter.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * min(fraction, 1.0), 6),
                                    3, 3)
        painter.restore()


class DataTable(QTableWidget):
    """Table whose columns share the available width but never shrink below their header.

    Every column is at least as wide as its header text (plus the contents for
    ``fit_columns``); spare width is shared out. When the window is too narrow the table
    scrolls horizontally instead of cutting header text short.
    """

    def __init__(self, headers: Sequence[str], fit_columns: Sequence[int] = ()):
        super().__init__(0, len(headers))
        self.setHorizontalHeaderLabels(list(headers))
        self._fit = set(fit_columns)
        self._fixed: dict[int, int] = {}
        header_font = QFont(self.font())  # matches the QHeaderView::section style sheet rule
        header_font.setPointSizeF(9)
        header_font.setWeight(QFont.DemiBold)
        metrics = QFontMetrics(header_font)
        self._header_widths = [metrics.horizontalAdvance(h) + 22 for h in headers]
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Fixed)

    def set_fixed_width(self, column: int, width: int) -> None:
        self._fixed[column] = width
        self.fit_columns()

    def fit_columns(self) -> None:
        widths = []
        for column, header_width in enumerate(self._header_widths):
            if column in self._fixed:
                widths.append(self._fixed[column])
            elif column in self._fit:
                widths.append(max(header_width, self.sizeHintForColumn(column) + 12))
            else:
                widths.append(header_width)
        spare = self.viewport().width() - sum(widths)
        flexible = [c for c in range(len(widths)) if c not in self._fixed and c not in self._fit]
        if spare > 0 and flexible:
            share, rest = divmod(spare, len(flexible))
            for i, column in enumerate(flexible):
                widths[column] += share + (1 if i < rest else 0)
        for column, width in enumerate(widths):
            self.setColumnWidth(column, width)

    def resizeEvent(self, event):  # noqa: N802 (Qt naming)
        super().resizeEvent(event)
        self.fit_columns()


def make_table(headers: Sequence[str], stretch_last: bool = False,
               selection: QAbstractItemView.SelectionMode = QAbstractItemView.SingleSelection,
               fit_columns: Sequence[int] = ()) -> DataTable:
    table = DataTable(headers, fit_columns)
    table.verticalHeader().setVisible(False)
    table.setEditTriggers(QAbstractItemView.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectRows)
    table.setSelectionMode(selection)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().setDefaultSectionSize(32)
    header = table.horizontalHeader()
    header.setHighlightSections(False)
    header.setSortIndicator(-1, Qt.AscendingOrder)  # keep input order until a header is clicked
    table.setHorizontalScrollMode(QAbstractItemView.ScrollPerPixel)
    if stretch_last:
        header.setStretchLastSection(True)
    return table


def set_table_rows(table: QTableWidget, rows: Sequence[Sequence[object]]) -> None:
    """Fill a table. Numbers become numerically sortable items."""
    sorting = table.isSortingEnabled()
    table.setSortingEnabled(False)
    table.setRowCount(len(rows))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if isinstance(value, QTableWidgetItem):
                item = value
            elif isinstance(value, bool) or value is None or isinstance(value, str):
                item = TextItem("—" if value is None else str(value))
            elif isinstance(value, float):
                item = NumericItem(value, f"{value:.2f}")
            else:
                item = NumericItem(value)
            table.setItem(r, c, item)
    table.setSortingEnabled(sorting)
    if isinstance(table, DataTable):
        table.fit_columns()  # content-sized columns may have changed


def highlight_item(item: QTableWidgetItem, color: str) -> None:
    item.setForeground(QColor(color))
    font = item.font()
    font.setBold(True)
    item.setFont(font)


# --------------------------------------------------------------------------- dialogs

# Pages import these two from here; they open in-app dialogs (gui/dialogs.py).

def show_error(parent: QWidget, title: str, error: Exception | str) -> None:
    from gui import dialogs
    dialogs.show_error(parent, title, error)


def confirm(parent: QWidget, title: str, text: str, ok_text: str = "Delete",
            danger: bool = True) -> bool:
    from gui import dialogs
    return dialogs.confirm(parent, title, text, ok_text, danger)

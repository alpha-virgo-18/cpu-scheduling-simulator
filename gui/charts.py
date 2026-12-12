"""Qt wrappers around the Matplotlib drawing functions."""
from __future__ import annotations

from typing import Callable

import matplotlib

matplotlib.use("QtAgg")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from PySide6.QtCore import Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QCursor, QPalette  # noqa: E402
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QScrollArea,  # noqa: E402
                               QSizePolicy, QToolTip, QVBoxLayout, QWidget)

from core.models import ScheduleResult  # noqa: E402
from gui.theme import Icons, current_chart_theme  # noqa: E402
from gui.widgets import EmptyState, button, label, show_error  # noqa: E402
from visualization.chart_theme import ChartTheme  # noqa: E402
from visualization.gantt_chart import (draw_gantt, lookup_segment, set_playback_time,  # noqa: E402
                                       update_label_visibility)

# Above this many processes the per-process Gantt rows would make the chart thousands of
# pixels tall (slow to draw on every playback step), so only the CPU row is shown.
MAX_PROCESS_ROWS = 40
ROWS_TOOLTIP = "Show one row per process below the CPU timeline"


class MplCanvas(FigureCanvasQTAgg):
    def __init__(self, height: int = 260, parent: QWidget | None = None):
        self.figure = Figure(figsize=(6, height / 100), dpi=100, layout="constrained")
        super().__init__(self.figure)
        self.setParent(parent)
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.set_surface(current_chart_theme().surface)

    def set_surface(self, color: str) -> None:
        """Use ``color`` for the figure and for the widget background.

        Matplotlib erases the widget with its palette colour before painting the figure.
        At fractional display scaling (e.g. 150 %) the last device-pixel column can stay
        uncovered, so the palette must match the figure or a light line shows at the edge.
        """
        self.figure.set_facecolor(color)
        pal = self.palette()
        pal.setColor(QPalette.Window, QColor(color))
        self.setPalette(pal)


class ChartView(QWidget):
    """A canvas plus a drawer callback ``draw(figure, theme)``; redraws on demand."""

    def __init__(self, drawer: Callable[[Figure, ChartTheme], None] | None = None,
                 height: int = 260, parent: QWidget | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.canvas = MplCanvas(height)
        layout.addWidget(self.canvas)
        self._drawer = drawer
        self._dirty = True
        # Owned by the widget, so a pending render dies with it (a bare singleShot would
        # call into an already-deleted widget).
        self._render_timer = QTimer(self)
        self._render_timer.setSingleShot(True)
        self._render_timer.setInterval(0)
        self._render_timer.timeout.connect(self._render_if_dirty)

    def set_drawer(self, drawer: Callable[[Figure, ChartTheme], None]) -> None:
        self._drawer = drawer
        self.redraw()

    def redraw(self) -> None:
        """Mark the chart out of date; it renders once when control returns to the event loop.

        Several redraw requests in a row (one signal reaching a page through several paths)
        therefore cost a single render, and hidden charts wait until they are shown.
        """
        self._dirty = True
        if self.isVisible() and not self._render_timer.isActive():
            self._render_timer.start()

    def showEvent(self, event):  # noqa: N802 (Qt naming)
        super().showEvent(event)
        if self._dirty:  # deferred, so a page refresh right after showing costs no extra render
            self._render_timer.start()

    def _render_if_dirty(self) -> None:
        if self._dirty and self.isVisible():
            self._render()

    def _render(self) -> None:
        self._dirty = False
        theme = current_chart_theme()
        fig = self.canvas.figure
        self.canvas.set_surface(theme.surface)
        if self._drawer is not None:
            try:
                self._drawer(fig, theme)
            except Exception as exc:  # keep the UI alive but make the failure visible
                fig.clear()
                fig.text(0.5, 0.5, f"Chart error: {exc}", ha="center", va="center",
                         color=theme.text_secondary)
                raise
        self.canvas.draw_idle()

    def export(self, parent: QWidget, default_name: str = "chart.png") -> None:
        if self._dirty:
            self._render()
        export_figure(self.canvas.figure, parent, default_name)


def export_figure(figure: Figure, parent: QWidget, default_name: str) -> str | None:
    path, _ = QFileDialog.getSaveFileName(parent, "Export chart", default_name,
                                          "PNG image (*.png);;SVG vector (*.svg);;PDF (*.pdf)")
    if not path:
        return None
    try:
        figure.savefig(path, dpi=200, facecolor=figure.get_facecolor())
    except (OSError, ValueError) as exc:
        show_error(parent, "Export failed", f"Could not save the chart:\n{exc}")
        return None
    return path


class GanttChartWidget(QFrame):
    """Interactive Gantt chart: zoom, pan (drag), hover details, export, playback cursor."""

    def __init__(self, show_time_labels: bool = True, show_process_rows: bool = True,
                 parent: QWidget | None = None):
        super().__init__(parent)
        self.result: ScheduleResult | None = None
        self.art = None
        self.flagged: set[str] = set()  # possibly starving processes (marked ⚠)
        self.flag_label = ""
        self._time: int | None = None
        self._drag_origin: tuple[float, tuple[float, float]] | None = None
        self._dirty = False

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        toolbar = QHBoxLayout()
        toolbar.setSpacing(6)
        self.zoom_in_btn = button("", self.zoom_in, icon=Icons.ZOOM_IN, tooltip="Zoom in")
        self.zoom_out_btn = button("", self.zoom_out, icon=Icons.ZOOM_OUT, tooltip="Zoom out")
        self.reset_btn = button("", self.reset_zoom, icon=Icons.FIT, tooltip="Reset zoom")
        self.labels_btn = button("Time labels", self._toggle_labels, checkable=True, icon=Icons.TAG,
                                 tooltip="Show or hide segment start/end times")
        self.labels_btn.setChecked(show_time_labels)
        self.rows_btn = button("Process rows", self._toggle_rows, checkable=True, icon=Icons.PROCESSES,
                               tooltip=ROWS_TOOLTIP)
        self.rows_btn.setChecked(show_process_rows)
        self.export_btn = button("Export", self.export, icon=Icons.SAVE,
                                 tooltip="Save the chart as PNG, SVG or PDF")
        self.hint = label("Scroll to zoom · drag to pan · hover for details", "small", wrap=True)
        for w in (self.zoom_in_btn, self.zoom_out_btn, self.reset_btn, self.labels_btn,
                  self.rows_btn):
            toolbar.addWidget(w)
        toolbar.addSpacing(8)
        toolbar.addWidget(self.hint, 1)  # wraps on narrow windows instead of widening the page
        toolbar.addWidget(self.export_btn)
        layout.addLayout(toolbar)

        self.canvas = MplCanvas(180)
        self.ax = self.canvas.figure.add_subplot(111)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setWidget(self.canvas)
        layout.addWidget(self.scroll)
        self.empty_label = EmptyState(Icons.ANALYSIS, "No schedule yet",
                                      "Run a simulation to see its Gantt chart.")
        layout.addWidget(self.empty_label)

        self.canvas.mpl_connect("motion_notify_event", self._on_motion)
        self.canvas.mpl_connect("scroll_event", self._on_scroll)
        self.canvas.mpl_connect("button_press_event", self._on_press)
        self.canvas.mpl_connect("button_release_event", self._on_release)
        self.canvas.mpl_connect("resize_event", lambda _e: self._refresh_labels())
        # Blitting: after every full draw the static chart is cached, so a playback step only
        # repaints the cursor and fog on top of it instead of redrawing every segment.
        self._background = None
        self.canvas.mpl_connect("draw_event", self._on_draw)
        self._set_controls_enabled(False)
        self._show_empty(True)

    # ------------------------------------------------------------------ public API
    def set_result(self, result: ScheduleResult | None,
                   flags: tuple[set[str], str] | None = None) -> None:
        """Show ``result``; ``flags`` = (PIDs to mark as possibly starving, legend text)."""
        self.result = result
        self.flagged, self.flag_label = flags if flags else (set(), "")
        self._time = None
        self.redraw()

    def set_flags(self, flagged: set[str], flag_label: str) -> None:
        if (set(flagged), flag_label) != (self.flagged, self.flag_label):
            self.flagged, self.flag_label = set(flagged), flag_label
            self.redraw()

    def set_time(self, t: int | None) -> None:
        self._time = t
        if self.art is None:
            return
        set_playback_time(self.ax, self.art, current_chart_theme(), t)
        self._mark_overlay_animated()
        if self._background is None:
            self._full_draw()
            return
        self.canvas.restore_region(self._background)
        self._draw_overlay()
        self.canvas.blit(self.canvas.figure.bbox)

    @property
    def figure(self) -> Figure:
        return self.canvas.figure

    def showEvent(self, event):  # noqa: N802 (Qt naming)
        super().showEvent(event)
        if self._dirty:
            self.redraw()

    def redraw(self) -> None:
        """Rebuild the chart now if visible; otherwise defer until the widget is shown."""
        if not self.isVisible():
            self._dirty = True
            self._set_controls_enabled(self.result is not None)
            return
        self._dirty = False
        theme = current_chart_theme()
        self.canvas.set_surface(theme.surface)
        if self.result is None:
            self.art = None
            self.ax.clear()
            self._set_controls_enabled(False)
            self._show_empty(True)
            self._full_draw()
            return
        self._show_empty(False)
        rows_allowed = len(self.result.processes) <= MAX_PROCESS_ROWS
        show_rows = rows_allowed and self.rows_btn.isChecked()
        rows = 1 + (len(self.result.processes) if show_rows else 0)
        height = 120 + 30 * rows
        self.canvas.setMinimumHeight(height)
        self.scroll.setFixedHeight(min(height, 560) + 4)
        self.art = draw_gantt(self.ax, self.result, theme,
                              show_time_labels=self.labels_btn.isChecked(),
                              show_process_rows=show_rows, flagged=self.flagged,
                              flag_label=self.flag_label or "Waited unusually long")
        if self._time is not None:
            set_playback_time(self.ax, self.art, theme, self._time)
            self._mark_overlay_animated()
        self._set_controls_enabled(True)
        self.rows_btn.setEnabled(rows_allowed)
        self.rows_btn.setToolTip(ROWS_TOOLTIP if rows_allowed else
                                 f"Per-process rows are available for up to {MAX_PROCESS_ROWS} "
                                 "processes; this workload shows the CPU row only.")
        self._refresh_labels()
        self._full_draw()

    def zoom_in(self) -> None:
        self._zoom(0.6)

    def zoom_out(self) -> None:
        self._zoom(1 / 0.6)

    def reset_zoom(self) -> None:
        if self.result is None:
            return
        total = max(self.result.total_time, 1)
        self.ax.set_xlim(-total * 0.01, total * 1.01)
        self._refresh_labels()
        self._full_draw()

    def export(self) -> None:
        if self.result is not None:
            export_figure(self.canvas.figure, self, f"gantt_{self.result.algorithm_key}.png")

    # ------------------------------------------------------------------ internals
    def _full_draw(self) -> None:
        """Schedule a complete redraw; the playback cache is rebuilt when it happens."""
        self._background = None
        self.canvas.draw_idle()

    def _mark_overlay_animated(self) -> None:
        for artist in (self.art.fog, self.art.cursor):
            if artist is not None:
                artist.set_animated(True)  # excluded from full draws; painted by _draw_overlay

    def _on_draw(self, _event) -> None:
        if self.art is None:
            self._background = None
            return
        self._background = self.canvas.copy_from_bbox(self.canvas.figure.bbox)
        self._draw_overlay()

    def _draw_overlay(self) -> None:
        for artist in (self.art.fog, self.art.cursor):
            if artist is not None and artist.get_visible():
                self.ax.draw_artist(artist)

    def _show_empty(self, empty: bool) -> None:
        self.empty_label.setVisible(empty)
        self.scroll.setVisible(not empty)

    def _set_controls_enabled(self, enabled: bool) -> None:
        for w in (self.zoom_in_btn, self.zoom_out_btn, self.reset_btn, self.export_btn,
                  self.labels_btn, self.rows_btn):
            w.setEnabled(enabled)

    def _toggle_labels(self) -> None:
        self.redraw()

    def _toggle_rows(self) -> None:
        self.redraw()

    def _zoom(self, factor: float, center: float | None = None) -> None:
        if self.result is None:
            return
        x0, x1 = self.ax.get_xlim()
        if center is None:
            center = self._time if self._time is not None else (x0 + x1) / 2
        span = (x1 - x0) * factor
        total = max(self.result.total_time, 1)
        span = min(max(span, 2.0), total * 1.2)  # never below 2 time units
        new0 = center - (center - x0) * span / (x1 - x0)
        new0 = max(min(new0, total * 1.01 - span), -total * 0.05)
        self.ax.set_xlim(new0, new0 + span)
        self._refresh_labels()
        self._full_draw()

    def _refresh_labels(self) -> None:
        if self.art is not None:
            update_label_visibility(self.ax, self.art)

    def _on_scroll(self, event) -> None:
        if event.inaxes is self.ax and event.xdata is not None:
            self._zoom(0.8 if event.button == "up" else 1.25, center=event.xdata)

    def _on_press(self, event) -> None:
        if event.inaxes is self.ax and event.button == 1 and event.xdata is not None:
            self._drag_origin = (event.x, self.ax.get_xlim())
            self.canvas.setCursor(Qt.ClosedHandCursor)

    def _on_release(self, _event) -> None:
        self._drag_origin = None
        self.canvas.unsetCursor()

    def _on_motion(self, event) -> None:
        if self.art is None:
            return
        if self._drag_origin is not None and event.x is not None:
            start_px, (x0, x1) = self._drag_origin
            units_per_px = (x1 - x0) / max(self.ax.bbox.width, 1)
            shift = (event.x - start_px) * units_per_px
            self.ax.set_xlim(x0 - shift, x1 - shift)
            self._refresh_labels()
            self._full_draw()
            return
        if event.inaxes is not self.ax or event.xdata is None:
            QToolTip.hideText()
            return
        text = lookup_segment(self.art, event.xdata, event.ydata)
        if text:
            QToolTip.showText(QCursor.pos(), text, self.canvas)
        else:
            QToolTip.hideText()

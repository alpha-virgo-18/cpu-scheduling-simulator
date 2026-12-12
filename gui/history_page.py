"""Simulation History: browse, open, delete and compare saved simulations (SQLite)."""
from __future__ import annotations

from PySide6.QtWidgets import QAbstractItemView, QHBoxLayout

from core.metrics import METRIC_DEFINITIONS, best_values, format_metric
from core.scheduler import ALGORITHMS
from database.history import HistoryError
from gui.app_state import AppState
from gui.charts import ChartView
from gui.theme import Icons, palette
from gui.widgets import (BasePage, Card, NumericItem, button, confirm, highlight_item, label,
                         make_table, set_table_rows, show_error)
from visualization.performance_graph import draw_metric_comparison

MAX_COMPARE = 8  # matches the 8-slot categorical palette


class HistoryPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Simulation History",
                         "Your saved runs, private to your account (stored in cpu_scheduler.db).")
        self.state = state
        self.header.add_action(button("Refresh", self.refresh, icon=Icons.RESET))
        self.clear_btn = self.header.add_action(button("Clear My History", self._clear_all, icon=Icons.DELETE,
                                                       variant="danger"))

        self.guest_card = Card("You are using the simulator as a guest")
        self.guest_card.add(label("Guest simulations are not saved. Sign in or create a free "
                                  "local account to keep a private history of your runs, "
                                  "reopen them later and compare them.", "muted", wrap=True))
        sign_in_row = QHBoxLayout()
        sign_in_row.addWidget(button("Sign In or Create Account", self._go_sign_in,
                                     variant="primary", icon=Icons.CONTACT))
        sign_in_row.addStretch(1)
        self.guest_card.add(sign_in_row)
        self.body.addWidget(self.guest_card)

        card = self.saved_card = Card("Saved simulations",
                                      "Select one to open or delete; select 2–8 to compare.")
        actions = QHBoxLayout()
        actions.addWidget(button("Open", self._open, variant="primary", icon=Icons.SIMULATION))
        actions.addWidget(button("Compare Selected", self._compare, icon=Icons.COMPARE))
        actions.addWidget(button("Delete", self._delete, variant="danger", icon=Icons.DELETE))
        actions.addStretch(1)
        self.count_label = label("", "muted")
        actions.addWidget(self.count_label)
        card.add(actions)
        self.table = make_table(["ID", "Date & time", "Algorithm", "Processes", "Settings",
                                 "Avg WT", "Avg TAT", "Avg RT", "CPU %", "Switches"],
                                selection=QAbstractItemView.ExtendedSelection,
                                fit_columns=[1, 2])
        self.table.setSortingEnabled(True)
        self.table.setMinimumHeight(320)
        self.table.cellDoubleClicked.connect(lambda *_: self._open())
        card.add(self.table)
        self.body.addWidget(card)

        self.compare_card = Card("Comparison of selected runs")
        self.compare_table = make_table(["Run"] + [lbl for _a, lbl, _u, _l in METRIC_DEFINITIONS],
                                        fit_columns=[0])
        self.compare_table.setMinimumHeight(200)
        self.compare_card.add(self.compare_table)
        self.compare_chart = ChartView(self._draw_compare, height=480)
        self.compare_card.add(self.compare_chart)
        self.compare_card.add(label("Runs may use different workloads or settings — compare "
                                    "like with like before drawing conclusions.", "small",
                                    wrap=True))
        self.compare_card.hide()
        self.body.addWidget(self.compare_card)
        self.body.addStretch(1)
        self._compared: list = []

        state.history_changed.connect(self.refresh)
        state.user_changed.connect(self.refresh)
        self.refresh()

    def on_page_shown(self) -> None:
        self.refresh()

    def apply_theme(self, theme_name: str) -> None:
        if self._compared:
            self._fill_compare()

    def refresh(self) -> None:
        guest = self.state.user is None
        self.guest_card.setVisible(guest)
        self.saved_card.setVisible(not guest)
        self.clear_btn.setEnabled(not guest)
        if guest or self.state.history is None:
            set_table_rows(self.table, [])
            self.count_label.setText("Not saved in guest sessions." if guest
                                     else "History database unavailable.")
            return
        entries = self.state.history_entries()
        set_table_rows(self.table, [
            [e.id, e.created_at.replace("T", " "), e.algorithm_name, e.process_count,
             e.settings_text, e.avg_waiting_time, e.avg_turnaround_time, e.avg_response_time,
             e.cpu_utilization, e.context_switches] for e in entries])
        self.count_label.setText(f"{len(entries)} saved simulation(s)")

    def _go_sign_in(self) -> None:
        self.window().sign_out()  # leaves the guest session (asks first if work would be lost)

    def _selected_ids(self) -> list[int]:
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return [int(self.table.item(r, 0).text()) for r in rows]

    def _open(self) -> None:
        ids = self._selected_ids()
        if len(ids) != 1:
            show_error(self, "Open simulation", "Select exactly one simulation to open.")
            return
        try:
            result = self.state.open_history_entry(ids[0])
        except HistoryError as exc:
            show_error(self, "Cannot open simulation", exc)
            return
        self.state.set_algorithm(result.algorithm_key)
        self.state.navigate_requested.emit("simulation")

    def _delete(self) -> None:
        ids = self._selected_ids()
        if not ids:
            show_error(self, "Delete", "Select one or more simulations to delete.")
            return
        listing = ", ".join(f"#{i}" for i in ids[:10]) + ("…" if len(ids) > 10 else "")
        if not confirm(self, "Delete history entries",
                       f"Permanently delete simulation {listing}? This cannot be undone."):
            return
        self.compare_card.hide()
        self._compared = []
        try:
            deleted = self.state.delete_history(ids)
        except HistoryError as exc:
            show_error(self, "Delete failed", exc)
            return
        self.state.notify.emit(f"Deleted {deleted} simulation(s).")

    def _clear_all(self) -> None:
        if self.state.history_count() == 0:
            self.state.hint.emit("There are no saved simulations to delete.")
            return
        if confirm(self, "Clear my history", "Delete all of your saved simulations? Other "
                   "accounts are not affected. This cannot be undone.",
                   ok_text="Delete All"):
            self.compare_card.hide()
            self._compared = []
            try:
                self.state.clear_history()
            except HistoryError as exc:
                show_error(self, "Clear history failed", exc)
                return
            self.state.notify.emit("History cleared.")

    def _compare(self) -> None:
        ids = self._selected_ids()
        if not 2 <= len(ids) <= MAX_COMPARE:
            show_error(self, "Compare", f"Select between 2 and {MAX_COMPARE} simulations "
                                        "(Ctrl+click or Shift+click).")
            return
        try:
            self._compared = [(sim_id, self.state.load_history(sim_id)) for sim_id in ids]
        except HistoryError as exc:
            show_error(self, "Compare", exc)
            return
        self._fill_compare()
        self.compare_card.show()

    def _labels(self) -> list[str]:
        return [f"#{i} {ALGORITHMS[r.algorithm_key].short_name}" if r.algorithm_key in ALGORITHMS
                else f"#{i}" for i, r in self._compared]

    def _fill_compare(self) -> None:
        pal = palette(self.state.settings.theme)
        metrics = {str(i): r.metrics for i, r in self._compared}
        winners = best_values(metrics)
        rows = []
        for (sim_id, r), name in zip(self._compared, self._labels()):
            row: list = [name]
            for attr, _l, _u, _low in METRIC_DEFINITIONS:
                value = getattr(r.metrics, attr)
                item = NumericItem(value, format_metric(attr, value))
                if str(sim_id) in winners[attr]:
                    highlight_item(item, pal.success)
                row.append(item)
            rows.append(row)
        set_table_rows(self.compare_table, rows)
        self.compare_chart.redraw()

    def _draw_compare(self, fig, theme) -> None:
        if not self._compared:
            fig.clear()
            return
        ids = [str(i) for i, _r in self._compared]
        winners = best_values({str(i): r.metrics for i, r in self._compared})
        draw_metric_comparison(fig, self._labels(), [r.metrics for _i, r in self._compared],
                               theme, {a: {ids.index(k) for k in ks} for a, ks in winners.items()})

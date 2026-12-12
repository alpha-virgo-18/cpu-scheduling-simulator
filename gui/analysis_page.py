"""Performance Analysis: metrics, per-process charts and observations for a chosen simulation."""
from __future__ import annotations

from PySide6.QtWidgets import QComboBox, QHBoxLayout

from core.analysis import observations, threshold_text
from core.metrics import starving_processes
from core.models import ScheduleResult
from core.scheduler import ALGORITHMS
from database.history import HistoryError
from gui.app_state import AppState
from gui.charts import ChartView
from gui.export_actions import export_button
from gui.theme import Icons, palette
from gui.widgets import (BasePage, Card, NumericItem, ResponsiveGrid, StatCard, button,
                         highlight_item, label, make_table, set_table_rows, show_error)
from visualization.performance_graph import (draw_cpu_breakdown, draw_process_times,
                                             draw_response_times, empty_message)

CURRENT = "current"


class AnalysisPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Performance Analysis",
                         "Metrics and process-level comparison for the selected simulation.")
        self.state = state
        self.result: ScheduleResult | None = None
        self.selector = QComboBox()
        self.selector.setMinimumWidth(320)
        self.selector.currentIndexChanged.connect(self._on_select)
        self.header.add_action(label("Simulation", "muted"))
        self.header.add_action(self.selector)
        self.header.add_action(button("", self._populate_selector, icon=Icons.RESET,
                                      tooltip="Refresh the list of simulations"))
        self.header.add_action(export_button(
            self, lambda: self.result, state.notify.emit,
            lambda: self.state.settings.starvation_threshold))

        self.info = label("", "banner", wrap=True)
        self.body.addWidget(self.info)

        self.tiles = {
            "avg_waiting_time": StatCard("Average Waiting Time", Icons.TIMER, "Σ(TAT − BT) / n"),
            "avg_turnaround_time": StatCard("Average Turnaround Time", Icons.HISTORY,
                                            "Σ(CT − AT) / n"),
            "avg_response_time": StatCard("Average Response Time", Icons.PLAY,
                                          "Σ(first start − AT) / n"),
            "cpu_utilization": StatCard("CPU Utilization", Icons.CPU, "busy / total × 100"),
            "throughput": StatCard("Throughput", Icons.ANALYSIS, "processes per time unit"),
            "idle_time": StatCard("Total Idle Time", Icons.PAUSE, "no process ready"),
            "context_switches": StatCard("Context Switches", Icons.COMPARE,
                                         "process → different process"),
            "total_time": StatCard("Total Time", Icons.TIMER, "last completion time"),
        }
        self.tiles_grid = ResponsiveGrid(list(self.tiles.values()), min_column_width=190,
                                         max_columns=4)
        self.body.addWidget(self.tiles_grid)

        fair_card = self.fair_card = Card("Fairness and starvation",
                         "Averages hide the processes that suffer most. These measures show how "
                         "evenly the waiting was shared.", icon=Icons.FAIRNESS)
        self.fair_tiles = {
            "max_waiting_time": StatCard("Longest Wait", Icons.TIMER, "worst-off process"),
            "waiting_time_stdev": StatCard("Waiting Time Spread", Icons.ANALYSIS,
                                           "standard deviation of WT"),
            "avg_normalized_turnaround": StatCard("Avg Normalized TAT", Icons.HISTORY,
                                                  "TAT ÷ burst (1 = never waited)"),
            "jain_fairness": StatCard("Jain's Fairness Index", Icons.FAIRNESS,
                                      "1 = slowed down equally"),
        }
        fair_card.add(ResponsiveGrid(list(self.fair_tiles.values()), min_column_width=190,
                                     max_columns=4))
        self.starving_label = label("", "muted", wrap=True)
        fair_card.add(self.starving_label)
        self.body.addWidget(fair_card)

        times_card = Card("Waiting vs turnaround time per process",
                          "Each bar is the turnaround time: coloured part = execution (burst), "
                          "grey part = waiting.")
        self.times_chart = ChartView(self._draw_times, height=300)
        times_card.add(self.times_chart)
        self.body.addWidget(times_card)

        row = QHBoxLayout()
        row.setSpacing(16)
        resp_card = Card("Response time per process")
        self.resp_chart = ChartView(self._draw_response, height=250)
        resp_card.add(self.resp_chart)
        row.addWidget(resp_card, 1)
        cpu_card = Card("CPU time breakdown", "Busy (useful work) vs context-switch overhead vs idle, as % of total time")
        self.cpu_chart = ChartView(self._draw_cpu, height=250)
        cpu_card.add(self.cpu_chart)
        row.addWidget(cpu_card, 1)
        self.body.addLayout(row)

        table_card = Card("Per-process results")
        self.table = make_table(["PID", "Name", "Arrival", "Burst", "Priority", "First start",
                                 "Completion", "Turnaround", "Waiting", "Response", "TAT ÷ BT"],
                                fit_columns=[1])
        self.table.setSortingEnabled(True)
        self.table.setMinimumHeight(240)
        table_card.add(self.table)
        self.body.addWidget(table_card)

        obs_card = Card("Observations", "Generated from the numbers above",
                        icon=Icons.LIGHTBULB)
        self.obs_label = label("", wrap=True, selectable=True)
        obs_card.add(self.obs_label)
        self.body.addWidget(obs_card)

        state.result_changed.connect(self._on_result_changed)
        state.starvation_changed.connect(self.refresh)
        state.history_changed.connect(self._populate_selector)
        self._populate_selector()

    # ------------------------------------------------------------------ selection
    def on_page_shown(self) -> None:
        self._populate_selector()

    def apply_theme(self, theme_name: str) -> None:
        for chart in (self.times_chart, self.resp_chart, self.cpu_chart):
            chart.redraw()

    def _on_result_changed(self) -> None:
        self._populate_selector()
        self.selector.setCurrentIndex(0)
        self._on_select()

    def _populate_selector(self) -> None:
        previous = self.selector.currentData()
        self.selector.blockSignals(True)
        self.selector.clear()
        current = self.state.current_result
        if current is not None:
            saved = f" (saved #{self.state.current_result_id})" if self.state.current_result_id else ""
            self.selector.addItem(f"Current: {current.algorithm_name}{saved}", CURRENT)
        for e in self.state.history_entries(limit=50):
            if e.id == self.state.current_result_id:
                continue
            self.selector.addItem(f"#{e.id} · {e.algorithm_name} · {e.process_count} procs · "
                                  f"{e.created_at.replace('T', ' ')}", e.id)
        index = self.selector.findData(previous) if previous is not None else 0
        self.selector.setCurrentIndex(max(index, 0))
        self.selector.blockSignals(False)
        self._on_select()

    def _on_select(self) -> None:
        key = self.selector.currentData()
        if key is None:
            self.result = None
        elif key == CURRENT:
            self.result = self.state.current_result
        else:
            try:
                self.result = self.state.load_history(int(key))
            except HistoryError as exc:
                show_error(self, "Cannot load simulation", exc)
                self.result = None
        self.refresh()

    # ------------------------------------------------------------------ view
    def refresh(self) -> None:
        r = self.result
        if r is None:
            self.info.setText("No simulation selected. Run one from the Simulation page or open "
                              "a saved run from Simulation History.")
            for tile in list(self.tiles.values()) + list(self.fair_tiles.values()):
                tile.set_value("—")
            self.starving_label.setText("")
            set_table_rows(self.table, [])
            self.obs_label.setText("")
        else:
            cfg = r.config
            settings = []
            if r.algorithm_key == "rr":
                settings.append(f"quantum {cfg.time_quantum}")
            if r.algorithm_key == "mlfq":
                settings.append(cfg.mlfq_text())
            if r.algorithm_key in ("priority_np", "priority_p"):
                settings.append(cfg.aging_text())
            settings.append(f"switch cost {cfg.context_switch_cost}" if cfg.context_switch_enabled
                            else "no switch overhead")
            self.info.setText(
                f"<b>{r.algorithm_name}</b> · {len(r.processes)} processes · "
                + " · ".join(settings)
                + f" · {ALGORITHMS[r.algorithm_key].summary if r.algorithm_key in ALGORITHMS else ''}")
            m = r.metrics
            self.tiles["avg_waiting_time"].set_value(f"{m.avg_waiting_time:.2f}")
            self.tiles["avg_turnaround_time"].set_value(f"{m.avg_turnaround_time:.2f}")
            self.tiles["avg_response_time"].set_value(f"{m.avg_response_time:.2f}")
            self.tiles["cpu_utilization"].set_value(f"{m.cpu_utilization:.2f}%")
            self.tiles["throughput"].set_value(f"{m.throughput:.4f}")
            self.tiles["idle_time"].set_value(str(m.idle_time),
                                              f"{m.idle_time / m.total_time * 100:.1f}% of total time")
            self.tiles["context_switches"].set_value(
                str(m.context_switches),
                f"overhead {m.overhead_time} units" if m.overhead_time else "no overhead time")
            self.tiles["total_time"].set_value(str(m.total_time),
                                               f"busy {m.busy_time} · idle {m.idle_time} · "
                                               f"overhead {m.overhead_time}")
            self.fair_tiles["max_waiting_time"].set_value(str(m.max_waiting_time))
            self.fair_tiles["waiting_time_stdev"].set_value(f"{m.waiting_time_stdev:.2f}")
            self.fair_tiles["avg_normalized_turnaround"].set_value(
                f"{m.avg_normalized_turnaround:.2f}×",
                f"worst {m.max_normalized_turnaround:.2f}× · TAT ÷ burst")
            self.fair_tiles["jain_fairness"].set_value(f"{m.jain_fairness:.3f}")
            setting = self.state.settings.starvation_threshold
            threshold = self.state.starvation_threshold(r)
            flagged = set(starving_processes(r.process_results, threshold))
            if flagged:
                self.starving_label.setText(
                    f"⚠ Possible starvation: {len(flagged)} process"
                    f"{'es' if len(flagged) != 1 else ''} waited longer than "
                    f"{threshold_text(threshold, setting)} — marked ⚠ in the table below. "
                    "Change the threshold on the Scheduling Algorithms page.")
            else:
                self.starving_label.setText(
                    f"No process waited longer than {threshold_text(threshold, setting)}.")
            warn = palette(self.state.settings.theme).warning
            rows = []
            for x in r.process_results:
                waiting = NumericItem(x.waiting_time, (f"⚠ {x.waiting_time}" if x.pid in flagged
                                                       else str(x.waiting_time)))
                if x.pid in flagged:
                    highlight_item(waiting, warn)
                rows.append([x.pid, x.name or "—", x.arrival_time, x.burst_time, x.priority,
                             x.first_start_time, x.completion_time, x.turnaround_time, waiting,
                             x.response_time,
                             NumericItem(x.normalized_turnaround,
                                         f"{x.normalized_turnaround:.2f}")])
            set_table_rows(self.table, rows)
            self.obs_label.setText("\n".join(f"•  {note}" for note in observations(r, setting)))
        for chart in (self.times_chart, self.resp_chart, self.cpu_chart):
            chart.redraw()

    def _draw_times(self, fig, theme) -> None:
        fig.clear()
        ax = fig.add_subplot(111)
        if self.result is None:
            empty_message(ax, theme, "No simulation selected.")
        else:
            draw_process_times(ax, self.result, theme, title=None)

    def _draw_response(self, fig, theme) -> None:
        fig.clear()
        ax = fig.add_subplot(111)
        if self.result is None:
            empty_message(ax, theme, "No simulation selected.")
        else:
            draw_response_times(ax, self.result, theme, title=None)

    def _draw_cpu(self, fig, theme) -> None:
        fig.clear()
        ax = fig.add_subplot(111)
        if self.result is None:
            empty_message(ax, theme, "No simulation selected.")
        else:
            draw_cpu_breakdown(ax, self.result.metrics, theme, show_title=False)

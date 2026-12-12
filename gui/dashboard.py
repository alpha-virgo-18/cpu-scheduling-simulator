"""Dashboard: workload summary, latest results, trends, quick actions and host monitor."""
from __future__ import annotations

import psutil
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from core.process import sample_processes
from core.scheduler import ALGORITHMS
from database.history import HistoryError
from gui.app_state import AppState
from gui.charts import ChartView
from gui.process_page import confirm_replace
from gui.theme import Icons
from gui.widgets import (BasePage, Card, ResponsiveGrid, StatCard, button, label, make_table,
                         set_table_rows, show_error)
from visualization.performance_graph import draw_history_trend, draw_process_distribution


class DashboardPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Dashboard", "Overview of the current workload and your latest simulations.")
        self.state = state
        self.header.add_action(button("Create New Simulation", self._new_simulation,
                                      variant="primary", icon=Icons.SIMULATION))

        # KPI tiles -------------------------------------------------------------
        self.tile_processes = StatCard("Total Processes", Icons.PROCESSES)
        self.tile_algorithm = StatCard("Selected Algorithm", Icons.ALGORITHMS)
        self.tile_wt = StatCard("Avg Waiting Time", Icons.TIMER)
        self.tile_tat = StatCard("Avg Turnaround Time", Icons.HISTORY)
        self.tile_util = StatCard("CPU Utilization", Icons.CPU)
        self.tile_runs = StatCard("Total Simulation Runs", Icons.ANALYSIS)
        self.tiles = ResponsiveGrid((self.tile_processes, self.tile_algorithm, self.tile_wt,
                                     self.tile_tat, self.tile_util, self.tile_runs),
                                    min_column_width=175, max_columns=6)
        self.body.addWidget(self.tiles)

        # Trend chart + quick actions -------------------------------------------
        row1 = QHBoxLayout()
        row1.setSpacing(16)
        self.trend_card = Card("CPU Performance — recent runs",
                               "Average waiting and turnaround time of the last 10 saved simulations")
        self.trend_chart = ChartView(self._draw_trend, height=250)
        self.trend_card.add(self.trend_chart)
        row1.addWidget(self.trend_card, 2)

        side = QVBoxLayout()
        side.setSpacing(16)
        actions = Card("Quick Actions")
        actions.add(button("Create New Simulation", self._new_simulation, variant="primary",
                           icon=Icons.SIMULATION))
        actions.add(button("Manage Processes", lambda: state.navigate_requested.emit("processes"),
                           icon=Icons.PROCESSES))
        actions.add(button("Compare Algorithms", lambda: state.navigate_requested.emit("battle"),
                           icon=Icons.BATTLE))
        actions.add(button("Load Sample Dataset", self._load_sample, icon=Icons.DOCUMENT))
        side.addWidget(actions)

        self.host_card = Card("Host System (live)", icon=Icons.MONITOR, subtitle=
                              "Real readings of this computer via psutil — not part of the simulation.")
        self.host_cpu = label("CPU: —")
        self.host_ram = label("Memory: —")
        self.host_cores = label("Cores: —", "small")
        for w in (self.host_cpu, self.host_ram, self.host_cores):
            self.host_card.add(w)
        side.addWidget(self.host_card)
        side.addStretch(1)
        row1.addLayout(side, 1)
        self.body.addLayout(row1)

        # Distribution + recent history ----------------------------------------
        row2 = QHBoxLayout()
        row2.setSpacing(16)
        dist = Card("Process Distribution", "Burst time of each process in the current workload")
        self.dist_chart = ChartView(self._draw_distribution, height=250)
        dist.add(self.dist_chart)
        row2.addWidget(dist, 1)
        recent = Card("Recent Simulation History", "Latest saved runs (double-click to open)")
        self.recent_table = make_table(["#", "Algorithm", "Procs", "Avg WT", "Avg TAT", "CPU %"])
        self.recent_table.setMinimumHeight(250)
        self.recent_table.cellDoubleClicked.connect(self._open_recent)
        recent.add(self.recent_table)
        row2.addWidget(recent, 1)
        self.body.addLayout(row2)
        self.body.addStretch(1)

        self._host_timer = QTimer(self)
        self._host_timer.setInterval(2000)
        self._host_timer.timeout.connect(self._update_host)
        psutil.cpu_percent(interval=None)  # prime the counter (first call returns 0.0)

        for signal in (state.processes_changed, state.result_changed, state.history_changed,
                       state.algorithm_changed):
            signal.connect(self.refresh)
        state.user_changed.connect(self._update_greeting)
        self._update_greeting()
        self.refresh()

    # ------------------------------------------------------------------ refresh
    def _update_greeting(self) -> None:
        user = self.state.user
        if user is not None:
            # A first sign-in has no previous login time: "Welcome", later "Welcome back".
            greeting = "Welcome back" if user.last_login_at else "Welcome"
            self.header.title_label.setText(f"{greeting}, {user.first_name}")
            self.header.subtitle_label.setText("Here is your workload and your latest "
                                               "simulations.")
        else:
            self.header.title_label.setText("Welcome, guest")
            self.header.subtitle_label.setText("Guest session — simulations are not saved. "
                                               "Sign in to keep a personal history.")

    def on_page_shown(self) -> None:
        self.refresh()
        self._update_host()
        self._host_timer.start()

    def hideEvent(self, event):  # noqa: N802
        self._host_timer.stop()
        super().hideEvent(event)

    def apply_theme(self, theme_name: str) -> None:
        self.trend_chart.redraw()
        self.dist_chart.redraw()

    def refresh(self) -> None:
        s = self.state
        n = len(s.processes)
        total_burst = sum(p.burst_time for p in s.processes)
        self.tile_processes.set_value(str(n), f"Total burst {total_burst} units" if n else
                                      "Add processes to begin")
        info = ALGORITHMS[s.algorithm_key]
        self.tile_algorithm.set_value(info.short_name, info.name)
        result = s.current_result
        if result is not None:
            m = result.metrics
            caption = f"Latest run · {ALGORITHMS[result.algorithm_key].short_name}"
            self.tile_wt.set_value(f"{m.avg_waiting_time:.2f}", caption)
            self.tile_tat.set_value(f"{m.avg_turnaround_time:.2f}", caption)
            self.tile_util.set_value(f"{m.cpu_utilization:.1f}%",
                                     f"Busy {m.busy_time} of {m.total_time} units")
        else:
            for tile in (self.tile_wt, self.tile_tat, self.tile_util):
                tile.set_value("—", "No simulation yet")
        entries = s.history_entries(limit=10)
        if s.user is None:
            self.tile_runs.set_value("—", "Sign in to save runs")
        elif s.history is None:
            self.tile_runs.set_value("—", "History unavailable")
        else:
            self.tile_runs.set_value(str(s.history_count()), "Saved to your account")
        set_table_rows(self.recent_table, [
            [e.id, ALGORITHMS[e.algorithm_key].short_name if e.algorithm_key in ALGORITHMS
             else e.algorithm_name, e.process_count, e.avg_waiting_time, e.avg_turnaround_time,
             e.cpu_utilization] for e in entries[:6]])
        self._entries = list(reversed(entries))
        self.trend_chart.redraw()
        self.dist_chart.redraw()

    # ------------------------------------------------------------------ charts
    def _draw_trend(self, fig, theme) -> None:
        fig.clear()
        ax = fig.add_subplot(111)
        entries = getattr(self, "_entries", [])
        labels = [f"#{e.id} {ALGORITHMS[e.algorithm_key].short_name}"
                  if e.algorithm_key in ALGORITHMS else f"#{e.id}" for e in entries]
        draw_history_trend(ax, labels, [e.avg_waiting_time for e in entries],
                           [e.avg_turnaround_time for e in entries], theme)

    def _draw_distribution(self, fig, theme) -> None:
        fig.clear()
        draw_process_distribution(fig.add_subplot(111), self.state.processes, theme)

    # ------------------------------------------------------------------ actions
    def _update_host(self) -> None:
        try:
            cpu = psutil.cpu_percent(interval=None)
            mem = psutil.virtual_memory()
            logical = psutil.cpu_count(logical=True)
            physical = psutil.cpu_count(logical=False)
        except (psutil.Error, OSError) as exc:
            self.host_cpu.setText(f"Host readings unavailable: {exc}")
            return
        self.host_cpu.setText(f"CPU usage: {cpu:.0f}%")
        self.host_ram.setText(f"Memory: {mem.percent:.0f}% of {mem.total / 2**30:.1f} GB")
        self.host_cores.setText(f"{physical or '?'} physical / {logical or '?'} logical cores")

    def _new_simulation(self) -> None:
        target = "algorithms" if self.state.processes else "processes"
        if not self.state.processes:
            self.state.hint.emit("Add processes first, then choose an algorithm.")
        self.state.navigate_requested.emit(target)

    def _load_sample(self) -> None:
        if confirm_replace(self, self.state, "the classic 4-process sample"):
            self.state.set_processes(sample_processes())
            self.state.notify.emit("Loaded the classic 4-process sample dataset.")

    def _open_recent(self, row: int, _col: int) -> None:
        item = self.recent_table.item(row, 0)
        if item is None:
            return
        try:
            self.state.open_history_entry(int(item.text()))
        except HistoryError as exc:
            show_error(self, "Cannot open simulation", exc)
            return
        self.state.navigate_requested.emit("simulation")

"""Simulation: Gantt chart + interactive QTimer-driven playback of the schedule.

All state shown here comes from core.simulation.SimulationPlayer, which derives
the system state at time t from the finished schedule, so stepping backwards is
exact. Playback never blocks the GUI thread (QTimer, no sleep).
"""
from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFontMetrics
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QGridLayout, QHBoxLayout,
                               QListWidget, QListWidgetItem, QSlider, QTableWidgetItem)

from core.analysis import threshold_text
from core.invariants import verify_schedule
from core.metrics import starving_processes
from core.models import ProcessState, natural_key
from core.process import MAX_MLFQ_LEVELS
from core.process import ValidationError
from core.scheduler import ALGORITHMS
from core.simulation import SimulationPlayer
from database.history import HistoryError
from gui.app_state import AppState
from gui.charts import GanttChartWidget, current_chart_theme
from gui.export_actions import export_button
from gui.theme import Icons, palette
from gui.widgets import (BasePage, Card, ChipRow, ProgressDelegate, ResponsiveGrid, StatCard,
                         button, label, make_table, show_error)
from visualization.chart_theme import ProcessColorMap

SPEEDS = [("0.5×", 0.5), ("1×", 1.0), ("2×", 2.0), ("4×", 4.0), ("8×", 8.0), ("16×", 16.0)]
MAX_LOG_LINES = 120
# State table columns
COL_PID, COL_STATE, COL_EXTRA, COL_ARRIVAL, COL_BURST, COL_EXECUTED, COL_REMAINING, \
    COL_PROGRESS = range(8)


class SimulationPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Simulation", "Run an algorithm, inspect its Gantt chart and replay "
                                       "the schedule step by step.")
        self.state = state
        self.player: SimulationPlayer | None = None
        self.colors: ProcessColorMap | None = None
        self.t = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)

        self.algo_combo = QComboBox()
        for info in ALGORITHMS.values():
            self.algo_combo.addItem(info.name, info.key)
        self.algo_combo.currentIndexChanged.connect(
            lambda: state.set_algorithm(self.algo_combo.currentData()))
        self.header.add_action(self.algo_combo)
        self.header.add_action(button("Run", self._run, variant="primary", icon=Icons.PLAY))
        self.save_btn = button("Save to History", self._save, icon=Icons.SAVE)
        self.header.add_action(self.save_btn)
        self.export_btn = self.header.add_action(
            export_button(self, lambda: state.current_result, state.notify.emit,
                          lambda: state.settings.starvation_threshold))

        self.summary = label("No simulation yet. Add processes and press Run.", "banner", wrap=True)
        self.body.addWidget(self.summary)

        # ---------------- Gantt
        gantt_card = self.gantt_card = Card("Gantt Chart")
        self.gantt = GanttChartWidget(state.settings.show_time_labels,
                                      state.settings.show_process_rows)
        gantt_card.add(self.gantt)
        self.body.addWidget(gantt_card)

        # ---------------- playback controls
        play_card = self.playback_card = Card("Playback")
        controls = QHBoxLayout()
        controls.setSpacing(6)
        self.reset_btn = button("", self.reset, icon=Icons.RESET, tooltip="Reset to t = 0")
        self.prev_btn = button("", self.step_back, icon=Icons.PREV, tooltip="Previous step")
        self.play_btn = button("Play", self.toggle_play, variant="primary", icon=Icons.PLAY)
        self.play_btn.setMinimumWidth(110)
        self.next_btn = button("", self.step_forward, icon=Icons.NEXT, tooltip="Next step")
        self.end_btn = button("End", self.skip_to_end, icon=Icons.FAST_FORWARD,
                              tooltip="Jump to the end of the schedule")
        self.step_mode = QComboBox()
        self.step_mode.addItem("Step: 1 time unit", "unit")
        self.step_mode.addItem("Step: next event", "event")
        self.speed = QComboBox()
        for text, value in SPEEDS:
            self.speed.addItem(f"Speed {text}", value)
        idx = min(range(len(SPEEDS)), key=lambda i: abs(SPEEDS[i][1] - state.settings.playback_speed))
        self.speed.setCurrentIndex(idx)
        self.speed.currentIndexChanged.connect(self._apply_speed)
        for w in (self.reset_btn, self.prev_btn, self.play_btn, self.next_btn, self.end_btn):
            controls.addWidget(w)
        controls.addSpacing(10)
        controls.addWidget(self.step_mode)
        controls.addWidget(self.speed)
        controls.addStretch(1)
        play_card.add(controls)
        timeline = QHBoxLayout()  # second row: scrubber + current time (fits narrow windows)
        timeline.setSpacing(12)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.valueChanged.connect(self._on_slider)
        timeline.addWidget(self.slider, 1)
        self.time_label = label("t = 0", "big-time")
        self.time_label.setMinimumWidth(150)
        self.time_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        timeline.addWidget(self.time_label)
        play_card.add(timeline)
        self.body.addWidget(play_card)

        # ---------------- live state
        state_row = QHBoxLayout()
        state_row.setSpacing(16)
        cpu_card = Card("CPU")
        self.cpu_title = label("—", "stat-value")
        self.cpu_title.setObjectName("CpuTitle")
        self.cpu_title.setTextFormat(Qt.PlainText)
        self.cpu_detail = label("", "muted", wrap=True)
        cpu_card.add(self.cpu_title)
        cpu_card.add(self.cpu_detail)
        state_row.addWidget(cpu_card, 1)
        queues = Card("Queues")
        grid = QGridLayout()
        grid.setVerticalSpacing(8)
        grid.setHorizontalSpacing(12)
        self.ready_row = ChipRow("empty")
        self.completed_row = ChipRow("none yet")
        self.new_row = ChipRow("all arrived")
        self.ready_name = label("Ready queue", "stat-label")
        # MLFQ: one row per queue level instead of the single ready queue.
        self.level_rows = [ChipRow("empty") for _ in range(MAX_MLFQ_LEVELS)]
        self.level_names = [label(f"Q{i}", "stat-label") for i in range(MAX_MLFQ_LEVELS)]
        rows = ([(self.ready_name, self.ready_row)] + list(zip(self.level_names, self.level_rows))
                + [(label("Completed", "stat-label"), self.completed_row),
                   (label("Not yet arrived (New)", "stat-label"), self.new_row)])
        for r, (name, row) in enumerate(rows):
            grid.addWidget(name, r, 0)
            grid.addWidget(row, r, 1)
        grid.setColumnStretch(1, 1)
        queues.add(grid)
        self.queue_note = label("", "small", wrap=True)
        queues.add(self.queue_note)
        self._show_levels(0)
        state_row.addWidget(queues, 2)
        self.body.addLayout(state_row)

        detail_row = QHBoxLayout()
        detail_row.setSpacing(16)
        proc_card = Card("Process states", "New → Ready → Running → Completed. Waiting for the "
                                           "CPU means Ready (not blocked).")
        self.state_table = make_table(["PID", "State", "Level", "Arrival", "Burst", "Executed",
                                       "Remaining", "Progress"])
        # Fixed width that fits the longest state text. (Resize-to-contents would re-measure
        # every row on every playback step, which is slow for hundreds of processes.)
        bold = self.state_table.font()
        bold.setBold(True)
        state_width = QFontMetrics(bold).horizontalAdvance("Ready (waiting for CPU)") + 28
        self.state_table.set_fixed_width(COL_STATE, state_width)
        self.state_table.setSelectionMode(QAbstractItemView.NoSelection)
        self.state_table.setFocusPolicy(Qt.NoFocus)
        self.state_table.setItemDelegateForColumn(COL_PROGRESS, ProgressDelegate(
            self._progress_colors, self.state_table))
        self.state_table.setColumnHidden(COL_EXTRA, True)
        self.state_table.setMinimumHeight(260)
        proc_card.add(self.state_table)
        detail_row.addWidget(proc_card, 3)
        log_card = Card("State transitions", "Events up to the current time")
        self.log = QListWidget()
        self.log.setMinimumHeight(260)
        log_card.add(self.log)
        detail_row.addWidget(log_card, 2)
        self.body.addLayout(detail_row)

        # ---------------- metrics
        metrics_card = Card("Results")
        self.tiles = {
            "avg_waiting_time": StatCard("Avg Waiting"),
            "avg_turnaround_time": StatCard("Avg Turnaround"),
            "avg_response_time": StatCard("Avg Response"),
            "cpu_utilization": StatCard("CPU Utilization"),
            "throughput": StatCard("Throughput"),
            "context_switches": StatCard("Context Switches"),
        }
        metrics_card.add(ResponsiveGrid(list(self.tiles.values()), min_column_width=150,
                                        max_columns=6, spacing=10))
        self.verify_label = label("", "success", wrap=True)
        metrics_card.add(self.verify_label)
        self.fairness_label = label("", "muted", wrap=True)
        metrics_card.add(self.fairness_label)
        nav = QHBoxLayout()
        nav.addWidget(button("Detailed Performance Analysis",
                             lambda: state.navigate_requested.emit("analysis"), icon=Icons.ANALYSIS))
        nav.addWidget(button("Compare All Algorithms",
                             lambda: state.navigate_requested.emit("battle"), icon=Icons.BATTLE))
        nav.addStretch(1)
        metrics_card.add(nav)
        self.body.addWidget(metrics_card)

        state.result_changed.connect(self._load_result)
        state.starvation_changed.connect(self._update_flags)
        state.algorithm_changed.connect(self._sync_algorithm)
        state.history_changed.connect(self._update_save_button)
        state.user_changed.connect(self._update_save_button)
        self._sync_algorithm()
        self._apply_speed()
        self._load_result()

    # ------------------------------------------------------------------ lifecycle
    def on_page_shown(self) -> None:
        self._sync_algorithm()

    def hideEvent(self, event):  # noqa: N802
        self.pause()  # stop the timer when the page is not visible
        super().hideEvent(event)

    def apply_theme(self, theme_name: str) -> None:
        if self.state.current_result is not None:
            self.colors = ProcessColorMap(self.state.current_result.processes,
                                          current_chart_theme())
        self.gantt.redraw()
        if self.player is not None:
            self._update_view()

    def _sync_algorithm(self) -> None:
        self.algo_combo.blockSignals(True)
        self.algo_combo.setCurrentIndex(self.algo_combo.findData(self.state.algorithm_key))
        self.algo_combo.blockSignals(False)

    def _update_save_button(self) -> None:
        saved = self.state.current_result_id is not None
        available = self.state.can_save_history
        self.save_btn.setEnabled(self.state.current_result is not None and not saved and available)
        self.save_btn.setText(f"{Icons.CHECK}  Saved #{self.state.current_result_id}" if saved
                              else f"{Icons.SAVE}  Save to History")
        if self.state.user is None:
            tip = "Sign in to save simulations to your personal history."
        elif self.state.history is None:
            tip = "The history database is not available, so runs cannot be saved."
        else:
            tip = ""
        self.save_btn.setToolTip(tip)

    # ------------------------------------------------------------------ results
    def _run(self) -> None:
        try:
            self.state.run_simulation(self.algo_combo.currentData())
        except ValidationError as exc:
            show_error(self, "Cannot run simulation", exc)

    def _save(self) -> None:
        try:
            sim_id = self.state.save_current_result()
        except HistoryError as exc:
            show_error(self, "Save failed", exc)
            return
        if sim_id is not None:
            self.state.notify.emit(f"Saved as simulation #{sim_id}.")
        self._update_save_button()

    def _load_result(self) -> None:
        self.pause()
        result = self.state.current_result
        self._update_save_button()
        if result is None:
            self.player = None
            self.gantt.set_result(None)
            self._set_controls_enabled(False)
            return
        self.player = SimulationPlayer(result)
        self.colors = ProcessColorMap(result.processes, current_chart_theme())
        cfg = result.config
        parts = [f"<b>{result.algorithm_name}</b> · {len(result.processes)} processes"]
        if result.algorithm_key == "rr":
            parts.append(f"quantum {cfg.time_quantum}")
        if result.algorithm_key == "mlfq":
            parts.append(cfg.mlfq_text())
        if ALGORITHMS[result.algorithm_key].uses_priority:
            parts.append(cfg.priority_order.label.lower())
            parts.append(cfg.aging_text())
        parts.append(f"context-switch cost {cfg.context_switch_cost}" if cfg.context_switch_enabled
                     else "no switch overhead")
        parts.append(f"total time {result.total_time}")
        self.summary.setText(" · ".join(parts))
        self._configure_for(result)
        self.gantt.set_result(result, self._flagged(result))
        self.slider.blockSignals(True)
        self.slider.setRange(0, result.total_time)
        self.slider.blockSignals(False)
        self._build_state_table()
        m = result.metrics
        for attr, tile in self.tiles.items():
            value = getattr(m, attr)
            text = {"cpu_utilization": f"{value:.1f}%", "throughput": f"{value:.3f}",
                    "context_switches": str(value)}.get(attr, f"{value:.2f}")
            tile.set_value(text)
        problems = verify_schedule(result)
        if problems:
            self.verify_label.setProperty("role", "error")
            self.verify_label.setText("⚠ Schedule check failed: " + "; ".join(problems[:3]))
        else:
            self.verify_label.setProperty("role", "success")
            self.verify_label.setText(
                f"{Icons.CHECK}  Verified: each process ran exactly its burst time, never before "
                "its arrival, no two processes overlapped, and all metrics match the timeline.")
        self.verify_label.style().unpolish(self.verify_label)
        self.verify_label.style().polish(self.verify_label)
        self._update_flags(redraw=False)
        self._set_controls_enabled(True)
        self.set_time(result.total_time)  # show the finished schedule first

    def _flagged(self, result) -> tuple[set[str], str]:
        """Possibly starving processes and the legend text explaining the flag."""
        threshold = self.state.starvation_threshold(result)
        flagged = set(starving_processes(result.process_results, threshold))
        return flagged, f"Waited longer than {threshold:.2f} units"

    def _update_flags(self, redraw: bool = True) -> None:
        result = self.state.current_result
        if result is None:
            self.fairness_label.setText("")
            return
        threshold = self.state.starvation_threshold(result)
        flagged = starving_processes(result.process_results, threshold)
        m = result.metrics
        text = (f"Fairness: Jain's index {m.jain_fairness:.3f} · longest wait "
                f"{m.max_waiting_time} · waiting-time std dev {m.waiting_time_stdev:.2f}. ")
        setting = self.state.settings.starvation_threshold
        if flagged:
            text += (f"⚠ Possible starvation: {', '.join(flagged[:8])}"
                     f"{'…' if len(flagged) > 8 else ''} waited longer than "
                     f"{threshold_text(threshold, setting)}.")
        else:
            text += f"No process waited longer than {threshold_text(threshold, setting)}."
        self.fairness_label.setText(text)
        if redraw:
            self.gantt.set_flags(*self._flagged(result))

    def _configure_for(self, result) -> None:
        """Columns and queue rows that depend on the algorithm (MLFQ levels, priorities)."""
        key = result.algorithm_key
        header = self.state_table.horizontalHeaderItem(COL_EXTRA)
        if key == "mlfq" and result.trace:
            header.setText("Level")
            self.state_table.setColumnHidden(COL_EXTRA, False)
            self._show_levels(len(result.config.mlfq_quanta))
            for i, name in enumerate(self.level_names[:len(result.config.mlfq_quanta)]):
                name.setText(result.config.mlfq_level_label(i))
            self.queue_note.setText("The CPU serves the highest non-empty level; each level is "
                                    "FIFO. A process preempted by a higher level waits at the "
                                    "front of its own level.")
        else:
            self._show_levels(0)
            prioritised = key in ("priority_np", "priority_p")
            header.setText("Priority (aged)" if prioritised and result.config.aging_enabled
                           else "Priority")
            self.state_table.setColumnHidden(COL_EXTRA, not prioritised)
            self.queue_note.setText("Ready queue is shown in the order the algorithm would pick "
                                    "from it (FIFO for FCFS/RR; by burst, remaining time or "
                                    + ("effective (aged) priority" if prioritised
                                       and result.config.aging_enabled else "priority")
                                    + " otherwise).")

    def _show_levels(self, levels: int) -> None:
        self.ready_name.setVisible(levels == 0)
        self.ready_row.setVisible(levels == 0)
        for i, (name, row) in enumerate(zip(self.level_names, self.level_rows)):
            name.setVisible(i < levels)
            row.setVisible(i < levels)

    def _set_controls_enabled(self, enabled: bool) -> None:
        for w in (self.reset_btn, self.prev_btn, self.play_btn, self.next_btn, self.end_btn,
                  self.slider, self.step_mode, self.speed):
            w.setEnabled(enabled)
        if not enabled:
            self.time_label.setText("t = —")
            self.cpu_title.setText("—")
            self.cpu_detail.setText("")
            for row in (self.ready_row, self.completed_row, self.new_row, *self.level_rows):
                row.set_items([])
            self.fairness_label.setText("")
            self.state_table.setRowCount(0)
            self.log.clear()
            for tile in self.tiles.values():
                tile.set_value("—")
            self.verify_label.setText("")

    # ------------------------------------------------------------------ playback
    def toggle_play(self) -> None:
        if self.timer.isActive():
            self.pause()
        else:
            self.play()

    def play(self) -> None:
        if self.player is None:
            return
        if self.t >= self.player.total_time:
            self.set_time(0)
        self._apply_speed()
        self.timer.start()
        self.play_btn.setText(f"{Icons.PAUSE}  Pause")

    def pause(self) -> None:
        self.timer.stop()
        label_text = "Resume" if self.player and 0 < self.t < self.player.total_time else "Play"
        self.play_btn.setText(f"{Icons.PLAY}  {label_text}")

    def reset(self) -> None:
        self.pause()
        self.set_time(0)
        self.pause()

    def skip_to_end(self) -> None:
        if self.player:
            self.pause()
            self.set_time(self.player.total_time)
            self.pause()

    def step_forward(self) -> None:
        if self.player:
            self.pause()
            self.set_time(self._next_time())
            self.pause()

    def step_back(self) -> None:
        if self.player:
            self.pause()
            if self.step_mode.currentData() == "event":
                self.set_time(self.player.previous_event_time(self.t))
            else:
                self.set_time(self.t - 1)
            self.pause()

    def _next_time(self) -> int:
        if self.step_mode.currentData() == "event":
            return self.player.next_event_time(self.t)
        return self.t + 1

    def _tick(self) -> None:
        if self.player is None:
            self.pause()
            return
        self.set_time(self._next_time())
        if self.t >= self.player.total_time:
            self.pause()

    def _apply_speed(self) -> None:
        units_per_second = self.speed.currentData() or 1.0
        self.timer.setInterval(max(30, int(1000 / units_per_second)))
        self.state.settings.playback_speed = float(units_per_second)

    def _on_slider(self, value: int) -> None:
        if self.timer.isActive():
            self.pause()
        self.set_time(value)

    def set_time(self, t: int) -> None:
        if self.player is None:
            return
        self.t = self.player.clamp(t)
        self._update_view()

    # ------------------------------------------------------------------ view
    def _build_state_table(self) -> None:
        result = self.state.current_result
        procs = sorted(result.processes, key=lambda p: natural_key(p.pid))
        self.state_table.setRowCount(len(procs))
        self._row_of = {}
        self._burst_of = {p.pid: p.burst_time for p in procs}
        for row, p in enumerate(procs):
            self._row_of[p.pid] = row
            values = [p.pid, "", "", p.arrival_time, p.burst_time, 0, p.burst_time]
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value))
                if col >= COL_EXTRA:
                    item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                self.state_table.setItem(row, col, item)
            progress = QTableWidgetItem("")
            progress.setData(Qt.UserRole, 0.0)
            self.state_table.setItem(row, COL_PROGRESS, progress)

    def _progress_colors(self) -> tuple[str, str]:
        pal = palette(self.state.settings.theme)
        return pal.surface_hover, pal.accent

    def _chip(self, pid: str) -> tuple[str, int]:
        return (pid, self.colors.slot(pid))

    def _set_cpu_tone(self, tone: str) -> None:
        if self.cpu_title.property("tone") != tone:
            self.cpu_title.setProperty("tone", tone)
            self.cpu_title.style().unpolish(self.cpu_title)
            self.cpu_title.style().polish(self.cpu_title)

    def _update_view(self) -> None:
        snap = self.player.snapshot(self.t)
        total = self.player.total_time
        self.time_label.setText(f"t = {snap.time} / {total}")
        self.slider.blockSignals(True)
        self.slider.setValue(snap.time)
        self.slider.blockSignals(False)
        self.gantt.set_time(snap.time if snap.time < total else None)
        self.prev_btn.setEnabled(snap.time > 0)
        self.next_btn.setEnabled(snap.time < total)

        pal = palette(self.state.settings.theme)
        if snap.cpu_state == "running":
            pid = snap.running_pid
            burst = self._burst_of[pid]
            self.cpu_title.setText(f"Running {pid}")
            self._set_cpu_tone(f"slot{self.colors.slot(pid)}")
            where = ""
            if pid in snap.levels:
                where = f" · queue {self.state.current_result.config.mlfq_level_label(snap.levels[pid])}"
            elif pid in snap.priorities:
                where = f" · priority {snap.priorities[pid]}"
            self.cpu_detail.setText(f"Remaining {snap.remaining[pid]} of {burst} units at "
                                    f"t = {snap.time}{where}")
        elif snap.cpu_state == "idle":
            self.cpu_title.setText("Idle")
            self._set_cpu_tone("idle")
            self.cpu_detail.setText("No process is ready to run.")
        elif snap.cpu_state == "context_switch":
            self.cpu_title.setText("Context switch")
            self._set_cpu_tone("switch")
            self.cpu_detail.setText(f"Dispatcher saving {snap.switch_from} and loading "
                                    f"{snap.switch_to} (overhead, not useful work).")
        else:
            self.cpu_title.setText("Finished")
            self._set_cpu_tone("finished")
            self.cpu_detail.setText(f"All {len(snap.completed)} processes completed at t = {total}.")

        self.ready_row.set_items(self._chip(pid) for pid in snap.ready_queue)
        for row, queue in zip(self.level_rows, snap.level_queues):
            row.set_items(self._chip(pid) for pid in queue)
        self.completed_row.set_items(self._chip(pid) for pid in snap.completed)
        self.new_row.set_items(self._chip(pid) for pid in snap.not_arrived)

        state_colors = {ProcessState.NEW: pal.text_muted, ProcessState.READY: pal.text,
                        ProcessState.RUNNING: pal.accent_text, ProcessState.COMPLETED: pal.success}
        self.state_table.setUpdatesEnabled(False)  # one repaint for the whole table
        for pid, row in self._row_of.items():
            st = snap.states[pid]
            item = self.state_table.item(row, COL_STATE)
            item.setText(st.value + (" (waiting for CPU)" if st is ProcessState.READY else ""))
            item.setForeground(QColor(state_colors[st]))
            font = item.font()
            font.setBold(st is ProcessState.RUNNING)
            item.setFont(font)
            if snap.levels or snap.priorities:
                if pid in snap.levels:
                    extra = f"Q{snap.levels[pid]}"
                elif pid in snap.priorities:
                    extra = str(snap.priorities[pid])
                else:
                    extra = "—"
                self.state_table.item(row, COL_EXTRA).setText(extra)
            self.state_table.item(row, COL_EXECUTED).setText(str(snap.executed[pid]))
            self.state_table.item(row, COL_REMAINING).setText(str(snap.remaining[pid]))
            self.state_table.item(row, COL_PROGRESS).setData(
                Qt.UserRole, snap.executed[pid] / self._burst_of[pid])
        self.state_table.setUpdatesEnabled(True)

        events = self.player.events_until(snap.time)[-MAX_LOG_LINES:]
        self.log.clear()
        for event in events:
            item = QListWidgetItem(f"t={event.time:<4} {event.message}")
            if event.time == snap.time:
                font = item.font()
                font.setBold(True)
                item.setFont(font)
            else:
                item.setForeground(QColor(pal.text_secondary))
            self.log.addItem(item)
        self.log.scrollToBottom()

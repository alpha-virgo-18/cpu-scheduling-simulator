"""Scheduling Algorithms: choose an algorithm, configure it and run the simulation.

Also hosts the parameter studies: switch overhead on/off, aging on/off and the Round
Robin quantum sweep. All scheduling happens in core/ (run_algorithm, aging_comparison,
quantum_sweep); this page only collects settings and shows the numbers.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QGridLayout, QHBoxLayout,
                               QSpinBox)

from core.analysis import aging_comparison, threshold_text
from core.metrics import (FAIRNESS_DEFINITIONS, METRIC_DEFINITIONS, format_metric,
                          starving_processes)
from core.models import PriorityOrder
from core.process import (MAX_MLFQ_LEVELS, MAX_QUANTUM, MAX_SWITCH_COST, MAX_TIME_VALUE,
                          MIN_MLFQ_LEVELS, ValidationError)
from core.scheduler import ALGORITHMS, run_algorithm
from core.sweep import QuantumSweep, quantum_sweep
from gui.app_state import AppState
from gui.charts import ChartView
from gui.theme import Icons
from gui.widgets import (BasePage, Card, ResponsiveGrid, SelectableCard, button, label,
                         make_table, set_table_rows, show_error)
from visualization.performance_graph import (draw_quantum_sweep, draw_waiting_comparison,
                                             empty_message)

PRIORITY_KEYS = ("priority_np", "priority_p")


def _spin(minimum: int, maximum: int, name: str, special: str = "", suffix: str = "") -> QSpinBox:
    box = QSpinBox()
    box.setRange(minimum, maximum)
    box.setAccessibleName(name)
    if special:
        box.setSpecialValueText(special)
    if suffix:
        box.setSuffix(suffix)
    return box


def _change(attr: str, before: float, after: float) -> str:
    delta = after - before
    if abs(delta) < 1e-9:
        return "no change"
    return ("+" if delta > 0 else "") + format_metric(attr, delta)


class AlgorithmPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Scheduling Algorithms",
                         "Pick an algorithm, adjust its parameters and run the simulation.")
        self.state = state
        self.run_btn = self.header.add_action(button("Run Simulation", self._run,
                                                     variant="primary", icon=Icons.PLAY))

        # ---------------- algorithm cards
        self.cards: dict[str, SelectableCard] = {}
        for info in ALGORITHMS.values():
            card = SelectableCard()
            top = QHBoxLayout()
            top.addWidget(label(info.name, "card-title"), 1)
            badge = label("Preemptive" if info.preemptive else "Non-preemptive", "small")
            top.addWidget(badge)
            card.layout_.addLayout(top)
            card.layout_.addWidget(label(info.summary, "muted", wrap=True))
            card.layout_.addWidget(label(f"Ties: {info.tie_breaking}", "small", wrap=True))
            card.layout_.addWidget(label(f"✔ {info.strengths}", "small", wrap=True))
            card.layout_.addWidget(label(f"✖ {info.weaknesses}", "small", wrap=True))
            card.layout_.addStretch(1)
            card.clicked.connect(lambda k=info.key: self.state.set_algorithm(k))
            self.cards[info.key] = card
        self.cards_grid = ResponsiveGrid(list(self.cards.values()), min_column_width=290,
                                         max_columns=4, fill_rows=False)
        self.body.addWidget(self.cards_grid)

        # ---------------- configuration
        config_card = Card("Parameters", "Applied identically to every algorithm (and the battle).")
        form = QGridLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(6)
        self.quantum = _spin(1, 10_000, "Time quantum for Round Robin")
        self.priority_order = QComboBox()
        self.priority_order.setAccessibleName("Priority interpretation")
        for order in PriorityOrder:
            self.priority_order.addItem(order.label, order)
        form.addWidget(label("Time quantum (Round Robin)", "stat-label"), 0, 0)
        form.addWidget(self.quantum, 1, 0)
        form.addWidget(label("Priority interpretation", "stat-label"), 0, 1)
        form.addWidget(self.priority_order, 1, 1)
        config_card.add(form)
        config_card.layout_.addStretch(1)

        cs_card = Card("Context-switch overhead",
                       "Dispatcher time inserted whenever the CPU switches to a different process.")
        self.cs_enabled = QCheckBox("Enable context-switch overhead")
        self.cs_cost = _spin(0, MAX_SWITCH_COST, "Context-switch cost", suffix=" time unit(s)")
        cs_row = QHBoxLayout()
        cs_row.addWidget(self.cs_enabled)
        cs_row.addStretch(1)
        cs_row.addWidget(label("Cost", "stat-label"))
        cs_row.addWidget(self.cs_cost)
        cs_card.add(cs_row)
        cs_card.add(label("This is a simulation parameter for studying overhead. It does not "
                          "measure or change the real Windows scheduler. Overhead time appears "
                          "as crossed blocks on the Gantt chart and is never counted as busy "
                          "CPU time.", "banner", wrap=True))
        cs_card.add(button("Compare With / Without Overhead", self._compare_overhead,
                           icon=Icons.COMPARE))
        cs_card.layout_.addStretch(1)
        # Side by side on wide windows, stacked on narrow ones.
        self.body.addWidget(ResponsiveGrid([config_card, cs_card], min_column_width=430,
                                           max_columns=2, spacing=16))

        self.adaptive_grid = ResponsiveGrid([self._build_mlfq_card(), self._build_aging_card()],
                                            min_column_width=430, max_columns=2, spacing=16)
        self.body.addWidget(self.adaptive_grid)

        self.overhead_card = Card("Overhead impact")
        self.overhead_table = make_table(["Metric", "Without overhead", "With overhead", "Change"])
        self.overhead_table.setMinimumHeight(250)
        self.overhead_card.add(self.overhead_table)
        self.overhead_note = label("", "small", wrap=True)
        self.overhead_card.add(self.overhead_note)
        self.overhead_card.hide()
        self.body.addWidget(self.overhead_card)

        self.body.addWidget(self._build_aging_impact_card())
        self.body.addWidget(self._build_sweep_card())
        self.body.addStretch(1)

        for widget_signal in (self.quantum.valueChanged, self.priority_order.currentIndexChanged,
                              self.cs_enabled.toggled, self.cs_cost.valueChanged,
                              self.mlfq_boost.valueChanged, self.aging.valueChanged,
                              *(spin.valueChanged for spin in self.mlfq_quanta)):
            widget_signal.connect(self._push_config)
        self.mlfq_levels.valueChanged.connect(self._change_level_count)
        self.threshold.valueChanged.connect(
            lambda value: self.state.set_starvation_threshold(value))
        state.algorithm_changed.connect(self._sync_selection)
        state.config_changed.connect(self._sync_config)
        state.config_changed.connect(self._mark_studies)
        state.processes_changed.connect(self._mark_studies)
        state.starvation_changed.connect(self._sync_config)
        state.starvation_changed.connect(self._refresh_aging_impact)
        self._sync_selection()
        self._sync_config()

    # ------------------------------------------------------------------ building
    def _build_mlfq_card(self) -> Card:
        card = Card("Multilevel feedback queue (MLFQ)",
                    "New processes start in Q0. A process that uses up its quantum moves down "
                    "one level; the CPU always serves the highest non-empty level.",
                    icon=Icons.LEVELS)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        self.mlfq_levels = _spin(MIN_MLFQ_LEVELS, MAX_MLFQ_LEVELS, "Number of MLFQ queue levels")
        self.mlfq_boost = _spin(0, MAX_TIME_VALUE, "MLFQ priority boost period", special="Off",
                                suffix=" units")
        grid.addWidget(label("Queue levels", "stat-label"), 0, 0, 1, 2)
        grid.addWidget(self.mlfq_levels, 1, 0, 1, 2)
        grid.addWidget(label("Priority boost every", "stat-label"), 0, 2, 1, 2)
        grid.addWidget(self.mlfq_boost, 1, 2, 1, 2)
        self.mlfq_quanta: list[QSpinBox] = []
        self.mlfq_quantum_labels = []
        for level in range(MAX_MLFQ_LEVELS):
            name = label(f"Q{level} quantum", "stat-label")
            spin = _spin(1, MAX_QUANTUM, f"Quantum of MLFQ level Q{level}")
            grid.addWidget(name, 2, level)
            grid.addWidget(spin, 3, level)
            self.mlfq_quantum_labels.append(name)
            self.mlfq_quanta.append(spin)
        for column in range(MAX_MLFQ_LEVELS):
            grid.setColumnStretch(column, 1)
        card.add(grid)
        card.add(label("The last level runs FCFS when its quantum is set to FCFS (0); otherwise "
                       "it is round robin. A priority boost moves every waiting process back to "
                       "Q0 so long jobs cannot starve.", "small", wrap=True))
        card.layout_.addStretch(1)
        return card

    def _build_aging_card(self) -> Card:
        card = Card("Aging and starvation",
                    "Priority scheduling: a waiting process's priority improves step by step, "
                    "so it cannot wait forever.", icon=Icons.AGING)
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(6)
        self.aging = _spin(0, MAX_TIME_VALUE, "Aging interval", special="Off",
                           suffix=" units waited")
        self.threshold = _spin(0, MAX_TIME_VALUE, "Starvation threshold",
                               special="Auto (2 × average wait)", suffix=" units")
        grid.addWidget(label("Aging: +1 priority every", "stat-label"), 0, 0)
        grid.addWidget(self.aging, 1, 0)
        grid.addWidget(label("Flag processes that wait longer than", "stat-label"), 0, 1)
        grid.addWidget(self.threshold, 1, 1)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        card.add(grid)
        card.add(label("An aged priority never passes the most urgent priority in the "
                       "workload. Aging applies to both priority algorithms, in the Battle too. "
                       "Flagged processes are marked ⚠ in the Gantt chart and the tables.",
                       "small", wrap=True))
        row = QHBoxLayout()
        row.addWidget(button("Compare With / Without Aging", self._compare_aging,
                             icon=Icons.COMPARE))
        row.addStretch(1)
        card.add(row)
        card.layout_.addStretch(1)
        return card

    def _build_aging_impact_card(self) -> Card:
        self.aging_card = Card("Aging impact", icon=Icons.FAIRNESS)
        self.aging_table = make_table(["Measure", "Without aging", "With aging", "Change"])
        self.aging_table.setMinimumHeight(290)
        self.aging_card.add(self.aging_table)
        self.aging_chart = ChartView(self._draw_aging, height=260)
        self.aging_card.add(self.aging_chart)
        self.aging_note = label("", "small", wrap=True)
        self.aging_card.add(self.aging_note)
        self.aging_card.hide()
        self._aging_runs = None  # (without, with) results
        self._aging_inputs = None
        return self.aging_card

    def _build_sweep_card(self) -> Card:
        card = self.sweep_card = Card(
            "Round Robin: choosing the time quantum",
            "Runs Round Robin on the current processes for every quantum from 1 to the longest "
            "burst (from there on RR behaves exactly like FCFS), with the other settings "
            "unchanged.", icon=Icons.SWEEP)
        row = QHBoxLayout()
        self.sweep_btn = button("Run Quantum Sweep", self._run_sweep, icon=Icons.SWEEP)
        self.use_knee_btn = button("Use Knee Quantum", lambda: self._use_quantum("knee"),
                                   icon=Icons.CHECK)
        self.use_rule_btn = button("Use 80 % Rule Quantum", lambda: self._use_quantum("rule"),
                                   icon=Icons.CHECK)
        for widget in (self.sweep_btn, self.use_knee_btn, self.use_rule_btn):
            row.addWidget(widget)
        row.addStretch(1)
        card.add(row)
        self.sweep_summary = label("Small quanta give quick responses but many context "
                                   "switches; large quanta approach FCFS. Run the sweep to see "
                                   "the trade-off for this workload.", "banner", wrap=True)
        card.add(self.sweep_summary)
        self.sweep_chart = ChartView(self._draw_sweep, height=420)
        card.add(self.sweep_chart)
        self.sweep_table = make_table(["Quantum", "Avg waiting", "Avg turnaround",
                                       "Avg response", "Context switches", "Overhead time"])
        self.sweep_table.setMinimumHeight(220)
        card.add(self.sweep_table)
        self.sweep: QuantumSweep | None = None
        self._sweep_inputs = None
        self._show_sweep(False)
        return card

    # ------------------------------------------------------------------ sync
    def _sync_selection(self) -> None:
        for key, card in self.cards.items():
            card.set_selected(key == self.state.algorithm_key)

    def _sync_config(self) -> None:
        cfg = self.state.config
        widgets = (self.quantum, self.priority_order, self.cs_enabled, self.cs_cost,
                   self.mlfq_levels, self.mlfq_boost, self.aging, self.threshold,
                   *self.mlfq_quanta)
        for w in widgets:
            w.blockSignals(True)
        self.quantum.setValue(cfg.time_quantum)
        self.priority_order.setCurrentIndex(self.priority_order.findData(cfg.priority_order))
        self.cs_enabled.setChecked(cfg.context_switch_enabled)
        self.cs_cost.setValue(cfg.context_switch_cost)
        self.cs_cost.setEnabled(cfg.context_switch_enabled)
        levels = len(cfg.mlfq_quanta)
        self.mlfq_levels.setValue(levels)
        self._configure_level_spins(levels)
        for level, quantum in enumerate(cfg.mlfq_quanta):
            self.mlfq_quanta[level].setValue(quantum)
        self.mlfq_boost.setValue(cfg.mlfq_boost)
        self.aging.setValue(cfg.aging_interval)
        self.threshold.setValue(self.state.settings.starvation_threshold)
        for w in widgets:
            w.blockSignals(False)
        if self.sweep is not None:
            self.sweep_chart.redraw()  # the "current" guide follows the quantum

    def _configure_level_spins(self, levels: int) -> None:
        for level, (spin, name) in enumerate(zip(self.mlfq_quanta, self.mlfq_quantum_labels)):
            last = level == levels - 1
            spin.setVisible(level < levels)
            name.setVisible(level < levels)
            spin.setMinimum(0 if last else 1)
            spin.setSpecialValueText("FCFS" if last else "")

    def _change_level_count(self, levels: int) -> None:
        """Keep the existing quanta; new upper levels double the one above, the last level
        keeps its setting (FCFS or a quantum)."""
        old = list(self.state.config.mlfq_quanta)
        upper = old[:-1][:levels - 1]
        while len(upper) < levels - 1:
            upper.append(upper[-1] * 2 if upper else 2)
        self.state.set_config(replace(self.state.config, mlfq_quanta=tuple(upper + [old[-1]])))

    def _push_config(self) -> None:
        self.cs_cost.setEnabled(self.cs_enabled.isChecked())
        levels = self.mlfq_levels.value()
        self.state.set_config(replace(
            self.state.config,
            time_quantum=self.quantum.value(),
            context_switch_enabled=self.cs_enabled.isChecked(),
            context_switch_cost=self.cs_cost.value(),
            # Qt hands enum data back as its plain string value: convert it again.
            priority_order=PriorityOrder(self.priority_order.currentData()),
            mlfq_quanta=tuple(spin.value() for spin in self.mlfq_quanta[:levels]),
            mlfq_boost=self.mlfq_boost.value(),
            aging_interval=self.aging.value()))

    def _mark_studies(self) -> None:
        """Say so when a comparison or sweep no longer matches the processes and settings."""
        if self.sweep is not None and self._sweep_inputs != self._current_sweep_inputs():
            self.sweep_summary.setText("The processes or the switch overhead changed since this "
                                       "sweep — press Run Quantum Sweep to update it.")
        if self._aging_runs is not None and self._aging_inputs != self._current_aging_inputs():
            self.aging_note.setText("The processes or settings changed since this comparison — "
                                    "press Compare With / Without Aging to update it.")

    def _current_sweep_inputs(self):
        cfg = self.state.config
        return (tuple(self.state.processes), cfg.context_switch_enabled, cfg.context_switch_cost)

    def _current_aging_inputs(self):
        cfg = self.state.config
        return (tuple(self.state.processes), self._aging_key(), cfg.aging_interval,
                cfg.priority_order, cfg.context_switch_enabled, cfg.context_switch_cost)

    # ------------------------------------------------------------------ actions
    def _run(self) -> None:
        try:
            self.state.run_simulation()
        except ValidationError as exc:
            show_error(self, "Cannot run simulation", exc)
            if not self.state.processes:
                self.state.navigate_requested.emit("processes")
            return
        self.state.navigate_requested.emit("simulation")

    def _compare_overhead(self) -> None:
        cfg = self.state.config
        cost = cfg.context_switch_cost if cfg.context_switch_cost > 0 else 1
        base_cfg = replace(cfg, context_switch_enabled=False, context_switch_cost=cost)
        cs_cfg = replace(cfg, context_switch_enabled=True, context_switch_cost=cost)
        try:
            base = run_algorithm(self.state.algorithm_key, self.state.processes, base_cfg)
            with_cs = run_algorithm(self.state.algorithm_key, self.state.processes, cs_cfg)
        except ValidationError as exc:
            show_error(self, "Cannot compare", exc)
            return
        rows = []
        extra = [("total_time", "Total time"), ("overhead_time", "Overhead time")]
        for attr, name in [(a, n) for a, n, _u, _l in METRIC_DEFINITIONS] + extra:
            a, b = getattr(base.metrics, attr), getattr(with_cs.metrics, attr)
            rows.append([name, format_metric(attr, a), format_metric(attr, b),
                         _change(attr, a, b)])
        set_table_rows(self.overhead_table, rows)
        self.overhead_card.title_label.setText(
            f"Overhead impact — {ALGORITHMS[self.state.algorithm_key].name}, cost {cost}")
        self.overhead_note.setText(
            "Same workload and parameters; only the context-switch overhead differs. Overhead "
            "adds dispatcher time to the timeline, which lowers CPU utilization and throughput "
            "and increases the waiting/turnaround time of processes that wait behind it.")
        self.overhead_card.show()

    # ---------------- aging
    def _aging_key(self) -> str:
        key = self.state.algorithm_key
        return key if key in PRIORITY_KEYS else "priority_p"

    def _compare_aging(self) -> None:
        interval = self.state.config.aging_interval
        if interval <= 0:
            self.state.hint.emit("Set an aging interval first (for example 3 units).")
            self.aging.setFocus()
            return
        key = self._aging_key()
        try:
            self._aging_runs = aging_comparison(key, self.state.processes, self.state.config,
                                                interval)
        except ValidationError as exc:
            show_error(self, "Cannot compare", exc)
            return
        self._aging_inputs = self._current_aging_inputs()
        self.aging_card.title_label.setText(
            f"Aging impact — {ALGORITHMS[key].name}, +1 priority every {interval} units waited")
        self._refresh_aging_impact()
        self.aging_card.show()

    def _refresh_aging_impact(self) -> None:
        if self._aging_runs is None:
            return
        without, with_aging = self._aging_runs
        threshold = self.state.starvation_threshold(without, with_aging)
        setting = self.state.settings.starvation_threshold
        rows = []
        for attr, name in [("avg_waiting_time", "Avg waiting time"),
                           ("avg_turnaround_time", "Avg turnaround time"),
                           ("avg_response_time", "Avg response time")] + [
                (a, n) for a, n, _u, _l in FAIRNESS_DEFINITIONS] + [
                ("max_normalized_turnaround", "Max normalized TAT"),
                ("context_switches", "Context switches")]:
            a, b = getattr(without.metrics, attr), getattr(with_aging.metrics, attr)
            rows.append([name, format_metric(attr, a), format_metric(attr, b),
                         _change(attr, a, b)])
        starving = [starving_processes(r.process_results, threshold)
                    for r in (without, with_aging)]
        rows.append(["⚠ Waited longer than the threshold",
                     ", ".join(starving[0]) or "none", ", ".join(starving[1]) or "none",
                     _change("process_count", len(starving[0]), len(starving[1]))])
        set_table_rows(self.aging_table, rows)
        table = self.aging_table  # tall enough to show every row without scrolling
        table.setMinimumHeight(table.horizontalHeader().sizeHint().height() + 8
                               + table.rowCount() * table.verticalHeader().defaultSectionSize())
        self.aging_note.setText(
            f"Same workload and settings; only aging differs. Threshold: "
            f"{threshold_text(threshold, setting)}, the same for both runs. Aging bounds how "
            "long a low-priority process can wait, so the longest wait usually drops. The "
            "urgent processes may then wait a little longer, so the average and Jain's index "
            "(which compares each wait with the process's own burst) can move either way.")
        self.aging_chart.redraw()
        self._mark_studies()

    def _draw_aging(self, fig, theme) -> None:
        fig.clear()
        ax = fig.add_subplot(111)
        if self._aging_runs is None:
            empty_message(ax, theme, "Press Compare With / Without Aging.")
            return
        without, with_aging = self._aging_runs
        draw_waiting_comparison(ax, without, with_aging, theme,
                                self.state.starvation_threshold(without, with_aging))

    # ---------------- quantum sweep
    def _run_sweep(self) -> None:
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            self.sweep = quantum_sweep(self.state.processes, self.state.config)
        except ValidationError as exc:
            QApplication.restoreOverrideCursor()
            show_error(self, "Cannot run the quantum sweep", exc)
            return
        QApplication.restoreOverrideCursor()
        self._sweep_inputs = self._current_sweep_inputs()
        sweep = self.sweep
        set_table_rows(self.sweep_table, [
            [p.quantum, f"{p.avg_waiting_time:.2f}", f"{p.avg_turnaround_time:.2f}",
             f"{p.avg_response_time:.2f}", p.context_switches, p.overhead_time]
            for p in sweep.points])
        parts = [f"Swept {len(sweep.points)} quanta from {sweep.points[0].quantum} to "
                 f"{sweep.fcfs_from} (at {sweep.fcfs_from} and above RR equals FCFS)."]
        if sweep.smallest_allowed > 1:
            parts.append(f"Quanta below {sweep.smallest_allowed} were skipped: they would split "
                         "the workload into more than 20,000 time slices.")
        if sweep.knee is not None:
            knee = sweep.point(sweep.knee)
            parts.append(f"<b>Knee: q = {sweep.knee}</b> ({knee.context_switches} switches, "
                         f"avg response {knee.avg_response_time:.2f}) — beyond it a larger "
                         "quantum removes few further switches but keeps raising response time.")
        else:
            parts.append("The context-switch curve has no clear knee for this workload.")
        parts.append(f"Rule of thumb: 80 % of the bursts are no longer than "
                     f"<b>q = {sweep.rule_of_thumb}</b>.")
        self.sweep_summary.setText(" ".join(parts))
        self.use_knee_btn.setText(f"{Icons.CHECK}  Use q = {sweep.knee}" if sweep.knee
                                  else f"{Icons.CHECK}  Use Knee Quantum")
        self.use_rule_btn.setText(f"{Icons.CHECK}  Use q = {sweep.rule_of_thumb} (80 % rule)")
        self._show_sweep(True)
        self.sweep_chart.redraw()
        self.state.notify.emit(f"Round Robin simulated with {len(sweep.points)} quantum values.")

    def _show_sweep(self, shown: bool) -> None:
        self.sweep_chart.setVisible(shown)
        self.sweep_table.setVisible(shown)
        self.use_knee_btn.setEnabled(shown and self.sweep is not None
                                     and self.sweep.knee is not None)
        self.use_rule_btn.setEnabled(shown)

    def _use_quantum(self, which: str) -> None:
        if self.sweep is None:
            return
        value = self.sweep.knee if which == "knee" else self.sweep.rule_of_thumb
        if value is None:
            return
        self.state.set_config(replace(self.state.config, time_quantum=value))
        self.state.notify.emit(f"Round Robin time quantum set to {value}.")

    def _draw_sweep(self, fig, theme) -> None:
        if self.sweep is None:
            fig.clear()
            empty_message(fig.add_subplot(111), theme, "Press Run Quantum Sweep.")
            return
        draw_quantum_sweep(fig, self.sweep, theme, self.state.config.time_quantum)

    def apply_theme(self, theme_name: str) -> None:
        self.sweep_chart.redraw()
        self.aging_chart.redraw()

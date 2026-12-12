"""Algorithm Battle: run every algorithm on the identical workload and compare metrics."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFileDialog, QTableWidgetItem

from core.analysis import battle_observations, threshold_text
from core.metrics import (FAIRNESS_DEFINITIONS, METRIC_DEFINITIONS, best_values, format_metric,
                          starving_processes)
from core.process import ValidationError
from core.scheduler import ALGORITHMS
from gui.app_state import AppState
from gui.charts import ChartView
from gui.theme import Icons, palette
from gui.widgets import (BasePage, Card, NumericItem, button, highlight_item, label, make_table,
                         set_table_rows, show_error)
from reports.exporter import ExportError, export_comparison_csv
from visualization.performance_graph import draw_metric_comparison, empty_message

KEY_ROLE = Qt.UserRole + 1  # algorithm key stored on the name cell (rows may be sorted)


class BattlePage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Algorithm Battle",
                         f"Run all {len(ALGORITHMS)} algorithms on the same processes with the "
                         "same settings.")
        self.state = state
        self.run_btn = self.header.add_action(button("Run Battle", self._run, variant="primary",
                                                     icon=Icons.BATTLE))
        self.header.add_action(button("Export CSV", self._export, icon=Icons.EXPORT))

        self.assumptions = label("", "banner", wrap=True)
        self.body.addWidget(self.assumptions)

        table_card = Card("Comparison table", "★ marks the best value for each metric (ties are "
                                              "all marked). Double-click a row to open its Gantt "
                                              "chart.")
        self.table = self._metric_table(METRIC_DEFINITIONS)
        table_card.add(self.table)
        self.body.addWidget(table_card)

        chart_card = Card("Metric comparison", "One chart per metric; bar colour identifies the "
                                               "algorithm in every chart.")
        self.chart = ChartView(self._draw, height=520)
        chart_card.add(self.chart)
        self.body.addWidget(chart_card)

        fair_card = Card("Fairness and starvation",
                         "Who suffers most? Longest wait, spread of waiting times, slowdown "
                         "(TAT ÷ burst) and Jain's index (1 = every process slowed down "
                         "equally).", icon=Icons.FAIRNESS)
        self.fair_table = self._metric_table(FAIRNESS_DEFINITIONS, extra=["⚠ Possible starvation"])
        fair_card.add(self.fair_table)
        self.fair_note = label("", "small", wrap=True)
        fair_card.add(self.fair_note)
        self.fair_chart = ChartView(self._draw_fairness, height=440)
        fair_card.add(self.fair_chart)
        self.body.addWidget(fair_card)

        notes_card = Card("Interpretation", icon=Icons.LIGHTBULB)
        self.notes = label("", wrap=True, selectable=True)
        notes_card.add(self.notes)
        notes_card.add(label("Performance depends on the workload and on the metric being "
                             "evaluated. SRTF minimises average waiting time but may starve long "
                             "jobs; Round Robin trades turnaround time for responsiveness; MLFQ "
                             "favours short jobs without knowing burst times; priority "
                             "scheduling serves importance, not efficiency (aging limits "
                             "starvation).", "small", wrap=True))
        self.body.addWidget(notes_card)
        self.body.addStretch(1)

        state.battle_changed.connect(self._on_battle_changed)
        state.config_changed.connect(self._update_assumptions)
        state.processes_changed.connect(self._mark_stale)
        state.config_changed.connect(self._mark_stale)
        state.starvation_changed.connect(self.refresh)
        self._stale = False
        self._update_assumptions()
        self.refresh()

    def _metric_table(self, definitions, extra=()):
        headers = ["Algorithm"] + [f"{lbl} ({'↓' if low else '↑'})"
                                   for _a, lbl, _u, low in definitions] + list(extra)
        table = make_table(headers, fit_columns=[0])
        table.setMinimumHeight(270)
        table.cellDoubleClicked.connect(lambda row, _col, t=table: self._open_row(t, row))
        return table

    def on_page_shown(self) -> None:
        self._update_assumptions()

    def _on_battle_changed(self) -> None:
        self._stale = False
        self._update_assumptions()
        self.refresh()

    def apply_theme(self, theme_name: str) -> None:
        self.refresh()

    def _update_assumptions(self) -> None:
        cfg = self.state.config
        stale = ("<br><b>Settings or processes changed since the last battle — press Run Battle "
                 "to update.</b>" if self._stale_flag() else "")
        self.assumptions.setText(
            f"Shared assumptions: {len(self.state.processes)} processes · time quantum "
            f"{cfg.time_quantum} (RR) · MLFQ {cfg.mlfq_text()} · "
            f"{cfg.priority_order.label.lower()}, {cfg.aging_text()} · "
            f"{'context-switch cost ' + str(cfg.context_switch_cost) if cfg.context_switch_enabled else 'no context-switch overhead'}"
            f" · timeline starts at t = 0.{stale}")

    def _stale_flag(self) -> bool:
        return getattr(self, "_stale", False) and self.state.battle_results is not None

    def _mark_stale(self) -> None:
        self._stale = True
        self._update_assumptions()

    def _run(self) -> None:
        try:
            results = self.state.run_battle()
        except ValidationError as exc:
            show_error(self, "Cannot run battle", exc)
            return
        self._stale = False
        self._update_assumptions()
        self.state.notify.emit(f"All {len(results)} algorithms simulated on the same workload.")

    # ------------------------------------------------------------------ view
    def _label(self, key: str, short: bool = False) -> str:
        """Algorithm name, marked when aging changed how it schedules."""
        info = ALGORITHMS[key]
        results = self.state.battle_results or {}
        aging = (info.uses_priority and key in results
                 and results[key].config.aging_enabled)  # the settings the battle ran with
        if short:
            return info.short_name + (" +aging" if aging else "")
        return info.name + (" with aging" if aging else "")

    def _fill(self, table, results, definitions, extra_cells=None) -> None:
        pal = palette(self.state.settings.theme)
        winners = best_values({k: r.metrics for k, r in results.items()}, definitions)
        rows = []
        for key, r in results.items():
            name = QTableWidgetItem(self._label(key))
            name.setData(KEY_ROLE, key)
            row: list = [name]
            for attr, _l, _u, _low in definitions:
                value = getattr(r.metrics, attr)
                best = key in winners[attr]
                item = NumericItem(value, ("★ " if best else "") + format_metric(attr, value))
                if best:
                    highlight_item(item, pal.success)
                row.append(item)
            if extra_cells:
                row.extend(extra_cells(key, r))
            rows.append(row)
        set_table_rows(table, rows)

    def refresh(self) -> None:
        results = self.state.battle_results
        if not results:
            set_table_rows(self.table, [])
            set_table_rows(self.fair_table, [])
            self.notes.setText("Press Run Battle to compare all algorithms.")
            self.fair_note.setText("")
            self.chart.redraw()
            self.fair_chart.redraw()
            return
        self._fill(self.table, results, METRIC_DEFINITIONS)
        threshold = self.state.starvation_threshold(*results.values())
        warn = palette(self.state.settings.theme).warning

        def starving_cell(_key, result):
            flagged = starving_processes(result.process_results, threshold)
            item = NumericItem(len(flagged), (f"⚠ {len(flagged)}: {', '.join(flagged[:4])}"
                                              f"{'…' if len(flagged) > 4 else ''}")
                               if flagged else "none")
            if flagged:
                highlight_item(item, warn)
            return [item]

        self._fill(self.fair_table, results, FAIRNESS_DEFINITIONS, starving_cell)
        self.fair_note.setText(
            f"⚠ Possible starvation = waited longer than "
            f"{threshold_text(threshold, self.state.settings.starvation_threshold)}"
            + (" across all algorithms" if not self.state.settings.starvation_threshold else "")
            + ". The same threshold is used for every algorithm.")
        self.notes.setText("\n".join(f"•  {n}" for n in battle_observations(results)))
        self.chart.redraw()
        self.fair_chart.redraw()

    def _draw_with(self, fig, theme, definitions, ncols) -> None:
        results = self.state.battle_results
        if not results:
            fig.clear()
            empty_message(fig.add_subplot(111), theme, "Press Run Battle to compare algorithms.")
            return
        keys = list(results)
        winners = best_values({k: r.metrics for k, r in results.items()}, definitions)
        index_winners = {attr: {keys.index(k) for k in ks} for attr, ks in winners.items()}
        draw_metric_comparison(fig, [self._label(k, short=True) for k in keys],
                               [results[k].metrics for k in keys], theme, index_winners,
                               ncols=ncols, definitions=definitions)

    def _draw(self, fig, theme) -> None:
        self._draw_with(fig, theme, METRIC_DEFINITIONS, 3)

    def _draw_fairness(self, fig, theme) -> None:
        self._draw_with(fig, theme, FAIRNESS_DEFINITIONS, 2)

    def _open_row(self, table, row: int) -> None:
        results = self.state.battle_results
        name_item = table.item(row, 0)
        if not results or name_item is None:
            return
        key = name_item.data(KEY_ROLE)
        if key not in results:
            return
        self.state.set_algorithm(key)
        self.state.set_current_result(results[key], saved_id=None)
        self.state.navigate_requested.emit("simulation")

    def _export(self) -> None:
        results = self.state.battle_results
        if not results:
            show_error(self, "Export", "Run the battle first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export comparison", "algorithm_battle.csv",
                                              "CSV files (*.csv)")
        if path:
            try:
                export_comparison_csv([self._label(k) for k in results],
                                      [r.metrics for r in results.values()], path)
                self.state.notify.emit("Comparison exported.")
            except ExportError as exc:
                show_error(self, "Export failed", exc)

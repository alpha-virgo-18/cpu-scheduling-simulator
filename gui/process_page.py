"""Process Manager: add/edit/delete processes, search, sort, samples, random data, CSV."""
from __future__ import annotations

from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QFileDialog, QGridLayout,
                               QHBoxLayout, QLineEdit, QSpinBox, QWidget)

from core.models import Process
from core.process import (DEFAULT_SAMPLE, MAX_PROCESSES, SAMPLE_DATASETS, RandomWorkloadConfig,
                          ValidationError, generate_random_processes, load_processes_csv,
                          make_process, next_pid, sample_processes)
from core.scheduler import ALGORITHMS
from gui.app_state import AppState
from gui.dialogs import Choice, DialogCard, run_dialog
from gui.theme import Icons
from gui.widgets import (BasePage, Card, NumericItem, button, confirm, field_icon, label,
                         make_table, set_table_rows, show_error)
from reports.exporter import ExportError, export_processes_csv

COLUMNS = ["PID", "Name", "Arrival", "Burst", "Priority", "Remaining", "Completion",
           "Turnaround", "Waiting", "Response"]


def confirm_replace(parent: QWidget, state: AppState, what: str) -> bool:
    if not state.processes:
        return True
    return confirm(parent, "Replace processes?",
                   f"This will replace the {len(state.processes)} current process(es) with {what}.",
                   ok_text="Replace", danger=False)


class ProcessPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("Process Manager",
                         "Define the workload: every process needs a unique ID, an arrival time "
                         "≥ 0 and a burst time > 0.")
        self.state = state
        self.editing_pid: str | None = None

        self.sample_combo = QComboBox()
        self.sample_combo.addItems(list(SAMPLE_DATASETS))
        self.sample_combo.setCurrentText(DEFAULT_SAMPLE)
        self.header.add_action(self.sample_combo)
        self.load_sample_btn = self.header.add_action(button("Load Sample", self._load_sample,
                                                             icon=Icons.DOCUMENT))
        self.header.add_action(button("Random…", self._random_dialog, icon=Icons.SHUFFLE))
        self.header.add_action(button("Import CSV", self._import_csv, icon=Icons.IMPORT))
        self.header.add_action(button("Export CSV", self._export_csv, icon=Icons.EXPORT))

        # ---------------- form card
        form_card = Card("Process details", "Fill in the fields and press Add. Select a row in "
                                            "the table to edit it.")
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(4)
        self.pid_edit = QLineEdit()
        self.name_edit = QLineEdit()
        self.arrival_edit = QLineEdit()
        self.burst_edit = QLineEdit()
        self.priority_edit = QLineEdit()
        self.pid_edit.setPlaceholderText("e.g. P1")
        self.name_edit.setPlaceholderText("optional, e.g. Browser")
        self.arrival_edit.setPlaceholderText("≥ 0")
        self.burst_edit.setPlaceholderText("> 0")
        self.priority_edit.setPlaceholderText("integer, default 0")
        fields = [("Process ID", self.pid_edit), ("Name", self.name_edit),
                  ("Arrival Time", self.arrival_edit), ("Burst Time", self.burst_edit),
                  ("Priority", self.priority_edit)]
        for col, (text, widget) in enumerate(fields):
            grid.addWidget(label(text, "stat-label"), 0, col)
            grid.addWidget(widget, 1, col)
            widget.setAccessibleName(text)
            widget.returnPressed.connect(self._submit)
        form_card.add(grid)
        self.form_error = label("", "error", wrap=True)
        self.form_error.hide()
        form_card.add(self.form_error)
        actions = QHBoxLayout()
        self.add_btn = button("Add Process", self._submit, variant="primary", icon=Icons.ADD)
        self.cancel_edit_btn = button("Cancel Edit", self._reset_form, icon=Icons.CLOSE)
        self.cancel_edit_btn.hide()
        actions.addWidget(self.add_btn)
        actions.addWidget(self.cancel_edit_btn)
        actions.addWidget(button("Clear Form", self._reset_form, icon=Icons.ERASE))
        actions.addStretch(1)
        self.mode_label = label("", "muted")
        actions.addWidget(self.mode_label)
        form_card.add(actions)
        self.body.addWidget(form_card)

        # ---------------- table card
        table_card = Card("Processes")
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search by ID or name…")
        self.search.setClearButtonEnabled(True)
        self.search.setAccessibleName("Search processes")
        field_icon(self.search, Icons.SEARCH)
        self.search.setFixedWidth(240)
        self.search.textChanged.connect(self._apply_filter)
        table_card.add_action(self.search)
        table_card.add_action(button("Edit", self._edit_selected, icon=Icons.EDIT))
        table_card.add_action(button("Delete", self._delete_selected, variant="danger",
                                     icon=Icons.DELETE))
        table_card.add_action(button("Clear All", self._clear_all, variant="danger",
                                     icon=Icons.DELETE))
        self.table = make_table(COLUMNS, selection=QAbstractItemView.ExtendedSelection,
                                fit_columns=[1])
        self.table.setSortingEnabled(True)
        self.table.setMinimumHeight(360)
        self.table.itemSelectionChanged.connect(self._on_selection)
        self.table.cellDoubleClicked.connect(lambda *_: self._edit_selected())
        table_card.add(self.table)
        footer = QHBoxLayout()
        self.count_label = label("", "muted")
        self.result_note = label("", "small", wrap=True)
        footer.addWidget(self.count_label)
        footer.addStretch(1)
        footer.addWidget(self.result_note)
        table_card.add(footer)
        self.body.addWidget(table_card, 1)

        state.processes_changed.connect(self.refresh)
        state.result_changed.connect(self.refresh)
        self._reset_form()
        self.refresh()

    # ------------------------------------------------------------------ table
    def refresh(self) -> None:
        s = self.state
        results = ({r.pid: r for r in s.current_result.process_results}
                   if s.result_matches_processes() else {})
        rows = []
        for p in s.processes:
            r = results.get(p.pid)
            rows.append([p.pid, p.name or "—", p.arrival_time, p.burst_time, p.priority,
                         0 if r else p.burst_time,
                         r.completion_time if r else None, r.turnaround_time if r else None,
                         r.waiting_time if r else None, r.response_time if r else None])
        set_table_rows(self.table, [[cell if cell is not None else NumericItem(None)
                                     for cell in row] for row in rows])
        self.count_label.setText(f"{len(s.processes)} process(es) · total burst "
                                 f"{sum(p.burst_time for p in s.processes)} units")
        if results:
            name = ALGORITHMS[s.current_result.algorithm_key].name
            self.result_note.setText(f"Result columns: latest {name} run on this workload.")
        else:
            self.result_note.setText("Result columns fill in after you run a simulation.")
        self._apply_filter()
        if self.editing_pid and self.editing_pid not in {p.pid for p in s.processes}:
            self._reset_form()
        elif not self.editing_pid:
            self.pid_edit.setText(next_pid(s.processes))

    def _apply_filter(self) -> None:
        needle = self.search.text().strip().lower()
        for row in range(self.table.rowCount()):
            pid = self.table.item(row, 0).text().lower()
            name = self.table.item(row, 1).text().lower()
            self.table.setRowHidden(row, bool(needle) and needle not in pid and needle not in name)

    def _selected_pids(self) -> list[str]:
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return [self.table.item(r, 0).text() for r in rows if not self.table.isRowHidden(r)]

    def _on_selection(self) -> None:
        pids = self._selected_pids()
        if len(pids) == 1:
            self._load_into_form(pids[0])

    # ------------------------------------------------------------------ form
    def _reset_form(self) -> None:
        self.editing_pid = None
        for w in (self.name_edit, self.arrival_edit, self.burst_edit, self.priority_edit):
            w.clear()
        self.arrival_edit.setText("0")
        self.priority_edit.setText("0")
        self.pid_edit.setText(next_pid(self.state.processes))
        self.add_btn.setText(f"{Icons.ADD}  Add Process")
        self.cancel_edit_btn.hide()
        self.mode_label.setText("")
        self._show_errors([])

    def _load_into_form(self, pid: str) -> None:
        proc = next((p for p in self.state.processes if p.pid == pid), None)
        if proc is None:
            return
        self.editing_pid = pid
        self.pid_edit.setText(proc.pid)
        self.name_edit.setText(proc.name)
        self.arrival_edit.setText(str(proc.arrival_time))
        self.burst_edit.setText(str(proc.burst_time))
        self.priority_edit.setText(str(proc.priority))
        self.add_btn.setText(f"{Icons.SAVE}  Update Process")
        self.cancel_edit_btn.show()
        self.mode_label.setText(f"Editing {pid}")
        self._show_errors([])

    def _edit_selected(self) -> None:
        pids = self._selected_pids()
        if len(pids) != 1:
            show_error(self, "Edit process", "Select exactly one process to edit.")
            return
        self._load_into_form(pids[0])

    def _show_errors(self, errors: list[str]) -> None:
        self.form_error.setVisible(bool(errors))
        self.form_error.setText("\n".join(f"• {e}" for e in errors))
        mapping = {"Process ID": self.pid_edit, "Arrival": self.arrival_edit,
                   "Burst": self.burst_edit, "Priority": self.priority_edit,
                   "name": self.name_edit, "Duplicate": self.pid_edit}
        flagged = {w for key, w in mapping.items() if any(key in e for e in errors)}
        for w in (self.pid_edit, self.name_edit, self.arrival_edit, self.burst_edit,
                  self.priority_edit):
            w.setProperty("invalid", "true" if w in flagged else "false")
            w.style().unpolish(w)
            w.style().polish(w)

    def _submit(self) -> None:
        try:
            proc = make_process(self.pid_edit.text(), self.arrival_edit.text(),
                                self.burst_edit.text(), self.priority_edit.text() or "0",
                                self.name_edit.text())
            others = [p for p in self.state.processes if p.pid != self.editing_pid]
            if any(p.pid.lower() == proc.pid.lower() for p in others):
                raise ValidationError(f"Duplicate Process ID '{proc.pid}': IDs must be unique.")
            if self.editing_pid is None:
                if len(self.state.processes) >= MAX_PROCESSES:
                    raise ValidationError(f"At most {MAX_PROCESSES} processes are supported.")
                self.state.add_process(proc)
                self.state.notify.emit(f"Added {proc.pid}.")
            else:
                self.state.update_process(self.editing_pid, proc)
                self.state.notify.emit(f"Updated {proc.pid}.")
        except ValidationError as exc:
            self._show_errors(exc.errors)
            return
        self._reset_form()
        self.pid_edit.setFocus()

    # ------------------------------------------------------------------ actions
    def _delete_selected(self) -> None:
        pids = self._selected_pids()
        if not pids:
            show_error(self, "Delete processes", "Select one or more processes first.")
            return
        if confirm(self, "Delete processes", f"Delete {', '.join(pids[:10])}"
                   f"{'…' if len(pids) > 10 else ''}?"):
            self.state.remove_processes(pids)

    def _clear_all(self) -> None:
        if self.state.processes and confirm(self, "Clear all processes",
                                            f"Remove all {len(self.state.processes)} processes?",
                                            ok_text="Clear All"):
            self.state.clear_processes()

    def _load_sample(self) -> None:
        name = self.sample_combo.currentText()
        if confirm_replace(self, self.state, f"the sample '{name}'"):
            self.state.set_processes(sample_processes(name))
            self.state.notify.emit(f"Loaded sample: {name}")

    def _random_dialog(self) -> None:
        card = RandomGeneratorCard()
        if run_dialog(self, card) == "use" and card.processes:
            if confirm_replace(self, self.state, f"{len(card.processes)} random processes"):
                self.state.set_processes(card.processes)
                self.state.notify.emit(f"Generated {len(card.processes)} random processes.")

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import processes", "",
                                              "CSV files (*.csv);;All files (*)")
        if not path:
            return
        try:
            processes = load_processes_csv(path)
        except ValidationError as exc:
            show_error(self, "Import failed", exc)
            return
        if confirm_replace(self, self.state, f"{len(processes)} imported processes"):
            self.state.set_processes(processes)
            self.state.notify.emit(f"Imported {len(processes)} processes.")

    def _export_csv(self) -> None:
        if not self.state.processes:
            show_error(self, "Export", "There are no processes to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export processes", "processes.csv",
                                              "CSV files (*.csv)")
        if path:
            try:
                export_processes_csv(self.state.processes, path)
                self.state.notify.emit("Processes exported.")
            except ExportError as exc:
                show_error(self, "Export failed", exc)


class RandomGeneratorCard(DialogCard):
    """Configure, preview and regenerate a random workload (in-app dialog).

    The dialog returns "use" when the previewed processes should replace the workload.
    """

    def __init__(self):
        super().__init__("Random Process Generator",
                         "Values are drawn uniformly from the ranges below. The first process "
                         "always arrives at t = 0.", kind="info", glyph=Icons.SHUFFLE,
                         choices=[Choice("Regenerate", "regenerate", icon=Icons.SHUFFLE,
                                         left=True, closes=False),
                                  Choice("Cancel", "cancel"),
                                  Choice("Use These Processes", "use", variant="primary",
                                         icon=Icons.CHECK)],
                         default="use", cancel="cancel", width=640)
        self.processes: list[Process] = []

        def spin(low: int, high: int, value: int) -> QSpinBox:
            box = QSpinBox()
            box.setRange(low, high)
            box.setValue(value)
            box.valueChanged.connect(self._generate)
            return box

        self.count = spin(1, 100, 6)
        self.max_arrival = spin(0, 10_000, 10)
        self.min_burst = spin(1, 10_000, 1)
        self.max_burst = spin(1, 10_000, 10)
        self.min_priority = spin(-1000, 1000, 1)
        self.max_priority = spin(-1000, 1000, 5)
        pairs = QGridLayout()
        pairs.setHorizontalSpacing(16)
        pairs.setVerticalSpacing(8)
        entries = [("Number of processes", self.count), ("Maximum arrival time", self.max_arrival),
                   ("Minimum burst time", self.min_burst), ("Maximum burst time", self.max_burst),
                   ("Minimum priority", self.min_priority), ("Maximum priority", self.max_priority)]
        for i, (text, widget) in enumerate(entries):
            caption = label(text, "stat-label")
            widget.setAccessibleName(text)
            pairs.addWidget(caption, (i // 2) * 2, i % 2)
            pairs.addWidget(widget, (i // 2) * 2 + 1, i % 2)
        self.add(pairs)
        self.error = label("", "error", wrap=True)
        self.error.hide()
        self.add(self.error)
        self.preview = make_table(["PID", "Arrival", "Burst", "Priority"])
        self.preview.setMinimumHeight(200)
        self.add(self.preview)
        self.use_btn = self.buttons["use"]
        self.initial_focus = self.count
        self._generate()

    def choose(self, value: object) -> None:
        if value == "regenerate":
            self._generate()
            return
        if value == "use" and not self.processes:
            return
        super().choose(value)

    def _generate(self) -> None:
        cfg = RandomWorkloadConfig(self.count.value(), self.max_arrival.value(),
                                   self.min_burst.value(), self.max_burst.value(),
                                   self.min_priority.value(), self.max_priority.value())
        try:
            self.processes = generate_random_processes(cfg)
            self.error.setText("")
        except ValidationError as exc:
            self.processes = []
            self.error.setText("\n".join(exc.errors))
        was_visible = self.error.isVisibleTo(self)
        self.error.setVisible(bool(self.error.text()))
        if was_visible != self.error.isVisibleTo(self):
            self.changed.emit()
        self.use_btn.setEnabled(bool(self.processes))
        set_table_rows(self.preview, [[p.pid, p.arrival_time, p.burst_time, p.priority]
                                      for p in self.processes])

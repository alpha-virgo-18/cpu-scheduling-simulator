"""Export menu shared by the Simulation and Performance Analysis pages."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import QFileDialog, QMenu, QPushButton, QWidget

from core.models import ScheduleResult
from gui.theme import Icons
from gui.widgets import button, show_error
from reports.exporter import (ExportError, export_metrics_csv, export_pdf_report,
                              export_results_csv, export_timeline_csv)

EXPORTS = [
    ("PDF report…", "report", "PDF report (*.pdf)", export_pdf_report),
    ("Scheduling results (CSV)…", "results", "CSV files (*.csv)", export_results_csv),
    ("Performance metrics (CSV)…", "metrics", "CSV files (*.csv)", export_metrics_csv),
    ("Execution timeline (CSV)…", "timeline", "CSV files (*.csv)", export_timeline_csv),
]


def run_export(parent: QWidget, result: ScheduleResult | None, kind: str,
               notify: Callable[[str], None] | None = None,
               starvation_setting: int = 0) -> str | None:
    if result is None:
        show_error(parent, "Export", "Run or open a simulation first.")
        return None
    for _text, key, filt, func in EXPORTS:
        if key == kind:
            ext = ".pdf" if "pdf" in filt else ".csv"
            default = f"{result.algorithm_key}_{key}{ext}"
            path, _ = QFileDialog.getSaveFileName(parent, "Export", default, filt)
            if not path:
                return None
            try:
                if key == "report":  # the report flags starving processes like the app does
                    func(result, path, starvation_setting=starvation_setting)
                else:
                    func(result, path)
            except ExportError as exc:
                show_error(parent, "Export failed", exc)
                return None
            if notify:
                notify(f"Exported {key} to {path}")
            return path
    raise ValueError(kind)


def export_button(parent: QWidget, get_result: Callable[[], ScheduleResult | None],
                  notify: Callable[[str], None] | None = None,
                  get_starvation: Callable[[], int] = lambda: 0) -> QPushButton:
    btn = button("Export", icon=Icons.EXPORT, tooltip="Export results as PDF or CSV")
    menu = QMenu(btn)
    for text, key, _f, _fn in EXPORTS:
        menu.addAction(text, lambda k=key: run_export(parent, get_result(), k, notify,
                                                      get_starvation()))
    btn.setMenu(menu)
    return btn

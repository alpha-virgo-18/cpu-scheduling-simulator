"""Smoke test of a built (or source) copy of the app, without touching the user's data.

    "CPU Scheduling Simulator.exe" --self-test result.json
    venv\\Scripts\\python.exe main.py --self-test result.json

Uses a temporary data folder and an off-screen window: continues as a guest, runs every
algorithm and the battle, opens every page (charts included), exports a PDF report and a CSV
file, and checks that the Google OAuth client can be read. Writes a JSON summary and returns 0
when everything worked. packaging/build.py runs it on every new build.
"""
from __future__ import annotations

import json
import sys
import tempfile
import traceback
from pathlib import Path


def run(report: Path) -> int:
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv[:1])
    result: dict = {"frozen": bool(getattr(sys, "frozen", False)), "steps": [], "ok": False}

    def step(name: str) -> None:
        result["steps"].append(name)
        app.processEvents()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        folder = Path(tmp)
        window = None
        try:
            import gui.account_dialogs as account_dialogs
            import gui.tutorial as tutorial
            account_dialogs.ask_import_legacy = lambda *a, **k: "later"
            tutorial.ask_take_tour = lambda *a, **k: "later"
            import main
            from core.process import DEFAULT_SAMPLE, sample_processes
            from core.scheduler import ALGORITHMS
            from gui.main_window import NAVIGATION
            from reports.exporter import export_pdf_report, export_results_csv
            state, window = main.create_app_window(folder / "selftest.db", folder / "settings.json")
            window.setAttribute(Qt.WA_DontShowOnScreen)
            window.resize(1280, 800)
            window.show()
            step("window")
            result["google_configured"] = state.google_configured
            if state.google_configured:
                state.google_config()  # parses and validates the client file
                step("google client")
            from auth.secure_store import read_session_token, write_session_token
            write_session_token(folder / "session.json", "selftest-token")
            if ("selftest-token" in (folder / "session.json").read_text(encoding="utf-8")
                    or read_session_token(folder / "session.json") != "selftest-token"):
                raise RuntimeError("the Remember-me token is not encrypted correctly")
            step("remember-me encryption")
            state.continue_as_guest()
            state.set_processes(sample_processes(DEFAULT_SAMPLE))
            for key in ALGORITHMS:
                state.run_simulation(key)
            step(f"{len(ALGORITHMS)} algorithms")
            state.run_battle()
            step("battle")
            state.run_simulation("rr")
            for _section, key, *_rest in NAVIGATION:
                window.navigate(key)
                for _ in range(3):
                    app.processEvents()
            step(f"{len(NAVIGATION)} pages")
            export_pdf_report(state.current_result, folder / "report.pdf")
            export_results_csv(state.current_result, folder / "results.csv")
            sizes = [(folder / n).stat().st_size for n in ("report.pdf", "results.csv")]
            if min(sizes) == 0:
                raise RuntimeError("an export is empty")
            step("PDF + CSV export")
            result["avg_waiting_rr"] = round(state.current_result.metrics.avg_waiting_time, 2)
            result["ok"] = True
        except Exception:  # report every failure in the summary
            result["error"] = traceback.format_exc()
        finally:
            if window is not None:
                window.close()
                app.processEvents()
    Path(report).write_text(json.dumps(result, indent=1), encoding="utf-8")
    return 0 if result["ok"] else 1

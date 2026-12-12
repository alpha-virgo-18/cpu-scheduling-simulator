r"""Capture fresh screenshots of the desktop app for the website.

Usage (from the project folder, with the app's virtual environment):
    venv\Scripts\python.exe website\scripts\capture_app_screenshots.py [output_folder]

The app is started off-screen with a temporary database in the system temp folder
(deleted afterwards). A demo account ("Demo Student", demo@example.com) and the
built-in sample datasets are used, so no personal data appears in the images.
The app's own files are only read, never changed. Default output folder:
website/scripts/.captures (ignored by Git); then run `npm run images` in website/.
"""
from __future__ import annotations

import gc
import sys
import tempfile
from dataclasses import replace
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_DIR))

DEFAULT_OUT = Path(__file__).resolve().parent / ".captures"
DEMO_NAME = "Demo Student"
DEMO_EMAIL = "demo@example.com"


def capture(out: Path) -> list[Path]:
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QScrollArea

    app = QApplication.instance() or QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    import gui.account_dialogs as account_dialogs
    import gui.tutorial as tutorial
    account_dialogs.show_recovery_code = lambda *a, **k: None
    account_dialogs.ask_import_legacy = lambda *a, **k: "later"
    tutorial.ask_take_tour = lambda *a, **k: "later"
    from core.models import SchedulerConfig
    from core.process import sample_processes
    from gui.widgets import Toast
    import main as app_main
    from main import create_app_window

    # The installed app ships its Google client, so its sign-in screen shows the button
    # enabled. Point the temporary profile at the project's client file (read in place,
    # never copied) so the screenshot matches what users see.
    bundled = PROJECT_DIR / app_main.GOOGLE_CLIENT_FILE
    app_main.google_client_path = lambda settings_path, *a, **k: bundled

    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []

    def save(widget, name: str) -> None:
        for _ in range(3):
            app.processEvents()
        for toast in widget.findChildren(Toast):
            toast.hide()
        path = out / f"{name}.png"
        widget.grab().save(str(path), "PNG")
        written.append(path)

    def scroll_to(page, widget, margin: int = 16) -> None:
        app.processEvents()
        area = page.findChild(QScrollArea)
        y = widget.mapTo(area.widget(), QPoint(0, 0)).y()
        area.verticalScrollBar().setValue(max(y - margin, 0))
        app.processEvents()

    def scroll_top(page) -> None:
        area = page.findChild(QScrollArea)
        if area is not None:
            area.verticalScrollBar().setValue(0)
        app.processEvents()

    with tempfile.TemporaryDirectory(prefix="cpu_sim_site_") as tmp:
        folder = Path(tmp)
        (folder / "settings.json").write_text('{"theme": "light"}', encoding="utf-8")
        state, window = create_app_window(folder / "cpu_scheduler.db", folder / "settings.json")
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.resize(1440, 900)
        window.show()

        save(window, "light_signin")
        state.set_theme("dark")
        save(window, "dark_signin")

        state.sign_up(DEMO_NAME, DEMO_EMAIL, "demo-password-1", "demo-password-1")
        mixed = sample_processes("Mixed workload (8 processes)")
        state.set_processes(mixed)
        state.set_config(SchedulerConfig(time_quantum=3, context_switch_enabled=True,
                                         context_switch_cost=1))
        for key in ("fcfs", "sjf", "rr"):
            state.run_simulation(key)
        state.run_battle()

        for theme in ("dark", "light"):
            state.set_theme(theme)
            state.set_processes(mixed)
            state.set_config(SchedulerConfig(time_quantum=3, context_switch_enabled=True,
                                             context_switch_cost=1))
            state.run_simulation("rr")
            for key in ("dashboard", "processes", "algorithms"):
                window.navigate(key)
                scroll_top(window.pages[key])
                save(window, f"{theme}_{key}")
            window.navigate("simulation")
            simulation = window.pages["simulation"]
            scroll_top(simulation)
            simulation.set_time(9)
            save(window, f"{theme}_simulation")
            for key in ("analysis", "battle"):
                window.navigate(key)
                scroll_top(window.pages[key])
                save(window, f"{theme}_{key}")
            window.navigate("history")
            history = window.pages["history"]
            history.table.selectAll()
            history._compare()
            save(window, f"{theme}_history")

            window.start_tour()
            window.tour.go(3)  # "Read the Gantt chart"
            for _ in range(3):
                app.processEvents()
            save(window, f"{theme}_tour")
            window.tour.skip()

            demo = sample_processes("Starvation demo (8 processes)")
            state.set_processes(demo)
            state.set_config(replace(SchedulerConfig(time_quantum=2), aging_interval=2))
            state.run_simulation("mlfq")
            window.navigate("simulation")
            simulation.set_time(9)
            scroll_to(simulation, simulation.playback_card)
            save(window, f"{theme}_mlfq")
            algorithms = window.pages["algorithms"]
            window.navigate("algorithms")
            algorithms._compare_aging()
            scroll_to(algorithms, algorithms.aging_card)
            save(window, f"{theme}_aging")
            state.set_processes(sample_processes("Classic textbook (4 processes)"))
            algorithms._run_sweep()
            scroll_to(algorithms, algorithms.sweep_card)
            save(window, f"{theme}_sweep")
            state.run_simulation("fcfs")
            analysis = window.pages["analysis"]
            window.navigate("analysis")
            scroll_to(analysis, analysis.fair_card)
            save(window, f"{theme}_fairness")
            scroll_top(algorithms)

        window.close()
        app.processEvents()
        del state, window
        gc.collect()
    return written


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_OUT
    paths = capture(out)
    print(f"Wrote {len(paths)} screenshots to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

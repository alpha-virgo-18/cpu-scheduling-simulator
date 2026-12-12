r"""Rebuild docs/User_Manual.pdf with fresh screenshots of the running app.

Usage (from the project folder):
    venv\Scripts\python.exe docs\build_manual.py

The app is started off-screen with a temporary database inside exports\ (deleted
afterwards); a demo account and the built-in sample data are used, so no personal data
appears in the manual. Screenshots are saved to docs\manual_images\.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))

IMAGES_DIR = PROJECT_DIR / "docs" / "manual_images"
OUTPUT = PROJECT_DIR / "docs" / "User_Manual.pdf"
DEMO_CODE = "K7Q2M-9XWPA-3HZRT-B6N4C"  # example only, not a real recovery code


def capture(images_dir: Path) -> dict[str, Path]:
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication(sys.argv)
    app.setFont(QFont("Segoe UI", 10))

    import gui.account_dialogs as account_dialogs
    import gui.tutorial as tutorial
    account_dialogs.show_recovery_code = lambda *a, **k: None  # captured separately below
    account_dialogs.ask_import_legacy = lambda *a, **k: "later"
    tutorial.ask_take_tour = lambda *a, **k: "later"
    from core.models import SchedulerConfig
    from core.process import sample_processes
    from gui.dialogs import open_dialog
    from gui.process_page import RandomGeneratorCard
    from main import create_app_window

    images_dir.mkdir(parents=True, exist_ok=True)
    shots: dict[str, Path] = {}

    def save(widget, key: str) -> None:
        app.processEvents()
        from gui.widgets import Toast
        for toast in widget.findChildren(Toast):  # transient notices would cover content
            toast.hide()
        path = images_dir / f"{key}.jpg"
        widget.grab().save(str(path), "JPG", 88)
        shots[key] = path

    def scroll_to(page, widget, margin: int = 16) -> None:
        """Scroll a page so ``widget`` is at the top of the visible area."""
        from PySide6.QtCore import QPoint
        from PySide6.QtWidgets import QScrollArea
        app.processEvents()
        area = page.findChild(QScrollArea)
        y = widget.mapTo(area.widget(), QPoint(0, 0)).y()
        area.verticalScrollBar().setValue(max(y - margin, 0))
        app.processEvents()

    work = PROJECT_DIR / "exports"
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work, prefix="manual_build_") as tmp:
        folder = Path(tmp)
        (folder / "settings.json").write_text('{"theme": "light"}', encoding="utf-8")
        state, window = create_app_window(folder / "cpu_scheduler.db", folder / "settings.json")
        window.setAttribute(Qt.WA_DontShowOnScreen)
        window.resize(1280, 800)
        window.show()
        save(window, "signin")
        window.auth.show_panel("sign_up")
        save(window, "signup")

        # In-app dialogs are drawn inside the window: open without waiting, grab, close.
        card = account_dialogs.RecoveryCodeCard(DEMO_CODE, "Save your recovery code")
        open_dialog(window, card)
        save(window, "recovery")
        card.dismiss()

        state.sign_up("Ayesha Khan", "ayesha@example.com", "demo-password-1", "demo-password-1")
        state.set_processes(sample_processes("Classic textbook (4 processes)"))
        state.set_config(SchedulerConfig(time_quantum=2))
        for key in ("fcfs", "sjf", "rr"):
            state.run_simulation(key)
        state.run_battle()

        for key in ("dashboard", "processes", "algorithms"):
            window.navigate(key)
            save(window, key)
        window.navigate("processes")
        generator = RandomGeneratorCard()
        open_dialog(window, generator)
        save(window, "random")
        generator.dismiss()

        window.navigate("simulation")
        window.pages["simulation"].set_time(9)
        save(window, "simulation")
        for key in ("analysis", "battle"):
            window.navigate(key)
            save(window, key)
        window.navigate("history")
        history = window.pages["history"]
        history.table.selectAll()
        history._compare()
        save(window, "history")
        window.navigate("settings")
        save(window, "settings")

        window.start_tour()
        window.tour.go(3)  # "Read the Gantt chart"
        for _ in range(3):
            app.processEvents()
        save(window, "tour")
        window.tour.skip()

        # ---- MLFQ, aging and fairness, quantum sweep
        from dataclasses import replace
        demo = sample_processes("Starvation demo (8 processes)")
        state.set_processes(demo)
        state.set_config(replace(SchedulerConfig(time_quantum=2), aging_interval=2))
        state.run_simulation("mlfq")
        window.navigate("simulation")
        simulation = window.pages["simulation"]
        simulation.set_time(9)
        scroll_to(simulation, simulation.playback_card)
        save(window, "mlfq_simulation")
        algorithms = window.pages["algorithms"]
        window.navigate("algorithms")
        scroll_to(algorithms, algorithms.mlfq_levels.parentWidget())
        save(window, "mlfq_settings")
        algorithms._compare_aging()
        scroll_to(algorithms, algorithms.aging_card)
        save(window, "aging")
        state.set_processes(sample_processes("Classic textbook (4 processes)"))
        algorithms._run_sweep()
        scroll_to(algorithms, algorithms.sweep_card)
        save(window, "sweep")
        state.run_simulation("fcfs")
        analysis = window.pages["analysis"]
        window.navigate("analysis")
        scroll_to(analysis, analysis.fair_card)
        save(window, "fairness")
        window.close()
        app.processEvents()
        del state, window  # release the temporary database before the folder is removed
        import gc
        gc.collect()
    return shots


def main() -> int:
    from reports.manual import build_user_manual

    images = capture(IMAGES_DIR)
    path = build_user_manual(OUTPUT, images)
    print(f"Wrote {path} ({path.stat().st_size / 1024:.0f} KB) with {len(images)} screenshots.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

r"""QA harness: drive the real GUI through every page and edge case and report problems.

Usage (from the project folder):
    venv\Scripts\python.exe tools\qa_harness.py [output_dir] [scenario,scenario,...]

Scenarios: empty, invalid, one, many, many500, huge, long, resize, themeplay, delopen,
corrupt, experr, walk, settings (default: all). Takes about 10 minutes for all of them.

The app runs on the native Windows platform (real fonts) with its windows kept
off-screen. Dialogs are replaced by recorders; screenshots and a findings list
(PASS / FAIL / INFO) are written to the output folder (default: a temporary folder).
Unlike the pytest suite this is an exploratory QA tool, so timings are reported as INFO.
"""
import importlib
import os
import sys
import tempfile
import time
import traceback
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_DIR))
from PySide6.QtCore import QCoreApplication, QEvent, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication, QFileDialog, QScrollArea, QWidget

app = QApplication(sys.argv)
app.setFont(QFont("Segoe UI", 10))

from core.models import Process, SchedulerConfig, PriorityOrder  # noqa: E402
from core.process import (ValidationError, generate_random_processes, RandomWorkloadConfig,  # noqa: E402
                          sample_processes)

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(tempfile.mkdtemp(prefix="cpu_sched_qa_"))
OUT.mkdir(parents=True, exist_ok=True)
ONLY = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
print(f"Writing screenshots and temporary data to {OUT}")
WORK = Path(tempfile.mkdtemp(dir=OUT))

GUI_MODULES = ["gui.widgets", "gui.process_page", "gui.algorithm_page", "gui.simulation_page",
               "gui.analysis_page", "gui.battle_page", "gui.history_page", "gui.settings_page",
               "gui.dashboard", "gui.export_actions", "gui.charts"]

ERRORS_SHOWN: list[str] = []      # show_error dialogs (expected for invalid actions)
CONFIRMS: list[str] = []
UNCAUGHT: list[str] = []          # exceptions escaping Qt slots -> real bugs
FINDINGS: list[tuple[str, str, str]] = []  # (scenario, PASS/FAIL/INFO, text)


def hook(exc_type, exc, tb):
    UNCAUGHT.append("".join(traceback.format_exception(exc_type, exc, tb))[-1500:])


sys.excepthook = hook

for name in GUI_MODULES:
    module = importlib.import_module(name)
    if hasattr(module, "confirm"):
        setattr(module, "confirm", lambda _p, title, *a, **k: CONFIRMS.append(title) or True)
    if hasattr(module, "show_error"):
        setattr(module, "show_error", lambda _p, title, err: ERRORS_SHOWN.append(f"{title}: {err}"))

import gui.account_dialogs  # noqa: E402
import gui.tutorial  # noqa: E402
gui.tutorial.ask_take_tour = lambda *a, **k: "later"  # never block on the welcome prompt
gui.account_dialogs.ask_import_legacy = lambda *a, **k: "later"
gui.account_dialogs.show_recovery_code = lambda *a, **k: None
from main import create_app_window  # noqa: E402


def check(scenario, ok, text):
    FINDINGS.append((scenario, "PASS" if ok else "FAIL", text))


def info(scenario, text):
    FINDINGS.append((scenario, "INFO", text))


QA_PASSWORD = "qa-password-1"


def qa_email(name):
    return f"qa-{name}@example.com"


def new_window(name, theme="dark", db=None, size=(1440, 900), sign_up=True):
    """A fresh app window; by default a QA account is created and signed in."""
    folder = WORK / name
    folder.mkdir(exist_ok=True)
    (folder / "settings.json").write_text('{"theme": "%s"}' % theme)
    state, w = create_app_window(db or folder / "t.db", folder / "settings.json")
    w.setAttribute(Qt.WA_DontShowOnScreen)
    w.resize(*size)
    w.show()
    app.processEvents()
    if sign_up and state.accounts is not None:
        state.sign_up("QA Tester", qa_email(name), QA_PASSWORD, QA_PASSWORD)
        app.processEvents()
    return state, w


def close(w):
    w.close()
    w.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()


def shot(w, name, full_page=None):
    app.processEvents()
    if full_page:
        body = w.pages[full_page].findChild(QWidget, "PageBody")
        body.grab().save(str(OUT / f"{name}.png"))
    else:
        w.grab().save(str(OUT / f"{name}.png"))


def h_overflow(w, key):
    """True if the page content is wider than its viewport (horizontal scrolling)."""
    page = w.pages[key]
    scroll = page.findChild(QScrollArea)
    if scroll is None:
        return False
    body = scroll.widget()
    return body.minimumSizeHint().width() > scroll.viewport().width() + 1


def save_dialog(path):
    QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(path), ""))


def open_dialog(path):
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (str(path), ""))


def timed(fn):
    t = time.perf_counter()
    fn()
    app.processEvents()
    return time.perf_counter() - t


# --------------------------------------------------------------------------- scenarios

def s_empty():
    S = "empty input"
    state, w = new_window("empty")
    n0 = len(ERRORS_SHOWN)
    sim = w.pages["simulation"]
    w.navigate("simulation")
    sim._run()
    check(S, any("Cannot run" in e for e in ERRORS_SHOWN[n0:]), "Run with no processes shows an error")
    for fn in (sim.play, sim.reset, sim.step_forward, sim.step_back, sim.skip_to_end, sim.toggle_play):
        fn()
    sim.gantt.zoom_in(); sim.gantt.zoom_out(); sim.gantt.reset_zoom(); sim.gantt.export()
    w.pages["algorithms"]._run()
    check(S, w.current_page_key() == "processes", "Algorithm page Run with no processes redirects to Process Manager")
    w.pages["algorithms"]._compare_overhead()
    w.pages["battle"]._run(); w.pages["battle"]._export()
    from gui.export_actions import run_export
    run_export(w, None, "report")
    pp = w.pages["processes"]
    pp._export_csv(); pp._delete_selected(); pp._edit_selected(); pp._clear_all()
    hp = w.pages["history"]
    w.navigate("history")
    hp._open(); hp._compare(); hp._delete(); hp._clear_all()
    w.pages["settings"]._clear_history()
    d = w.pages["dashboard"]
    d._new_simulation()
    check(S, w.current_page_key() == "processes", "Dashboard 'Create New Simulation' with no processes goes to Process Manager")
    for key in w.pages:
        w.navigate(key)
        app.processEvents()
    msgs = ERRORS_SHOWN[n0:]
    info(S, f"{len(msgs)} error dialogs shown for invalid actions: " + " | ".join(m.split(':')[0] for m in msgs))
    check(S, not any("Clear" in m for m in msgs), "Clear history on empty DB is silent (no dialog) — acceptable")
    shot(w, "empty_simulation")
    close(w)


def s_invalid_form():
    S = "invalid input"
    state, w = new_window("invalid")
    pp = w.pages["processes"]
    cases = [
        ("", "0", "5", "0", "", "Process ID is required"),
        ("P" * 21, "0", "5", "0", "", "at most 20"),
        ("P,1", "0", "5", "0", "", "cannot contain"),
        ("P1", "abc", "5", "0", "", "Arrival Time must be a whole number"),
        ("P1", "-1", "5", "0", "", "cannot be negative"),
        ("P1", "2.5", "5", "0", "", "whole number"),
        ("P1", "0", "0", "0", "", "greater than zero"),
        ("P1", "0", "-4", "0", "", "greater than zero"),
        ("P1", "0", "99999999", "0", "", "at most"),
        ("P1", "0", "5", "1.5", "", "Priority must be a whole number"),
        ("P1", "0", "5", "0", "N" * 41, "at most 40"),
        ("P1", "", "5", "0", "", "Arrival Time is required"),
    ]
    for pid, at, bt, pr, name, expect in cases:
        pp.pid_edit.setText(pid); pp.arrival_edit.setText(at); pp.burst_edit.setText(bt)
        pp.priority_edit.setText(pr); pp.name_edit.setText(name)
        pp._submit()
        check(S, expect in pp.form_error.text() and not state.processes,
              f"form rejects pid={pid[:8]!r} at={at!r} bt={bt!r} pr={pr!r} name_len={len(name)} -> '{expect}'"
              + ("" if expect in pp.form_error.text() else f" (got: {pp.form_error.text()!r})"))
    # whitespace trimmed, html-ish characters
    pp.pid_edit.setText("  P7  "); pp.arrival_edit.setText(" 3 "); pp.burst_edit.setText("4"); pp.priority_edit.setText("")
    pp.name_edit.setText("")
    pp._submit()
    check(S, [p.pid for p in state.processes] == ["P7"], "whitespace around values is trimmed; empty priority = 0")
    pp.pid_edit.setText("<b>X</b>"); pp.arrival_edit.setText("0"); pp.burst_edit.setText("2"); pp.priority_edit.setText("0")
    pp._submit()
    accepted = any(p.pid == "<b>X</b>" for p in state.processes)
    info(S, f"PID '<b>X</b>' accepted by form: {accepted}")
    pp.name_edit.setText("R&D <build> job")
    pp.pid_edit.setText("P8"); pp.arrival_edit.setText("0"); pp.burst_edit.setText("3"); pp._submit()
    # edit into duplicate
    state.set_processes(sample_processes())
    pp._load_into_form("P2")
    pp.pid_edit.setText("P1")
    pp._submit()
    check(S, "Duplicate" in pp.form_error.text(), "editing a process to an existing ID is rejected")
    pp._reset_form()
    # CSV edge cases
    cases = {
        "empty.csv": (b"", "empty"),
        "header_only.csv": (b"pid,arrival,burst\n", "no process rows"),
        "semicolon.csv": (b"pid;arrival;burst\nP1;0;5\nP2;1;3\n", None),
        "bom.csv": ("\ufeffpid,arrival_time,burst_time\nP1,0,5\n".encode("utf-8"), None),
        "binary.csv": (bytes(range(256)) * 4, "not a text CSV"),
        "bad_rows.csv": (b"pid,arrival,burst,priority\nP1,0,5,1\nP2,-1,0,x\n,3,4,0\n", "Row 3"),
        "dupes.csv": (b"pid,arrival,burst\nP1,0,5\np1,1,3\n", "Duplicate"),
        "excel_latin1.csv": ("pid,name,arrival,burst\nP1,Caf\xe9,0,5\n".encode("latin-1"), None),
        "too_many.csv": (("pid,arrival,burst\n" + "".join(f"P{i},0,1\n" for i in range(501))).encode(), "At most 500"),
    }
    for fname, (content, expect) in cases.items():
        path = WORK / fname
        path.write_bytes(content)
        open_dialog(path)
        n0 = len(ERRORS_SHOWN)
        state.set_processes([])
        pp._import_csv()
        err = " ".join(ERRORS_SHOWN[n0:])
        if expect is None:
            check(S, bool(state.processes) and not err, f"CSV {fname} imports" + (f" (error: {err[:160]})" if err else ""))
        else:
            check(S, expect in err, f"CSV {fname} rejected with '{expect}'" + ("" if expect in err else f" (got: {err[:160]!r})"))
    open_dialog(WORK / "does_not_exist.csv")
    n0 = len(ERRORS_SHOWN)
    pp._import_csv()
    check(S, len(ERRORS_SHOWN) > n0, "CSV import of a missing file shows an error")
    close(w)


def s_one_process():
    S = "1 process"
    state, w = new_window("one")
    state.set_processes([Process("P1", 3, 4)])
    for key in ("fcfs", "sjf", "srtf", "rr", "priority_np", "priority_p", "mlfq"):
        r = state.run_simulation(key)
        check(S, r.metrics.total_time == 7 and r.metrics.idle_time == 3 and r.context_switches == 0,
              f"{key}: total 7, idle 3, no switches")
    sweep_page = w.pages["algorithms"]
    sweep_page._run_sweep()
    check(S, sweep_page.sweep_table.rowCount() == 4, "quantum sweep with one process: q = 1..4")
    w.navigate("simulation")
    sim = w.pages["simulation"]
    sim.reset()
    for _ in range(10):
        sim.step_forward()
    check(S, sim.t == 7 and sim.cpu_title.text() == "Finished", "playback reaches the end and shows Finished")
    w.navigate("analysis"); w.navigate("battle"); w.pages["battle"]._run()
    check(S, w.pages["battle"].table.rowCount() == 7, "battle runs with one process")
    from gui.export_actions import run_export
    for kind, ext in (("report", "pdf"), ("results", "csv"), ("metrics", "csv"), ("timeline", "csv")):
        out = WORK / f"one_{kind}.{ext}"
        save_dialog(out)
        run_export(w, state.current_result, kind)
        check(S, out.exists() and out.stat().st_size > 0, f"export {kind} works")
    shot(w, "one_battle", "battle")
    close(w)


def s_many(n=150, label="150"):
    S = f"{label} processes"
    state, w = new_window(f"many{n}")
    procs = generate_random_processes(RandomWorkloadConfig(n, 300, 1, 20, 1, 10, seed=5))
    t = timed(lambda: state.set_processes(procs))
    info(S, f"set_processes + table refresh: {t:.2f}s")
    state.set_config(SchedulerConfig(time_quantum=3, context_switch_enabled=True, context_switch_cost=1))
    for key in ("fcfs", "srtf", "rr"):
        t = timed(lambda k=key: state.run_simulation(k))
        info(S, f"run {key} (incl. autosave + hidden page updates): {t:.2f}s, segments {len(state.current_result.segments)}")
    t = timed(lambda: w.navigate("simulation"))
    info(S, f"open Simulation page (Gantt render): {t:.2f}s")
    check(S, t < 3.0, f"Simulation page opens in < 3 s ({t:.2f}s)")
    sim = w.pages["simulation"]
    sim.reset()
    t = timed(lambda: [sim.step_forward() for _ in range(10)]) / 10
    info(S, f"one playback step: {t*1000:.0f} ms")
    check(S, t < 0.25, f"playback step < 250 ms ({t*1000:.0f} ms)")
    sim.set_time(state.current_result.total_time // 3)
    check(S, not h_overflow(w, "simulation"), "Simulation page has no horizontal overflow with many processes")
    shot(w, f"many{n}_simulation_full", "simulation")
    t = timed(lambda: w.navigate("analysis"))
    info(S, f"open Analysis page: {t:.2f}s")
    shot(w, f"many{n}_analysis_full", "analysis")
    t = timed(lambda: w.pages["battle"]._run())
    info(S, f"battle run: {t:.2f}s")
    t = timed(lambda: w.navigate("battle"))
    info(S, f"open Battle page: {t:.2f}s")
    t = timed(lambda: w.navigate("dashboard"))
    info(S, f"open Dashboard: {t:.2f}s")
    shot(w, f"many{n}_dashboard")
    t = timed(lambda: w.navigate("processes"))
    info(S, f"open Process Manager: {t:.2f}s")
    from gui.export_actions import run_export
    out = WORK / f"many{n}.pdf"
    save_dialog(out)
    t = timed(lambda: run_export(w, state.current_result, "report"))
    check(S, out.exists() and out.stat().st_size > 0, f"PDF export with {n} processes ({t:.2f}s)")
    for key in w.pages:
        w.navigate(key)
        if h_overflow(w, key):
            check(S, False, f"page '{key}' overflows horizontally")
    close(w)


def s_huge():
    S = "huge values"
    state, w = new_window("huge")
    procs = [Process("P1", 0, 10_000_000), Process("P2", 9_999_999, 10_000_000, 1),
             Process("P3", 5, 3, 2)]
    state.set_processes(procs)
    for key in ("fcfs", "sjf", "srtf", "priority_np", "priority_p", "mlfq"):
        t = timed(lambda k=key: state.run_simulation(k))
        check(S, t < 2, f"{key} with 10,000,000-unit bursts runs in {t:.2f}s")
    state.set_config(SchedulerConfig(aging_interval=1))
    t = timed(lambda: state.run_simulation("priority_p"))
    check(S, t < 2, f"priority_p with aging every 1 unit on huge bursts runs in {t:.2f}s")
    state.set_config(SchedulerConfig(mlfq_quanta=(1, 1)))
    n0 = len(ERRORS_SHOWN)
    w.pages["simulation"].algo_combo.setCurrentIndex(w.pages["simulation"].algo_combo.findData("mlfq"))
    t = timed(lambda: w.pages["simulation"]._run())
    check(S, t < 2 and len(ERRORS_SHOWN) > n0, f"MLFQ with quantum 1 at every level on huge bursts is "
          f"refused quickly ({t:.2f}s): " + (ERRORS_SHOWN[-1][:120] if len(ERRORS_SHOWN) > n0 else "no error"))
    state.set_config(SchedulerConfig())
    t = timed(lambda: w.pages["algorithms"]._run_sweep())
    sweep = w.pages["algorithms"].sweep
    check(S, sweep is not None and t < 15, f"quantum sweep on huge bursts finishes in {t:.2f}s "
          f"({len(sweep.points) if sweep else 0} quanta from {sweep.points[0].quantum if sweep else '?'})")
    state.set_config(SchedulerConfig(time_quantum=1))
    n0 = len(ERRORS_SHOWN)
    w.navigate("simulation")
    w.pages["simulation"].algo_combo.setCurrentIndex(w.pages["simulation"].algo_combo.findData("rr"))
    t = timed(lambda: w.pages["simulation"]._run())
    check(S, t < 2 and len(ERRORS_SHOWN) > n0, f"RR quantum 1 on huge bursts is refused quickly ({t:.2f}s): "
          + (ERRORS_SHOWN[-1][:140] if len(ERRORS_SHOWN) > n0 else "no error"))
    state.set_config(SchedulerConfig(time_quantum=1_000_000))
    t = timed(lambda: state.run_simulation("rr"))
    info(S, f"RR quantum 1,000,000: {t:.2f}s, {len(state.current_result.segments)} segments")
    sim = w.pages["simulation"]
    t = timed(lambda: w.navigate("simulation"))
    sim.reset(); sim.step_forward(); sim.slider.setValue(15_000_000)
    check(S, sim.t == 15_000_000, "slider can scrub to t = 15,000,000")
    shot(w, "huge_simulation_full", "simulation")
    from gui.export_actions import run_export
    out = WORK / "huge.pdf"
    save_dialog(out)
    run_export(w, state.current_result, "report")
    check(S, out.exists(), "PDF export with huge values")
    w.navigate("analysis"); shot(w, "huge_analysis_full", "analysis")
    close(w)


def s_long_names():
    S = "long names"
    state, w = new_window("long")
    procs = [Process(f"ProcessWithLongID_{i:02d}", i, 3 + i % 4, i % 3, "N" * 30 + f" name {i:02d}  xx")
             for i in range(1, 7)]
    procs.append(Process("Q&A<b>", 2, 2, 1, "R&D <build> job"))
    try:
        state.set_processes(procs)
    except ValidationError as exc:
        info(S, f"set_processes refused: {exc}")
        state.set_processes(procs[:-1])
    state.run_simulation("rr")
    for key in ("processes", "simulation", "analysis"):
        w.navigate(key)
        shot(w, f"long_{key}_full", key)
        check(S, not h_overflow(w, key), f"page '{key}' has no horizontal overflow with 20-char PIDs")
    w.pages["simulation"].set_time(5); shot(w, "long_simulation_t5_full", "simulation")
    from gui.export_actions import run_export
    out = WORK / "long.pdf"
    save_dialog(out)
    n0 = len(UNCAUGHT) + len(ERRORS_SHOWN)
    try:
        run_export(w, state.current_result, "report")
        ok = out.exists()
    except Exception as exc:  # noqa: BLE001
        ok = False
        info(S, f"PDF export raised {type(exc).__name__}: {exc}")
    check(S, ok and len(UNCAUGHT) + len(ERRORS_SHOWN) == n0, "PDF export with long / special-character names")
    close(w)


def s_resize():
    S = "resize"
    state, w = new_window("resize")
    state.set_processes(sample_processes("Mixed workload (8 processes)"))
    state.run_simulation("rr"); state.run_battle()
    info(S, f"minimum window size: {w.minimumSize().width()}x{w.minimumSize().height()}")
    for size in ((1180, 740), (960, 560)):
        w.resize(*size); app.processEvents()
        actual = (w.width(), w.height())
        for key in w.pages:
            w.navigate(key); app.processEvents()
            if h_overflow(w, key):
                check(S, False, f"{size}: page '{key}' needs horizontal scrolling")
        shot(w, f"resize_{size[0]}x{size[1]}_simulation")
        w.navigate("dashboard"); shot(w, f"resize_{size[0]}x{size[1]}_dashboard")
        info(S, f"requested {size}, actual {actual}")
    w.resize(2400, 1300); app.processEvents()
    w.navigate("simulation"); shot(w, "resize_2400_simulation")
    close(w)


def s_theme_playback():
    S = "theme during playback"
    state, w = new_window("themeplay")
    state.set_processes(sample_processes()); state.set_config(SchedulerConfig(time_quantum=2))
    state.run_simulation("rr")
    w.navigate("simulation")
    sim = w.pages["simulation"]
    sim.reset(); sim.play()
    for _ in range(3): sim._tick()
    n0 = len(UNCAUGHT)
    state.set_theme("light")
    for _ in range(3): sim._tick()
    check(S, sim.timer.isActive() and sim.t == 6, f"playback continues after theme switch (t={sim.t})")
    check(S, sim.gantt.art is not None and sim.gantt.art.cursor is not None and sim.gantt.art.cursor.get_visible(),
          "Gantt cursor visible after theme switch")
    shot(w, "theme_playback_light")
    state.set_theme("dark"); sim._tick()
    check(S, len(UNCAUGHT) == n0, "no exceptions while switching theme during playback")
    sim.pause()
    w.navigate("dashboard")
    check(S, not sim.timer.isActive(), "playback pauses when leaving the page")
    close(w)


def s_delete_open():
    S = "delete open run"
    state, w = new_window("delopen")
    state.set_processes(sample_processes())
    state.run_simulation("fcfs"); state.run_simulation("sjf")
    sim = w.pages["simulation"]; hp = w.pages["history"]; ap = w.pages["analysis"]
    w.navigate("history"); hp.refresh()
    first = next(r for r in range(hp.table.rowCount()) if hp.table.item(r, 0).text() == "1")
    hp.table.selectRow(first)
    hp._open()
    check(S, state.current_result_id == 1 and "Saved #1" in sim.save_btn.text(), "opened run #1 shows 'Saved #1'")
    w.navigate("analysis")
    ap.selector.setCurrentIndex(ap.selector.findData(2))
    check(S, ap.result is not None and ap.result.algorithm_key == "sjf", "analysis shows run #2 when selected")
    w.navigate("history")
    hp.table.selectAll()
    hp._delete()
    check(S, state.history.count() == 0, "both runs deleted")
    check(S, sim.save_btn.isEnabled() and "Save to History" in sim.save_btn.text(),
          "Simulation page offers 'Save to History' again after the open run is deleted")
    w.navigate("analysis")
    check(S, ap.selector.count() == 1 and "saved #" not in ap.selector.itemText(0),
          f"analysis selector no longer lists deleted runs ({[ap.selector.itemText(i) for i in range(ap.selector.count())]})")
    sim._save()
    check(S, state.history.count() == 1 and state.current_result_id is not None, "re-saving the open run works")
    w.navigate("dashboard")
    check(S, w.pages["dashboard"].tile_runs.value_label.text() == "1", "dashboard run count updates")
    close(w)


def s_corrupt_db():
    S = "corrupt / missing database"
    db = WORK / "corrupt.db"
    db.write_bytes(b"this is not a database" * 100)
    n0 = len(UNCAUGHT)
    state, w = new_window("corrupt", db=db)
    check(S, state.history is None, "corrupt database detected at startup (history disabled)")
    state.set_processes(sample_processes())
    state.run_simulation("fcfs")
    for key in w.pages:
        w.navigate(key)
    w.pages["simulation"]._save()
    check(S, len(UNCAUGHT) == n0, "app keeps working with a corrupt database")
    check(S, bool(state.startup_message) and "damaged" in state.startup_message,
          f"user is told at startup: {state.startup_message!r}")
    info(S, f"corrupt file still in place, unchanged: {db.read_bytes()[:22]!r}")
    close(w)

    # user accepts: damaged file kept as backup, new database works
    folder = WORK / "corrupt_accept"; folder.mkdir(exist_ok=True)
    db_a = folder / "cpu_scheduler.db"; db_a.write_bytes(b"junk" * 300)
    state, w = create_app_window(db_a, folder / "s.json", on_corrupt_db=lambda path, why: True)
    backups = list(folder.glob("cpu_scheduler.corrupt-*.db"))
    state.sign_up("QA Tester", "qa-accept@example.com", QA_PASSWORD, QA_PASSWORD)
    state.set_processes(sample_processes()); state.run_simulation("fcfs")
    check(S, state.history is not None and state.history.count() == 1 and len(backups) == 1
          and backups[0].read_bytes().startswith(b"junk"),
          f"accepting the prompt keeps the damaged file ({[b.name for b in backups]}) and starts a new history")
    close(w)

    # database deleted while the app is running
    db2 = WORK / "vanish.db"
    state, w = new_window("vanish", db=db2)
    state.set_processes(sample_processes())
    state.run_simulation("fcfs")
    n0 = len(UNCAUGHT)
    db2.unlink()
    state.run_simulation("sjf")
    for key in w.pages:
        w.navigate(key)
    w.pages["history"].refresh()
    check(S, len(UNCAUGHT) == n0, "database file deleted while running: no unhandled errors"
          + ("" if len(UNCAUGHT) == n0 else f" ({UNCAUGHT[-1].splitlines()[-1]})"))
    close(w)

    # database replaced with garbage while running
    db3 = WORK / "garbage_later.db"
    state, w = new_window("garbage", db=db3)
    state.set_processes(sample_processes())
    state.run_simulation("fcfs")
    n0 = len(UNCAUGHT)
    db3.write_bytes(b"garbage" * 500)
    state.run_simulation("sjf")
    for key in w.pages:
        w.navigate(key)
    hp = w.pages["history"]; hp.table.selectAll(); hp._delete(); hp._clear_all()
    w.pages["settings"]._clear_history()
    check(S, len(UNCAUGHT) == n0, "database corrupted while running: no unhandled errors"
          + ("" if len(UNCAUGHT) == n0 else f" ({UNCAUGHT[-1].splitlines()[-1]})"))
    close(w)

    # unreadable settings
    folder = WORK / "badsettings"; folder.mkdir(exist_ok=True)
    (folder / "settings.json").write_text("{not json")
    state, w2 = create_app_window(folder / "t.db", folder / "settings.json")
    check(S, state.settings.theme in ("dark", "light"), "corrupt settings.json falls back to defaults")
    close(w2)


def s_exports_errors():
    S = "export errors"
    state, w = new_window("experr")
    state.set_processes(sample_processes()); state.run_simulation("fcfs")
    from gui.export_actions import run_export
    for target in (WORK / "no_such_dir" / "x.pdf", WORK):
        save_dialog(target)
        n0 = len(ERRORS_SHOWN)
        try:
            run_export(w, state.current_result, "report")
            run_export(w, state.current_result, "results")
        except Exception as exc:  # noqa: BLE001
            UNCAUGHT.append(f"{type(exc).__name__}: {exc}")
        check(S, len(ERRORS_SHOWN) - n0 == 2, f"export to invalid target {target.name!r} shows 2 readable errors")
        info(S, "messages: " + " | ".join(ERRORS_SHOWN[n0:])[:200])
    # file locked by another program (simulate: open handle with exclusive share on Windows is hard; use read-only file)
    ro = WORK / "readonly.csv"; ro.write_text("x"); os.chmod(ro, 0o444)
    save_dialog(ro)
    n0 = len(ERRORS_SHOWN)
    try:
        run_export(w, state.current_result, "results")
    except Exception as exc:  # noqa: BLE001
        UNCAUGHT.append(f"{type(exc).__name__}: {exc}")
    check(S, len(ERRORS_SHOWN) > n0, "export over a read-only file shows an error")
    os.chmod(ro, 0o666)
    # Gantt export with odd extension
    w.navigate("simulation")
    save_dialog(WORK / "chart.xyz")
    n0, u0 = len(ERRORS_SHOWN), len(UNCAUGHT)
    w.pages["simulation"].gantt.export()
    check(S, len(UNCAUGHT) == u0 and len(ERRORS_SHOWN) == n0 + 1, "Gantt export with unsupported extension shows an error")
    close(w)


def s_features():
    """MLFQ, aging and fairness, quantum sweep: the starvation demo end to end."""
    S = "new features"
    state, w = new_window("features")
    state.set_processes(sample_processes("Starvation demo (8 processes)"))
    state.set_config(SchedulerConfig(mlfq_boost=5, aging_interval=2))
    r = state.run_simulation("mlfq")
    check(S, bool(r.trace) and r.result_for("P1").waiting_time == 10,
          "MLFQ with boost 5 on the starvation demo: P1 waited 10 (14 without boost)")
    w.navigate("simulation")
    sim = w.pages["simulation"]
    sim.set_time(6)
    check(S, not sim.level_rows[0].isHidden() and sim.state_table.horizontalHeaderItem(2).text() == "Level",
          "simulation page shows MLFQ level rows and the Level column")
    check(S, any(m in sim.log.item(i).text() for i in range(sim.log.count()) for m in ("moved down", "boost")),
          "the log lists MLFQ demotions or boosts")
    shot(w, "features_mlfq_simulation_full", "simulation")
    r = state.run_simulation("priority_p")
    check(S, r.result_for("P1").waiting_time == 8, "Priority P with aging k=2: P1 waited 8 (14 without)")
    sim.set_time(8)
    check(S, sim.state_table.horizontalHeaderItem(2).text() == "Priority (aged)", "aged priority column shown")
    check(S, "Possible starvation" in sim.fairness_label.text() or "No process" in sim.fairness_label.text(),
          "fairness line under the results")
    alg = w.pages["algorithms"]
    w.navigate("algorithms")
    alg._compare_aging()
    check(S, not alg.aging_card.isHidden() and alg.aging_table.rowCount() >= 8, "aging comparison table filled")
    t = timed(alg._run_sweep)
    check(S, alg.sweep is not None and alg.sweep_table.rowCount() == 6,
          f"quantum sweep q = 1..6 on the demo ({t:.2f}s), knee {alg.sweep.knee if alg.sweep else None}")
    shot(w, "features_algorithms_full", "algorithms")
    w.pages["battle"]._run()
    check(S, w.pages["battle"].fair_table.rowCount() == 7, "battle fairness table has 7 rows")
    w.navigate("battle")
    shot(w, "features_battle_full", "battle")
    w.navigate("analysis")
    shot(w, "features_analysis_full", "analysis")
    from gui.export_actions import run_export
    for key in ("mlfq", "priority_p"):
        state.run_simulation(key)
        out = WORK / f"features_{key}.pdf"
        save_dialog(out)
        run_export(w, state.current_result, "report")
        check(S, out.exists() and out.stat().st_size > 0, f"PDF report for {key}")
    hp = w.pages["history"]
    w.navigate("history")
    rows = [hp.table.item(r, 4).text() for r in range(hp.table.rowCount())]
    check(S, any("boost 5" in t for t in rows) and any("aging 2" in t for t in rows),
          f"history settings column shows MLFQ boost and aging: {rows[:3]}")
    close(w)
    # Narrow window: the new cards must not overflow.
    state, w = new_window("features_small", size=(960, 560))
    state.set_processes(sample_processes())
    w.pages["algorithms"]._run_sweep()
    for key in ("algorithms", "battle", "analysis", "simulation"):
        w.navigate(key)
        check(S, not h_overflow(w, key), f"960×560: page '{key}' has no horizontal overflow")
    shot(w, "features_small_algorithms_full", "algorithms")
    close(w)


def s_pages_walk():
    S = "page walk"
    for theme in ("dark", "light"):
        state, w = new_window(f"walk_{theme}", theme=theme)
        state.set_processes(sample_processes("Idle gaps (5 processes)"))
        state.set_config(SchedulerConfig(time_quantum=2, context_switch_enabled=True, context_switch_cost=1,
                                         priority_order=PriorityOrder.HIGHER_IS_HIGHER))
        for k in ("fcfs", "priority_p", "rr"):
            state.run_simulation(k)
        state.run_battle()
        hp = w.pages["history"]; w.navigate("history"); hp.table.selectAll(); hp._compare()
        w.pages["algorithms"]._compare_overhead()
        w.pages["simulation"].set_time(9)
        for key in w.pages:
            w.navigate(key)
            shot(w, f"walk_{theme}_{key}_full", key)
        # nav buttons and theme toggle button really work via clicks
        from PySide6.QtTest import QTest
        QTest.mouseClick(w.nav_buttons["battle"], Qt.LeftButton)
        check(S, w.current_page_key() == "battle", f"{theme}: clicking the sidebar button navigates")
        QTest.mouseClick(w.theme_button, Qt.LeftButton)
        check(S, state.settings.theme != theme, f"{theme}: sidebar theme button toggles theme")
        close(w)


def s_settings():
    S = "settings"
    state, w = new_window("settings")
    sp = w.pages["settings"]
    sp.autosave.setChecked(False)
    state.set_processes(sample_processes()); state.run_simulation("fcfs")
    check(S, state.history.count() == 0, "autosave off: run is not saved")
    sp.autosave.setChecked(True)
    state.run_simulation("fcfs")
    check(S, state.history.count() == 1, "autosave on: run saved")
    sp.time_labels.setChecked(False); sp.process_rows.setChecked(False)
    state2, w2 = create_app_window(WORK / "settings" / "t.db", WORK / "settings" / "settings.json")
    state2.sign_in(qa_email("settings"), QA_PASSWORD)  # settings belong to the account
    check(S, not state2.settings.show_time_labels and not state2.settings.show_process_rows,
          "Gantt defaults persist across restart (per account)")
    check(S, not w2.pages["simulation"].gantt.labels_btn.isChecked(), "new Gantt uses saved default")
    close(w2)
    state.set_config(SchedulerConfig(time_quantum=7))
    sp._reset_settings()
    info(S, f"after Reset: settings.time_quantum={state.settings.time_quantum}, state.config.time_quantum={state.config.time_quantum}, "
            f"algorithm page shows {w.pages['algorithms'].quantum.value()}")
    sp._clear_history()
    check(S, state.history.count() == 0, "Delete All History works")
    close(w)


SCENARIOS = {"empty": s_empty, "invalid": s_invalid_form, "one": s_one_process,
             "many": s_many, "many500": lambda: s_many(500, "500"), "huge": s_huge,
             "long": s_long_names, "resize": s_resize, "themeplay": s_theme_playback,
             "delopen": s_delete_open, "corrupt": s_corrupt_db, "experr": s_exports_errors,
             "walk": s_pages_walk, "settings": s_settings, "features": s_features}

for name, fn in SCENARIOS.items():
    if ONLY and name not in ONLY:
        continue
    n0 = len(UNCAUGHT)
    t = time.perf_counter()
    try:
        fn()
    except Exception:  # noqa: BLE001
        FINDINGS.append((name, "FAIL", "scenario crashed:\n" + traceback.format_exc()[-1500:]))
    for u in UNCAUGHT[n0:]:
        FINDINGS.append((name, "FAIL", "UNCAUGHT: " + u.strip().splitlines()[-1]))
    print(f"[{name}] done in {time.perf_counter() - t:.1f}s", flush=True)

print("\n================ FINDINGS ================")
for scen, status, text in FINDINGS:
    if status != "PASS":
        print(f"{status:4} [{scen}] {text}")
print(f"\nPASS {sum(1 for f in FINDINGS if f[1] == 'PASS')}  FAIL {sum(1 for f in FINDINGS if f[1] == 'FAIL')}  "
      f"INFO {sum(1 for f in FINDINGS if f[1] == 'INFO')}")
if UNCAUGHT:
    print("\n---- uncaught tracebacks ----")
    for u in UNCAUGHT[:6]:
        print(u)

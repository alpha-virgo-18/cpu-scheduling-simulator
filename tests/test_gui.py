"""Head-less GUI integration tests: every page, the main workflows and the controls.

Modal dialogs are replaced by recorders so the tests never block.
"""
import pytest
from PySide6.QtWidgets import QFileDialog

from core.models import SchedulerConfig
from core.process import sample_processes, save_processes_csv
from core.simulation import SimulationPlayer
from tests.helpers import CLASSIC

def test_every_navigation_page_opens(app_window, qapp):
    state, window, errors = app_window
    for key in window.pages:
        window.navigate(key)
        qapp.processEvents()
        assert window.current_page_key() == key
        assert window.nav_buttons[key].isChecked()
    assert errors == []


def test_process_form_validation_and_add(app_window):
    state, window, _ = app_window
    page = window.pages["processes"]
    page.pid_edit.setText("P1")
    page.arrival_edit.setText("-3")
    page.burst_edit.setText("0")
    page.priority_edit.setText("x")
    page._submit()
    assert state.processes == []
    text = page.form_error.text()
    assert "Arrival Time cannot be negative" in text
    assert "Burst Time must be greater than zero" in text
    assert "Priority must be a whole number" in text

    page.pid_edit.setText("P1")
    page.arrival_edit.setText("0")
    page.burst_edit.setText("5")
    page.priority_edit.setText("2")
    page._submit()
    assert [p.pid for p in state.processes] == ["P1"]
    assert page.table.rowCount() == 1
    assert page.pid_edit.text() == "P2"  # next free ID suggested

    page.pid_edit.setText("p1")  # duplicate (case-insensitive)
    page.burst_edit.setText("3")
    page._submit()
    assert len(state.processes) == 1
    assert "Duplicate" in page.form_error.text()


def test_edit_delete_search_and_clear(app_window):
    state, window, _ = app_window
    page = window.pages["processes"]
    state.set_processes(sample_processes())
    page._load_into_form("P2")
    page.burst_edit.setText("9")
    page._submit()
    assert next(p for p in state.processes if p.pid == "P2").burst_time == 9
    page.search.setText("p3")
    visible = [r for r in range(page.table.rowCount()) if not page.table.isRowHidden(r)]
    assert [page.table.item(r, 0).text() for r in visible] == ["P3"]
    page.search.clear()
    page.table.selectRow(0)
    page._delete_selected()
    assert "P1" not in {p.pid for p in state.processes}
    page._clear_all()
    assert state.processes == []


def test_csv_import_export_through_page(app_window, tmp_path, monkeypatch):
    state, window, errors = app_window
    page = window.pages["processes"]
    src = tmp_path / "in.csv"
    save_processes_csv(CLASSIC, src)
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (str(src), ""))
    page._import_csv()
    assert state.processes == CLASSIC
    out = tmp_path / "out.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    page._export_csv()
    assert out.read_text(encoding="utf-8").startswith("pid,name,arrival_time")
    assert errors == []


def test_random_generator_dialog(qapp):
    from gui.process_page import RandomGeneratorCard
    dialog = RandomGeneratorCard()
    dialog.count.setValue(12)
    dialog._generate()
    assert len(dialog.processes) == 12 and dialog.preview.rowCount() == 12
    dialog.choose("regenerate")  # stays open with a fresh preview
    assert not dialog.is_finished and len(dialog.processes) == 12
    dialog.min_burst.setValue(9)
    dialog.max_burst.setValue(3)  # invalid range -> error shown, nothing to use
    assert dialog.processes == [] and not dialog.use_btn.isEnabled()
    assert dialog.error.isVisibleTo(dialog)
    dialog.choose("use")  # nothing to use: the dialog stays open
    assert not dialog.is_finished
    dialog.max_burst.setValue(12)
    dialog.choose("use")
    assert dialog.is_finished and dialog.result == "use"
    dialog.deleteLater()


def test_random_dialog_replaces_the_workload(app_window, monkeypatch):
    import gui.process_page as process_page
    state, window, _errors = app_window

    def answer(_parent, card):
        card.count.setValue(7)
        card.choose("use")
        return card.result

    monkeypatch.setattr(process_page, "run_dialog", answer)
    window.pages["processes"]._random_dialog()
    assert len(state.processes) == 7


def test_run_simulation_from_algorithm_page(app_window):
    state, window, errors = app_window
    algo_page = window.pages["algorithms"]
    algo_page._run()  # no processes -> readable error, redirected to Process Manager
    assert errors and "Cannot run simulation" in errors[0]
    assert window.current_page_key() == "processes"

    state.set_processes(CLASSIC)
    algo_page.cards["rr"].clicked.emit()
    algo_page.quantum.setValue(2)
    algo_page._run()
    assert window.current_page_key() == "simulation"
    result = state.current_result
    assert result.algorithm_key == "rr" and result.config.time_quantum == 2
    assert result.metrics.avg_waiting_time == pytest.approx(9.75)
    assert state.history.count() == 1  # auto-saved
    sim = window.pages["simulation"]
    assert "Round Robin" in sim.summary.text()
    assert "Verified" in sim.verify_label.text()


def test_overhead_comparison_panel(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.set_algorithm("fcfs")
    page = window.pages["algorithms"]
    page._compare_overhead()
    assert page.overhead_card.isVisibleTo(page)
    rows = {page.overhead_table.item(r, 0).text(): (page.overhead_table.item(r, 1).text(),
                                                     page.overhead_table.item(r, 2).text())
            for r in range(page.overhead_table.rowCount())}
    assert rows["Avg Waiting Time"] == ("5.75", "7.25")
    assert rows["CPU Utilization"] == ("100.00%", "88.00%")


def test_playback_controls(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.set_config(SchedulerConfig(time_quantum=2))
    state.run_simulation("rr")
    window.navigate("simulation")
    sim = window.pages["simulation"]
    player = SimulationPlayer(state.current_result)
    assert sim.t == player.total_time and sim.cpu_title.text() == "Finished"

    sim.reset()
    assert sim.t == 0
    for _ in range(4):
        sim.step_forward()
    assert sim.t == 4
    snap = player.snapshot(4)
    assert sim.cpu_title.text() == f"Running {snap.running_pid}"
    from gui.widgets import Chip
    chips = [chip.text() for chip in sim.ready_row.findChildren(Chip)]
    assert chips == list(snap.ready_queue) == ["P1", "P4", "P2"]  # hand-traced RR queue
    sim.step_back()
    assert sim.t == 3

    sim.play()
    assert sim.timer.isActive()
    sim._tick()
    sim._tick()
    assert sim.t == 5
    sim.pause()
    assert not sim.timer.isActive()

    sim.step_mode.setCurrentIndex(sim.step_mode.findData("event"))
    sim.step_forward()
    assert sim.t == player.next_event_time(5)
    sim.skip_to_end()
    assert sim.t == player.total_time
    sim.play()  # at the end: restarts from 0
    assert sim.t == 0 and sim.timer.isActive()
    sim.pause()
    sim.slider.setValue(7)
    assert sim.t == 7 and sim.time_label.text() == f"t = 7 / {player.total_time}"


def test_gantt_zoom_labels_and_export(app_window, tmp_path, monkeypatch):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("srtf")
    window.navigate("simulation")  # charts render lazily when their page is shown
    gantt = window.pages["simulation"].gantt
    assert gantt.art is not None
    full = gantt.ax.get_xlim()
    gantt.zoom_in()
    zoomed = gantt.ax.get_xlim()
    assert zoomed[1] - zoomed[0] < full[1] - full[0]
    gantt.zoom_out()
    gantt.reset_zoom()
    assert gantt.ax.get_xlim() == pytest.approx(full)
    gantt.labels_btn.setChecked(False)
    gantt.redraw()
    assert gantt.art.time_labels == []
    out = tmp_path / "gantt.png"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (str(out), ""))
    gantt.export()
    assert out.exists() and out.stat().st_size > 5000
    # hover lookup returns the segment under the cursor
    from visualization.gantt_chart import lookup_segment
    assert lookup_segment(gantt.art, 2.5, 0).startswith("P2 running")


def test_battle_page(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    page = window.pages["battle"]
    page._run()
    assert page.table.rowCount() == 7 and page.fair_table.rowCount() == 7
    stars = [page.table.item(r, c).text() for r in range(7) for c in range(1, 7)
             if page.table.item(r, c).text().startswith("★")]
    assert stars
    names = [page.table.item(r, 0).text() for r in range(7)]
    assert names[-1] == "Multilevel Feedback Queue"
    # Max waiting time (hand traces in test_fairness): 12 for every algorithm but FCFS (13).
    max_wait = {page.fair_table.item(r, 0).text(): page.fair_table.item(r, 1).text()
                for r in range(7)}
    assert max_wait["First Come First Serve"] == "13"
    assert max_wait["Multilevel Feedback Queue"] == "★ 12"
    assert "universally best" in page.notes.text()
    assert "Jain's Fairness Index" in page.notes.text()
    page._open_row(page.table, 2)  # SRTF row -> opens in the simulation page
    assert window.current_page_key() == "simulation"
    assert state.current_result.algorithm_key == "srtf"


def test_history_open_compare_delete(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    for key in ("fcfs", "sjf", "rr"):
        state.run_simulation(key)
    page = window.pages["history"]
    window.navigate("history")
    assert page.table.rowCount() == 3
    page.table.selectAll()
    page._compare()
    assert page.compare_card.isVisibleTo(page) and page.compare_table.rowCount() == 3
    page.table.clearSelection()
    page.table.selectRow(2)  # oldest = FCFS (id 1)
    page._open()
    assert state.current_result.algorithm_key == "fcfs" and state.current_result_id == 1
    window.navigate("history")
    page.table.selectRow(0)
    page._delete()
    assert state.history.count() == 2


def test_analysis_page_follows_selection(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    state.run_simulation("sjf")
    page = window.pages["analysis"]
    window.navigate("analysis")
    assert page.result.algorithm_key == "sjf"
    assert page.tiles["avg_waiting_time"].value_label.text() == "5.25"
    page.selector.setCurrentIndex(page.selector.findData(1))
    assert page.result.algorithm_key == "fcfs"
    assert page.tiles["avg_waiting_time"].value_label.text() == "5.75"
    assert page.table.rowCount() == 4


def test_exports_from_simulation(app_window, tmp_path, monkeypatch):
    state, window, errors = app_window
    from gui.export_actions import run_export
    state.set_processes(CLASSIC)
    state.run_simulation("priority_p")
    for kind, ext in (("report", "pdf"), ("results", "csv"), ("metrics", "csv"),
                      ("timeline", "csv")):
        out = tmp_path / f"{kind}.{ext}"
        monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, o=out, **k: (str(o), ""))
        assert run_export(window, state.current_result, kind) == str(out)
        assert out.stat().st_size > 0
    assert errors == []


def test_dashboard_updates_and_theme_toggle(app_window, qapp):
    state, window, _ = app_window
    dash = window.pages["dashboard"]
    assert dash.tile_wt.value_label.text() == "—"
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    assert dash.tile_processes.value_label.text() == "4"
    assert dash.tile_wt.value_label.text() == "5.75"
    assert dash.tile_util.value_label.text() == "100.0%"
    assert dash.tile_runs.value_label.text() == "1"
    state.set_theme("light")
    assert "#f4f6f9" in qapp.styleSheet()
    for key in window.pages:
        window.navigate(key)
        qapp.processEvents()
    state.set_theme("dark")
    assert "#0f1115" in qapp.styleSheet()

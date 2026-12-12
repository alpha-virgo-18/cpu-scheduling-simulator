"""Regression tests for the bugs found in the Phase A QA pass (see docs/QA_REPORT.md).

Each test names the QA finding it guards. Expected values were worked out by hand.
"""
import sqlite3

import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from algorithms import schedule_fcfs
from core.analysis import observations
from core.models import Process, SchedulerConfig
from core.process import (MAX_TIME_SLICES, ValidationError, count_time_slices,
                          load_processes_csv, make_process)
from core.scheduler import run_algorithm, run_all
from database.history import CorruptDatabaseError, HistoryError, SimulationHistory
from reports.exporter import export_pdf_report
from tests.helpers import CLASSIC, P
from visualization.chart_theme import DARK_CHART
from visualization.gantt_chart import (MAX_HATCHED_BLOCKS, draw_gantt, lookup_segment,
                                       update_label_visibility)
from visualization.performance_graph import MAX_PID_TICKS, draw_process_times


def new_axes(width=10, height=3):
    fig = Figure(figsize=(width, height))
    FigureCanvasAgg(fig)
    return fig, fig.add_subplot(111)


# ---------------------------------------------------------------- QA-01 Round Robin slices
def test_rr_refuses_workloads_with_too_many_time_slices():
    procs = [P("P1", 0, 50_000), P("P2", 0, 50_000)]
    # quantum 1 -> 100,000 slices; smallest quantum within 20,000 slices is 5
    with pytest.raises(ValidationError, match="at least 5"):
        run_algorithm("rr", procs, SchedulerConfig(time_quantum=1))
    with pytest.raises(ValidationError, match="time slices"):
        run_all(procs, SchedulerConfig(time_quantum=1))  # the battle includes Round Robin
    assert count_time_slices(procs, 5) == MAX_TIME_SLICES  # exactly at the limit: allowed
    assert run_algorithm("rr", procs, SchedulerConfig(time_quantum=5)).total_time == 100_000
    # algorithms without a quantum are not limited
    assert run_algorithm("fcfs", procs, SchedulerConfig(time_quantum=1)).total_time == 100_000


# ---------------------------------------------------------------- QA-02 Gantt drawing cost
def test_gantt_artist_count_does_not_grow_with_segments():
    procs = [P("P1", 0, 2_000), P("P2", 0, 2_000)]
    result = run_algorithm("rr", procs, SchedulerConfig(
        time_quantum=1, context_switch_enabled=True, context_switch_cost=1))
    assert len(result.segments) > 7_000  # 4,000 slices + a switch between each
    fig, ax = new_axes()
    art = draw_gantt(ax, result, DARK_CHART)
    assert len(ax.patches) == 0  # bars are collections, not one patch per segment
    assert len(ax.collections) <= 10
    assert len(art.bar_labels) + len(art.time_labels) < 200  # only labels that fit
    ax.set_xlim(100, 110)
    update_label_visibility(ax, art)
    assert art.bar_labels and all(end > 100 and start < 110 for _t, start, end in art.bar_labels)
    assert lookup_segment(art, 100.5, 0) is not None
    fig.canvas.draw()


def test_many_switch_blocks_are_drawn_without_hatching():
    small = run_algorithm("rr", CLASSIC, SchedulerConfig(
        time_quantum=2, context_switch_enabled=True, context_switch_cost=1))
    _fig, ax = new_axes()
    draw_gantt(ax, small, DARK_CHART)
    assert "xx" in [c.get_hatch() for c in ax.collections]
    big = run_algorithm("rr", [P("P1", 0, 400), P("P2", 0, 400)], SchedulerConfig(
        time_quantum=1, context_switch_enabled=True, context_switch_cost=1))
    assert sum(1 for s in big.segments if s.kind.value == "context_switch") > MAX_HATCHED_BLOCKS
    _fig, ax = new_axes()
    draw_gantt(ax, big, DARK_CHART)
    assert "xx" not in [c.get_hatch() for c in ax.collections]


# ---------------------------------------------------------------- QA-03 large bar charts
def test_process_chart_thins_pid_labels_and_uses_collections():
    procs = [P(f"P{i}", i, 1 + i % 5) for i in range(1, 151)]
    _fig, ax = new_axes()
    draw_process_times(ax, run_algorithm("fcfs", procs), DARK_CHART)
    labels = [t.get_text() for t in ax.get_xticklabels()]
    assert len(labels) <= MAX_PID_TICKS and labels[:2] == ["P1", "P5"]  # every 4th PID
    assert len(ax.patches) == 0
    assert ax.get_ylim()[0] == 0  # bars start at the baseline, no negative margin


# ---------------------------------------------------------------- QA-04 PDF markup
def test_pdf_export_escapes_markup_in_user_text(tmp_path):
    # Algorithms accept any PID; runs saved before stricter validation may contain markup.
    procs = [Process("<b>X", 0, 3, 0, "R&D <build> job"), Process("Q&A", 1, 9)]
    result = schedule_fcfs(procs, SchedulerConfig())
    assert any("<b>X" in note for note in observations(result))
    export_pdf_report(result, tmp_path / "report.pdf")
    assert (tmp_path / "report.pdf").stat().st_size > 1000


# ---------------------------------------------------------------- QA-05 PID characters
@pytest.mark.parametrize("pid", ["<b>X", "P>1"])
def test_pid_rejects_angle_brackets(pid):
    with pytest.raises(ValidationError, match="angle brackets"):
        make_process(pid, 0, 1)


# ---------------------------------------------------------------- QA-06 CSV from Excel
def test_csv_with_semicolons(tmp_path):
    path = tmp_path / "semi.csv"
    path.write_text("pid;arrival_time;burst_time\nP1;0;5\nP2;1;3\n", encoding="utf-8")
    assert [(p.pid, p.burst_time) for p in load_processes_csv(path)] == [("P1", 5), ("P2", 3)]


def test_csv_in_windows_1252_encoding(tmp_path):
    path = tmp_path / "ansi.csv"
    path.write_bytes("pid,name,arrival,burst\nP1,Café,0,5\n".encode("cp1252"))
    assert load_processes_csv(path)[0].name == "Café"


def test_csv_quoted_field_with_comma(tmp_path):
    path = tmp_path / "quoted.csv"
    path.write_text('pid,name,arrival,burst\nP1,"Build, test",0,5\n', encoding="utf-8")
    assert load_processes_csv(path)[0].name == "Build, test"


def test_binary_file_is_rejected_as_csv(tmp_path):
    path = tmp_path / "image.csv"
    path.write_bytes(bytes(range(256)))
    with pytest.raises(ValidationError, match="not a text CSV"):
        load_processes_csv(path)


# ---------------------------------------------------------------- QA-07 database failures
@pytest.fixture
def fcfs_result():
    return run_algorithm("fcfs", CLASSIC)


def test_corrupt_database_is_detected(tmp_path):
    db = tmp_path / "bad.db"
    db.write_bytes(b"not a database" * 50)
    with pytest.raises(CorruptDatabaseError):
        SimulationHistory(db)


def test_corrupt_database_backup_keeps_the_original(tmp_path):
    db = tmp_path / "cpu_scheduler.db"
    db.write_bytes(b"junk" * 100)
    backup = SimulationHistory.backup_corrupt_file(db)
    assert not db.exists() and backup.read_bytes() == b"junk" * 100
    assert backup.name.startswith("cpu_scheduler.corrupt-") and backup.suffix == ".db"
    assert SimulationHistory(db).count() == 0


def test_database_deleted_while_running_is_recreated(tmp_path, fcfs_result):
    db = tmp_path / "h.db"
    history = SimulationHistory(db)
    history.save(fcfs_result)
    db.unlink()
    assert history.count() == 0
    history.save(fcfs_result)
    assert history.count() == 1


def test_database_corrupted_while_running_raises_history_error(tmp_path, fcfs_result):
    db = tmp_path / "h.db"
    history = SimulationHistory(db)
    history.save(fcfs_result)
    db.write_bytes(b"garbage" * 500)
    calls = (history.count, history.list_entries, history.clear, lambda: history.load(1),
             lambda: history.delete(1), lambda: history.save(fcfs_result))
    for call in calls:
        with pytest.raises(HistoryError):
            call()


def test_damaged_row_raises_history_error(tmp_path, fcfs_result):
    db = tmp_path / "h.db"
    history = SimulationHistory(db)
    sim_id = history.save(fcfs_result)
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE simulations SET priority_order = 'bogus'")
    conn.close()
    with pytest.raises(HistoryError, match="damaged"):
        history.load(sim_id)


# ---------------------------------------------------------------- QA-08 observation ties
def test_observation_ties_follow_natural_pid_order():
    # Nobody waits (arrivals are spread out), so every process ties at 0;
    # natural order names P2 (plain text order would have named P10).
    procs = [P("P10", 0, 1), P("P9", 5, 1), P("P2", 10, 1)]
    notes = observations(run_algorithm("fcfs", procs))
    assert "P2 waited longest (0) and P2 least (0)" in notes[1]


# ---------------------------------------------------------------- QA-16 sort-key cache
def test_natural_sort_keys_are_cached():
    from core.models import natural_key
    natural_key.cache_clear()
    procs = [P(f"P{i}", 0, 1 + i % 3) for i in range(60)]
    run_all(procs)
    info = natural_key.cache_info()
    assert info.hits > 10 * info.misses  # schedulers reuse keys instead of re-parsing PIDs


# ---------------------------------------------------------------- QA-19 PDF Unicode font
def test_pdf_report_embeds_a_unicode_font(tmp_path):
    # The formula column uses Σ, − and →, which Helvetica cannot draw.
    path = tmp_path / "report.pdf"
    export_pdf_report(run_algorithm("rr", CLASSIC), path)
    data = path.read_bytes()
    assert b"DejaVuSans" in data and b"DejaVuSans-Bold" in data  # embedded subsets

"""GUI regression tests for the Phase A QA findings (see docs/QA_REPORT.md)."""
import sys

import pytest
from PySide6.QtWidgets import QScrollArea

from core.models import SchedulerConfig
from core.process import sample_processes
from tests.helpers import CLASSIC, P


@pytest.fixture
def slot_errors(monkeypatch):
    """Exceptions raised inside Qt slots only reach sys.excepthook; collect them."""
    errors: list[str] = []
    monkeypatch.setattr(sys, "excepthook", lambda t, e, tb: errors.append(f"{t.__name__}: {e}"))
    return errors


def test_deleting_the_open_run_allows_saving_it_again(app_window):  # QA-07 (AppState access)
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    sim = window.pages["simulation"]
    assert state.current_result_id == 1 and not sim.save_btn.isEnabled()
    state.delete_history([1])
    assert state.current_result_id is None
    assert sim.save_btn.isEnabled() and "Save to History" in sim.save_btn.text()
    sim._save()
    assert state.history.count() == 1 and state.current_result_id == 2


def test_database_removed_while_running(app_window, slot_errors):  # QA-07
    state, window, _ = app_window
    notices = []
    state.warn.connect(notices.append)  # a problem: shown as a warning notice
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    state.history.db_path.unlink()
    state.run_simulation("sjf")  # tables are recreated, but the account went with the file
    for key in window.pages:
        window.navigate(key)
    assert slot_errors == []
    assert any("account no longer exists" in n for n in notices)
    assert state.current_result.algorithm_key == "sjf"  # the simulation itself still ran


def test_database_corrupted_while_running(app_window, slot_errors):  # QA-07
    state, window, errors = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    state.history.db_path.write_bytes(b"garbage" * 500)
    state.run_simulation("sjf")
    for key in window.pages:
        window.navigate(key)
    window.pages["history"]._clear_all()
    window.pages["settings"]._clear_history()
    assert slot_errors == []  # problems are reported to the user, never unhandled


def test_corrupt_database_at_startup_declined(qapp, tmp_path):  # QA-09, QA-10
    from main import create_app_window
    db = tmp_path / "cpu_scheduler.db"
    db.write_bytes(b"not a database" * 50)
    state, window = create_app_window(db, tmp_path / "s.json",
                                      on_corrupt_db=lambda path, reason: False)
    assert state.history is None and "damaged" in state.startup_message
    assert db.read_bytes() == b"not a database" * 50  # left untouched
    # Accounts need the database, so only the guest option is offered.
    assert window.auth.unavailable.isVisibleTo(window.auth)
    assert not window.auth.sign_in_btn.isEnabled()
    state.continue_as_guest()
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")  # simulations still work without history
    sim = window.pages["simulation"]
    assert not sim.save_btn.isEnabled() and "Sign in" in sim.save_btn.toolTip()
    window.close()


def test_corrupt_database_at_startup_backed_up(qapp, tmp_path):  # QA-10
    from main import create_app_window
    db = tmp_path / "cpu_scheduler.db"
    db.write_bytes(b"junk" * 100)
    state, window = create_app_window(db, tmp_path / "s.json",
                                      on_corrupt_db=lambda path, reason: True)
    backups = list(tmp_path.glob("cpu_scheduler.corrupt-*.db"))
    assert len(backups) == 1 and backups[0].read_bytes() == b"junk" * 100
    state.sign_up("New User", "new@example.com", "password123", "password123")
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    assert state.history.count() == 1
    window.close()


def test_reset_settings_applies_immediately(app_window):  # QA-11
    state, window, _ = app_window
    state.set_config(SchedulerConfig(time_quantum=7, context_switch_enabled=True))
    state.set_algorithm("rr")
    window.pages["settings"]._reset_settings()
    assert state.config == SchedulerConfig()
    assert state.algorithm_key == "fcfs"
    assert window.pages["algorithms"].quantum.value() == 2


def test_chip_row_caps_long_queues(qapp):  # QA-12
    from gui.widgets import Chip, ChipRow
    row = ChipRow(max_chips=24)
    row.set_items([(f"P{i}", i % 8) for i in range(100)])
    chips = row.findChildren(Chip)
    assert len(chips) == 25 and chips[-1].text() == "+76 more"
    assert "P24" in chips[-1].toolTip()
    row.set_items([("<b>X</b>", 0)])
    assert row.findChildren(Chip)[0].textFormat().name == "PlainText"


def test_gantt_process_rows_limited_for_large_workloads(app_window):  # QA-02
    state, window, _ = app_window
    state.set_processes([P(f"P{i}", i, 2) for i in range(1, 42)])  # 41 processes
    state.run_simulation("fcfs")
    window.navigate("simulation")
    gantt = window.pages["simulation"].gantt
    assert gantt.art.row_names == ["CPU"] and not gantt.rows_btn.isEnabled()
    state.set_processes(sample_processes())
    state.run_simulation("fcfs")
    assert gantt.rows_btn.isEnabled() and len(gantt.art.row_names) == 5


def test_playback_cursor_follows_time(app_window, qapp):  # QA-02 (blitting)
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("rr")
    window.navigate("simulation")
    qapp.processEvents()
    sim = window.pages["simulation"]
    sim.set_time(5)
    cursor = sim.gantt.art.cursor
    assert list(cursor.get_xdata()) == [5, 5] and cursor.get_animated()
    sim.set_time(9)
    assert list(cursor.get_xdata()) == [9, 9]


def test_pages_fit_the_minimum_window(app_window, qapp):  # QA-13
    state, window, _ = app_window
    assert window.minimumSize().width() <= 960 and window.minimumSize().height() <= 560
    state.set_processes(sample_processes("Mixed workload (8 processes)"))
    state.run_simulation("rr")
    state.run_battle()
    window.resize(960, 560)
    for key, page in window.pages.items():
        window.navigate(key)
        qapp.processEvents()
        scroll = page.findChild(QScrollArea)
        body_width = scroll.widget().minimumSizeHint().width()
        assert body_width <= scroll.viewport().width() + 1, f"{key} needs horizontal scrolling"


def test_chart_redraw_requests_are_merged(qapp):  # QA-03 (one render per change)
    from gui.charts import ChartView
    calls = []
    view = ChartView(lambda fig, theme: calls.append(1))
    view.show()
    qapp.processEvents()
    rendered = len(calls)
    for _ in range(3):
        view.redraw()
    qapp.processEvents()
    assert len(calls) == rendered + 1
    view.close()


def test_table_columns_never_cut_header_text(qapp):  # QA-14
    from gui.widgets import make_table
    table = make_table(["PID", "Name", "Arrival", "Burst", "Priority", "Remaining",
                        "Completion", "Turnaround", "Waiting", "Response"])
    table.resize(420, 200)  # far narrower than the headers need
    table.show()
    qapp.processEvents()
    for column, needed in enumerate(table._header_widths):
        assert table.columnWidth(column) >= needed
    table.resize(2000, 200)  # wide: spare width is shared out, table fills the viewport
    qapp.processEvents()
    total = sum(table.columnWidth(c) for c in range(table.columnCount()))
    assert abs(total - table.viewport().width()) <= 1
    table.close()


def test_long_notices_stay_up_longer(qapp):  # QA-15
    from PySide6.QtWidgets import QWidget
    from gui.widgets import Toast
    parent = QWidget()
    toast = Toast(parent)
    toast.show_message("Saved.")
    assert toast._timer.interval() == 2600
    toast.show_message("The damaged history database was kept as cpu_scheduler.corrupt-"
                       "20261211-101500.db; a new one was created.")
    assert toast._timer.interval() > 5000
    parent.close()


def test_settings_page_fits_with_a_long_project_path(qapp, tmp_path):  # QA-17
    from main import create_app_window
    deep = tmp_path / ("very_long_folder_name_" * 3) / ("another_long_folder_" * 3)
    deep.mkdir(parents=True)
    state, window = create_app_window(deep / "cpu_scheduler.db", deep / "settings.json")
    window.resize(960, 560)
    window.show()
    window.navigate("settings")
    qapp.processEvents()
    page = window.pages["settings"]
    scroll = page.findChild(QScrollArea)
    assert scroll.widget().minimumSizeHint().width() <= scroll.viewport().width() + 1
    assert page.db_path_field.text().endswith("cpu_scheduler.db")
    window.close()


def test_responsive_grid_survives_deletion_after_reflow(qapp, slot_errors):  # QA-18
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QLabel
    from gui.widgets import ResponsiveGrid
    grid = ResponsiveGrid([QLabel(f"tile {i}") for i in range(6)], min_column_width=150,
                          max_columns=6)
    grid.resize(400, 200)  # reflow to fewer columns schedules a geometry update
    grid.show()
    grid.resize(320, 200)
    grid.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    assert slot_errors == []


def test_algorithm_page_widgets_update_the_settings(app_window):  # QA-20
    """Qt returns the priority-order combo data as a plain string; changing any setting on
    the Scheduling Algorithms page used to fail while saving it."""
    from core.models import PriorityOrder
    state, window, _ = app_window
    page = window.pages["algorithms"]
    page.quantum.setValue(5)
    assert state.config.time_quantum == 5
    assert state.config.priority_order is PriorityOrder.LOWER_IS_HIGHER
    page.priority_order.setCurrentIndex(page.priority_order.findData(
        PriorityOrder.HIGHER_IS_HIGHER))
    assert state.config.priority_order is PriorityOrder.HIGHER_IS_HIGHER
    assert state.settings.priority_order == "higher_is_higher"
    page.cs_enabled.setChecked(True)
    page.cs_cost.setValue(3)
    assert (state.config.context_switch_enabled, state.config.context_switch_cost) == (True, 3)


def test_queue_chips_show_their_colour_inside_cards(app_window):  # QA-21
    """'QFrame#Card QLabel {background: transparent}' outranked the chip colour rules, so the
    queue chips showed only their ink (dark ink on the yellow slot was almost invisible)."""
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication
    from tests.helpers import CLASSIC
    from visualization.chart_theme import chart_theme
    from gui.widgets import Chip
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")
    window.navigate("simulation")
    page = window.pages["simulation"]
    page.set_time(6)  # P2 runs; P3 and P4 (slot 3, the yellow one) wait in the ready queue
    QApplication.processEvents()  # new chips are shown by a queued event
    chips = [w for w in page.ready_row.findChildren(Chip) if w.isVisible()]
    p4 = next(c for c in chips if c.text() == "P4")
    image = p4.grab().toImage()
    sample = QColor(image.pixel(image.width() // 2, 1))  # inside the padding, above the text
    expected = QColor(chart_theme(state.settings.theme).categorical[3])
    assert abs(sample.red() - expected.red()) <= 6 and abs(sample.green() - expected.green()) <= 6

"""GUI tests for MLFQ, aging and fairness, and the Round Robin quantum sweep."""
from dataclasses import replace

from core.models import SchedulerConfig
from core.process import sample_processes
from gui.settings_store import AppSettings, settings_from_dict
from tests.helpers import CLASSIC, P


def chips(row) -> list[str]:
    from gui.widgets import Chip
    widgets = [row._layout.itemAt(i).widget() for i in range(row._layout.count())]
    return [w.text() for w in widgets if isinstance(w, Chip)]


def test_mlfq_settings_on_the_algorithms_page(app_window):
    state, window, _ = app_window
    page = window.pages["algorithms"]
    assert [page.mlfq_quanta[i].value() for i in range(3)] == [2, 4, 0]
    assert page.mlfq_quanta[2].text() == "FCFS"  # quantum 0 on the last level
    assert not page.mlfq_quanta[3].isVisibleTo(page)
    page.mlfq_levels.setValue(4)  # a new upper level doubles the one above; FCFS stays last
    assert state.config.mlfq_quanta == (2, 4, 8, 0)
    assert page.mlfq_quanta[3].isVisibleTo(page) and page.mlfq_quanta[3].text() == "FCFS"
    page.mlfq_quanta[0].setValue(3)
    page.mlfq_boost.setValue(20)
    assert state.config.mlfq_quanta == (3, 4, 8, 0) and state.config.mlfq_boost == 20
    assert state.settings.mlfq_quanta == [3, 4, 8, 0]  # saved with the user's settings
    page.mlfq_levels.setValue(2)
    assert state.config.mlfq_quanta == (3, 0)
    assert page.mlfq_boost.text() != "Off"
    page.mlfq_boost.setValue(0)
    assert page.mlfq_boost.text() == "Off"


def test_aging_comparison_needs_an_interval_then_shows_the_effect(app_window):
    state, window, _ = app_window
    hints = []
    state.hint.connect(hints.append)
    state.set_processes(sample_processes("Starvation demo (8 processes)"))
    page = window.pages["algorithms"]
    page._compare_aging()
    assert hints and "aging interval" in hints[-1] and page.aging_card.isHidden()
    page.aging.setValue(2)
    assert state.config.aging_interval == 2
    page._compare_aging()  # FCFS is selected, so Priority (Preemptive) is compared
    assert not page.aging_card.isHidden()
    assert "Priority (Preemptive)" in page.aging_card.title_label.text()
    rows = {page.aging_table.item(r, 0).text(): [page.aging_table.item(r, c).text()
                                                  for c in (1, 2)]
            for r in range(page.aging_table.rowCount())}
    # Without aging only P1 waits (14; total 14). With aging (k=2): P1 0-1, P2 1-3, P3 3-5,
    # P4 5-7, P1 7-9, P5 9-11, P1 11-14, then P6, P7, P8 (all at the top priority, by
    # arrival) 14-16, 16-18, 18-20: waits P1 8, P5 2, P6 5, P7 5, P8 5 (total 25).
    assert rows["Max Waiting Time"] == ["14", "8"]
    assert rows["Avg waiting time"] == ["1.75", "3.12"]  # 14/8 and 25/8 (3.125)
    # One threshold for both runs: twice the mean of all 16 waits = 2 × 39/16 = 4.875.
    # Aging trades one very long wait for several moderate ones.
    assert rows["⚠ Waited longer than the threshold"] == ["P1", "P1, P6, P7, P8"]
    assert "4.88 units (twice the average wait)" in page.aging_note.text()


def test_quantum_sweep_on_the_algorithms_page(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    page = window.pages["algorithms"]
    assert not page.use_rule_btn.isEnabled()
    page._run_sweep()
    assert page.sweep_table.rowCount() == 8  # quanta 1..8 (longest burst)
    assert page.sweep_table.item(1, 4).text() == "11"  # q=2: 11 switches (test_round_robin)
    assert "Rule of thumb" in page.sweep_summary.text()
    page._use_quantum("rule")
    assert state.config.time_quantum == 8 == page.sweep.rule_of_thumb
    assert "Rule of thumb" in page.sweep_summary.text()  # still valid: quantum not an input
    state.set_processes(CLASSIC[:3])
    assert "changed since this sweep" in page.sweep_summary.text()


def test_sweep_reports_validation_errors(app_window):
    state, window, errors = app_window
    window.pages["algorithms"]._run_sweep()  # no processes
    assert errors and errors[-1].startswith("Cannot run the quantum sweep")


def test_simulation_page_shows_mlfq_levels(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("mlfq")
    page = window.pages["simulation"]
    window.navigate("simulation")
    assert not page.state_table.isColumnHidden(2)
    assert page.state_table.horizontalHeaderItem(2).text() == "Level"
    assert [name.text() for name in page.level_names[:3]] == ["Q0 · q=2", "Q1 · q=4",
                                                               "Q2 · FCFS"]
    assert not page.level_rows[0].isHidden() and page.ready_row.isHidden()
    page.set_time(5)  # test_playback_features: Q0 [P4], Q1 [P1, P2], P3 running in Q0
    assert chips(page.level_rows[0]) == ["P4"] and chips(page.level_rows[1]) == ["P1", "P2"]
    levels = {page.state_table.item(r, 0).text(): page.state_table.item(r, 2).text()
              for r in range(4)}
    assert levels == {"P1": "Q1", "P2": "Q1", "P3": "Q0", "P4": "Q0"}
    assert "queue Q0" in page.cpu_detail.text()
    assert "Q0 q=2" in page.summary.text()
    # A different algorithm hides the level rows again.
    state.run_simulation("fcfs")
    assert page.state_table.isColumnHidden(2) and not page.ready_row.isHidden()


def test_simulation_page_shows_aged_priorities(app_window):
    state, window, _ = app_window
    state.set_processes([P("P1", 0, 2, 1), P("P2", 0, 14, 2), P("P3", 0, 4, 5)])
    state.set_config(replace(state.config, aging_interval=3))
    state.run_simulation("priority_p")
    page = window.pages["simulation"]
    window.navigate("simulation")
    assert page.state_table.horizontalHeaderItem(2).text() == "Priority (aged)"
    page.set_time(12)  # test_aging: P3 aged to 1 and preempts P2 at t=12
    priorities = {page.state_table.item(r, 0).text(): page.state_table.item(r, 2).text()
                  for r in range(3)}
    assert priorities == {"P1": "—", "P2": "2", "P3": "1"}
    messages = [page.log.item(i).text() for i in range(page.log.count())]
    assert any("P3 aged: priority 2 → 1" in m for m in messages)


def test_starving_processes_are_flagged_and_follow_the_threshold(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.run_simulation("fcfs")  # WT 0, 4, 6, 13; auto threshold 2 × 5.75 = 11.5
    page = window.pages["simulation"]
    window.navigate("simulation")
    assert page.gantt.flagged == {"P4"}
    labels = [t.get_text() for t in page.gantt.ax.get_yticklabels()]
    assert "⚠ P4" in labels and "P3" in labels
    assert "Possible starvation: P4" in page.fairness_label.text()
    state.set_starvation_threshold(5)
    assert page.gantt.flagged == {"P3", "P4"}
    analysis = window.pages["analysis"]
    window.navigate("analysis")
    waiting = {analysis.table.item(r, 0).text(): analysis.table.item(r, 8).text()
               for r in range(4)}
    assert waiting == {"P1": "0", "P2": "4", "P3": "⚠ 6", "P4": "⚠ 13"}
    assert analysis.fair_tiles["max_waiting_time"].value_label.text() == "13"
    assert analysis.fair_tiles["jain_fairness"].value_label.text() == "0.833"


def test_reset_restores_mlfq_aging_and_threshold(app_window):
    state, window, _ = app_window
    state.set_config(replace(state.config, mlfq_quanta=(1, 1, 1, 0), mlfq_boost=9,
                             aging_interval=4))
    state.set_starvation_threshold(7)
    window.pages["settings"]._reset_settings()
    assert state.config == SchedulerConfig()
    assert state.settings.starvation_threshold == 0
    page = window.pages["algorithms"]
    assert page.aging.text() == "Off" and page.mlfq_levels.value() == 3


def test_damaged_mlfq_settings_fall_back_to_defaults():
    assert settings_from_dict({"mlfq_quanta": [0, 4]}).mlfq_quanta == [2, 4, 0]
    assert settings_from_dict({"mlfq_quanta": [2, 4, 8, 16, 0]}).mlfq_quanta == [2, 4, 0]
    assert settings_from_dict({"mlfq_quanta": [3, "x"]}).mlfq_quanta == [2, 4, 0]
    assert settings_from_dict({"mlfq_quanta": [3, 0]}).mlfq_quanta == [3, 0]
    assert settings_from_dict({"aging_interval": -2}).aging_interval == 0
    assert AppSettings().starvation_threshold == 0


def test_mlfq_run_from_history_keeps_its_levels(app_window):
    state, window, _ = app_window
    state.set_processes(CLASSIC)
    state.set_config(replace(state.config, mlfq_boost=7))
    result = state.run_simulation("mlfq")  # saved automatically
    state.set_config(SchedulerConfig())  # current settings no longer match the saved run
    reopened = state.open_history_entry(state.current_result_id)
    assert reopened.config.mlfq_boost == 7 and reopened.trace == result.trace
    page = window.pages["simulation"]
    window.navigate("simulation")
    assert page.state_table.horizontalHeaderItem(2).text() == "Level"


def test_battle_marks_aging_and_uses_one_threshold(app_window):
    state, window, _ = app_window
    state.set_processes(sample_processes("Starvation demo (8 processes)"))
    state.set_config(replace(state.config, aging_interval=2))
    page = window.pages["battle"]
    page._run()
    names = [page.table.item(r, 0).text() for r in range(page.table.rowCount())]
    assert "Priority (Preemptive) with aging" in names and "Multilevel Feedback Queue" in names
    assert "same threshold is used for every algorithm" in page.fair_note.text()

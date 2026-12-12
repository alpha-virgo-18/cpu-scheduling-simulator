"""SQLite history persistence tests (uses a temporary database file)."""
import sqlite3

import pytest

from core.invariants import verify_schedule
from core.models import PriorityOrder, SchedulerConfig
from core.scheduler import run_algorithm
from database.history import HistoryError, SimulationHistory
from tests.helpers import CLASSIC, P


@pytest.fixture
def history(tmp_path):
    return SimulationHistory(tmp_path / "test.db")


def test_save_and_load_round_trip(history):
    cfg = SchedulerConfig(time_quantum=3, context_switch_enabled=True, context_switch_cost=1,
                          priority_order=PriorityOrder.HIGHER_IS_HIGHER)
    original = run_algorithm("rr", CLASSIC, cfg)
    sim_id = history.save(original)
    loaded = history.load(sim_id)
    assert loaded == original  # processes, config, segments, results and metrics
    assert verify_schedule(loaded) == []


def test_list_count_and_order(history):
    a = history.save(run_algorithm("fcfs", CLASSIC))
    b = history.save(run_algorithm("sjf", CLASSIC))
    assert history.count() == 2
    entries = history.list_entries()
    assert [e.id for e in entries] == [b, a]  # newest first
    assert entries[0].algorithm_key == "sjf"
    assert entries[0].avg_waiting_time == pytest.approx(5.25)
    assert [e.id for e in history.list_entries(limit=1)] == [b]


def test_delete_cascades_to_child_tables(history, tmp_path):
    sim_id = history.save(run_algorithm("srtf", CLASSIC))
    assert history.delete(sim_id) is True
    assert history.delete(sim_id) is False
    with sqlite3.connect(tmp_path / "test.db") as conn:
        for table in ("simulation_processes", "simulation_segments"):
            assert conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
    with pytest.raises(HistoryError):
        history.load(sim_id)


def test_clear(history):
    for key in ("fcfs", "rr"):
        history.save(run_algorithm(key, CLASSIC))
    assert history.clear() == 2
    assert history.count() == 0


def test_persistence_across_connections(tmp_path):
    path = tmp_path / "persist.db"
    sim_id = SimulationHistory(path).save(run_algorithm("priority_p", [P("A", 0, 2, 1)]))
    assert SimulationHistory(path).load(sim_id).algorithm_key == "priority_p"


def test_special_characters_are_parameterised(history):
    result = run_algorithm("fcfs", [P("x'); DROP TABLE simulations;--", 0, 1)])
    sim_id = history.save(result, note="O'Brien \"quote\"")
    assert history.load(sim_id).processes[0].pid.startswith("x');")
    assert history.count() == 1


def test_unopenable_database_raises_history_error(tmp_path):
    with pytest.raises(HistoryError):
        SimulationHistory(tmp_path)  # a directory, not a file


def test_mlfq_run_round_trip_restores_settings_and_queue_record(history):
    cfg = SchedulerConfig(mlfq_quanta=(1, 3, 0), mlfq_boost=7, context_switch_enabled=True,
                          context_switch_cost=1)
    original = run_algorithm("mlfq", CLASSIC, cfg)
    assert original.trace  # the queue record exists after a run ...
    loaded = history.load(history.save(original))
    assert loaded.config.mlfq_quanta == (1, 3, 0) and loaded.config.mlfq_boost == 7
    assert loaded == original  # ... and is rebuilt when the run is reopened
    entry = history.list_entries()[0]
    assert entry.settings_text == "1/3/FCFS, boost 7, CS=1"


def test_aging_run_round_trip(history):
    original = run_algorithm("priority_p", CLASSIC, SchedulerConfig(aging_interval=4))
    loaded = history.load(history.save(original))
    assert loaded == original and loaded.config.aging_interval == 4
    assert loaded.algorithm_name == "Priority (Preemptive) with aging"
    assert history.list_entries()[0].settings_text == "aging 4, no CS"


def test_damaged_settings_fall_back_to_defaults(history, tmp_path):
    sim_id = history.save(run_algorithm("fcfs", CLASSIC))
    with sqlite3.connect(tmp_path / "test.db") as conn:
        conn.execute("UPDATE simulations SET params_json = 'not json' WHERE id = ?", (sim_id,))
    conn.close()
    assert history.load(sim_id).config == SchedulerConfig()
    assert history.list_entries()[0].params == {}


def test_version_2_database_is_backed_up_and_upgraded(tmp_path):
    db = tmp_path / "cpu_scheduler.db"
    sim_id = SimulationHistory(db).save(run_algorithm("rr", CLASSIC))
    with sqlite3.connect(db) as conn:  # turn it back into a version 2 database
        conn.execute("ALTER TABLE simulations DROP COLUMN params_json")
        conn.execute("PRAGMA user_version = 2")
    conn.close()
    history = SimulationHistory(db)
    backups = list(tmp_path.glob("cpu_scheduler.pre-v3-*.db"))
    assert len(backups) == 1
    with sqlite3.connect(backups[0]) as conn:  # the copy is the untouched version 2 file
        columns = {r[1] for r in conn.execute("PRAGMA table_info(simulations)")}
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    conn.close()
    assert "params_json" not in columns and version == 2
    loaded = history.load(sim_id)  # old runs open with the default MLFQ / aging settings
    assert loaded.config.aging_interval == 0 and verify_schedule(loaded) == []
    with sqlite3.connect(db) as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 3
    conn.close()
    assert history.pre_accounts_backup() is None  # this was not the accounts upgrade

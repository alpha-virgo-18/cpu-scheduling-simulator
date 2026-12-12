"""Input validation, CSV import, random generation and engine facade tests."""
import pytest

from core.models import Process, SchedulerConfig
from core.process import (RandomWorkloadConfig, ValidationError, generate_random_processes,
                          load_processes_csv, make_process, next_pid, parse_int,
                          sample_processes, SAMPLE_DATASETS, save_processes_csv,
                          validate_processes)
from core.scheduler import ALGORITHMS, run_algorithm, run_all
from tests.helpers import P, assert_valid


@pytest.mark.parametrize("raw,expected", [(5, 5), ("7", 7), (" 3 ", 3), ("4.0", 4), (2.0, 2)])
def test_parse_int_accepts_whole_numbers(raw, expected):
    assert parse_int(raw, "X") == expected


@pytest.mark.parametrize("raw", ["", "abc", "2.5", 1.5, True, None])
def test_parse_int_rejects_bad_values(raw):
    with pytest.raises(ValidationError):
        parse_int(raw, "X")


def test_make_process_errors_are_readable():
    with pytest.raises(ValidationError) as exc:
        make_process("", "-1", "0", "x")
    text = str(exc.value)
    assert "Process ID is required" in text
    assert "Arrival Time cannot be negative" in text
    assert "Burst Time must be greater than zero" in text
    assert "Priority must be a whole number" in text


def test_make_process_valid():
    assert make_process(" P1 ", "0", "5", "2", "Editor") == Process("P1", 0, 5, 2, "Editor")


def test_duplicate_ids_rejected_case_insensitive():
    with pytest.raises(ValidationError, match="Duplicate Process ID"):
        validate_processes([P("P1", 0, 1), P("p1", 1, 1)])


def test_empty_workload_rejected():
    with pytest.raises(ValidationError, match="at least one process"):
        run_algorithm("fcfs", [])


@pytest.mark.parametrize("bad", [P("P1", -1, 2), P("P1", 0, 0), P("P1", 0, -3)])
def test_invalid_processes_rejected_by_every_algorithm(bad):
    for key in ALGORITHMS:
        with pytest.raises(ValidationError):
            run_algorithm(key, [bad])


def test_non_integer_values_rejected():
    with pytest.raises(ValidationError, match="must be an integer"):
        validate_processes([Process("P1", 0, 2.5, 1)])  # type: ignore[arg-type]


@pytest.mark.parametrize("cfg", [SchedulerConfig(time_quantum=0),
                                 SchedulerConfig(time_quantum=-2),
                                 SchedulerConfig(context_switch_cost=-1)])
def test_invalid_config_rejected(cfg):
    with pytest.raises(ValidationError):
        run_algorithm("rr", [P("P1", 0, 2)], cfg)


def test_unknown_algorithm():
    with pytest.raises(ValidationError, match="Unknown"):
        run_algorithm("lottery", [P("P1", 0, 2)])


def test_run_all_uses_identical_input():
    procs = sample_processes()
    results = run_all(procs, SchedulerConfig(time_quantum=3))
    assert list(results) == list(ALGORITHMS)
    for r in results.values():
        assert r.processes == tuple(procs)
        assert r.config.time_quantum == 3
        assert_valid(r)


def test_sample_datasets_are_valid():
    for name in SAMPLE_DATASETS:
        procs = sample_processes(name)
        validate_processes(procs)
        for r in run_all(procs).values():
            assert_valid(r)


def test_random_generator_is_valid_and_reproducible():
    cfg = RandomWorkloadConfig(count=20, max_arrival=30, min_burst=2, max_burst=9,
                               min_priority=1, max_priority=3, seed=42)
    a, b = generate_random_processes(cfg), generate_random_processes(cfg)
    assert a == b
    validate_processes(a)
    assert all(0 <= p.arrival_time <= 30 and 2 <= p.burst_time <= 9 and 1 <= p.priority <= 3
               for p in a)
    assert a[0].arrival_time == 0


def test_random_generator_rejects_bad_ranges():
    with pytest.raises(ValidationError):
        generate_random_processes(RandomWorkloadConfig(min_burst=5, max_burst=2))
    with pytest.raises(ValidationError):
        generate_random_processes(RandomWorkloadConfig(count=0))


def test_next_pid():
    assert next_pid([P("P1", 0, 1), P("P2", 0, 1)]) == "P3"
    assert next_pid([P("P2", 0, 1)]) == "P1"


def test_csv_round_trip(tmp_path):
    procs = sample_processes()
    path = tmp_path / "procs.csv"
    save_processes_csv(procs, path)
    assert load_processes_csv(path) == procs


def test_csv_import_with_aliases_and_missing_priority(tmp_path):
    path = tmp_path / "in.csv"
    path.write_text("ID,Arrival,Burst\nA,0,3\nB,2,4\n", encoding="utf-8")
    assert load_processes_csv(path) == [Process("A", 0, 3, 0), Process("B", 2, 4, 0)]


def test_csv_import_reports_row_errors(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("pid,arrival_time,burst_time,priority\nP1,0,5,1\nP2,-1,0,x\n",
                    encoding="utf-8")
    with pytest.raises(ValidationError) as exc:
        load_processes_csv(path)
    assert all(msg.startswith("Row 3") for msg in exc.value.errors)
    assert len(exc.value.errors) == 3


def test_csv_import_missing_columns(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("name,arrival\nx,1\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="missing"):
        load_processes_csv(path)


def test_csv_import_duplicate_ids(tmp_path):
    path = tmp_path / "dup.csv"
    path.write_text("pid,arrival_time,burst_time\nP1,0,1\nP1,1,1\n", encoding="utf-8")
    with pytest.raises(ValidationError, match="Duplicate"):
        load_processes_csv(path)


def test_shipped_sample_csv_imports_and_runs():
    from pathlib import Path
    path = Path(__file__).resolve().parent.parent / "assets" / "sample_processes.csv"
    processes = load_processes_csv(path)
    assert [p.pid for p in processes] == ["P1", "P2", "P3", "P4", "P5", "P6"]
    for key in ALGORITHMS:
        assert_valid(run_algorithm(key, processes, SchedulerConfig(time_quantum=3)))
    # FCFS by hand: P1 0-7, P2 7-10, P3 10-19, P4 19-21, P5 21-26, P6 26-30.
    fcfs = run_algorithm("fcfs", processes, SchedulerConfig())
    assert {r.pid: r.completion_time for r in fcfs.process_results} == {
        "P1": 7, "P2": 10, "P3": 19, "P4": 21, "P5": 26, "P6": 30}
    # Waiting = 0 + 6 + 8 + 15 + 15 + 11 = 55  ->  55 / 6
    assert fcfs.metrics.avg_waiting_time == pytest.approx(55 / 6)


def test_identical_processes():
    # Three identical processes: every tie falls through to natural PID order.
    procs = [P("P3", 0, 4), P("P1", 0, 4), P("P2", 0, 4)]
    results = run_all(procs, SchedulerConfig(time_quantum=2))
    for key, result in results.items():
        assert_valid(result)
        completion = {r.pid: r.completion_time for r in result.process_results}
        if key in ("rr", "mlfq"):  # P1 0-2 P2 2-4 P3 4-6 P1 6-8 P2 8-10 P3 10-12
            # (MLFQ: each uses its Q0 quantum of 2, then finishes within Q1's quantum 4)
            assert completion == {"P1": 8, "P2": 10, "P3": 12}
        else:  # no strict winner, so nobody is preempted: P1 0-4 P2 4-8 P3 8-12
            assert completion == {"P1": 4, "P2": 8, "P3": 12}, key

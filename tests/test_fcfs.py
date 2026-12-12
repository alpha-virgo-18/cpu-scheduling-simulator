"""FCFS tests. Expected values were worked out by hand (see comments)."""
import pytest

from algorithms import schedule_fcfs
from core.models import SchedulerConfig
from tests.helpers import CLASSIC, P, assert_times, assert_valid, timeline


def test_classic_workload():
    # Gantt: P1 0-5 | P2 5-8 | P3 8-16 | P4 16-22
    r = schedule_fcfs(CLASSIC)
    assert timeline(r) == [("P1", 0, 5), ("P2", 5, 8), ("P3", 8, 16), ("P4", 16, 22)]
    assert_times(r,
                 completion={"P1": 5, "P2": 8, "P3": 16, "P4": 22},
                 waiting={"P1": 0, "P2": 4, "P3": 6, "P4": 13},
                 turnaround={"P1": 5, "P2": 7, "P3": 14, "P4": 19},
                 response={"P1": 0, "P2": 4, "P3": 6, "P4": 13})
    assert r.metrics.avg_waiting_time == pytest.approx(5.75)
    assert r.metrics.avg_turnaround_time == pytest.approx(11.25)
    assert r.context_switches == 3
    assert_valid(r)


def test_single_process():
    r = schedule_fcfs([P("A", 0, 7)])
    assert timeline(r) == [("A", 0, 7)]
    assert_times(r, {"A": 7}, {"A": 0}, {"A": 7}, {"A": 0})
    assert r.context_switches == 0
    assert r.metrics.cpu_utilization == pytest.approx(100.0)


def test_single_process_arriving_late_creates_initial_idle():
    r = schedule_fcfs([P("A", 4, 2)])
    assert timeline(r) == [("Idle", 0, 4), ("A", 4, 6)]
    assert r.metrics.idle_time == 4
    assert r.metrics.cpu_utilization == pytest.approx(2 / 6 * 100)
    assert_valid(r)


def test_idle_gap_between_processes():
    # P1 runs 2-5, CPU idle 5-8, P2 runs 8-10. Idle->process is not a context switch.
    r = schedule_fcfs([P("P1", 2, 3), P("P2", 8, 2)])
    assert timeline(r) == [("Idle", 0, 2), ("P1", 2, 5), ("Idle", 5, 8), ("P2", 8, 10)]
    assert r.context_switches == 0
    assert r.metrics.idle_time == 5
    assert r.metrics.cpu_utilization == pytest.approx(50.0)
    assert_valid(r)


def test_simultaneous_arrivals_use_natural_pid_order():
    r = schedule_fcfs([P("P10", 0, 1), P("P2", 0, 1), P("P1", 0, 1)])
    assert [s.pid for s in r.segments] == ["P1", "P2", "P10"]


def test_input_order_does_not_matter():
    shuffled = [CLASSIC[2], CLASSIC[0], CLASSIC[3], CLASSIC[1]]
    assert timeline(schedule_fcfs(shuffled)) == timeline(schedule_fcfs(CLASSIC))


def test_results_keep_input_order():
    shuffled = [CLASSIC[2], CLASSIC[0]]
    r = schedule_fcfs(shuffled)
    assert [x.pid for x in r.process_results] == ["P3", "P1"]


def test_context_switch_overhead():
    # cost 1: P1 0-5 | CS 5-6 | P2 6-9 | CS 9-10 | P3 10-18 | CS 18-19 | P4 19-25
    r = schedule_fcfs(CLASSIC, SchedulerConfig(context_switch_enabled=True, context_switch_cost=1))
    assert timeline(r) == [("P1", 0, 5), ("CS P1→P2", 5, 6), ("P2", 6, 9), ("CS P2→P3", 9, 10),
                           ("P3", 10, 18), ("CS P3→P4", 18, 19), ("P4", 19, 25)]
    assert_times(r,
                 completion={"P1": 5, "P2": 9, "P3": 18, "P4": 25},
                 waiting={"P1": 0, "P2": 5, "P3": 8, "P4": 16},
                 turnaround={"P1": 5, "P2": 8, "P3": 16, "P4": 22},
                 response={"P1": 0, "P2": 5, "P3": 8, "P4": 16})
    m = r.metrics
    assert (m.busy_time, m.overhead_time, m.idle_time, m.total_time) == (22, 3, 0, 25)
    assert m.cpu_utilization == pytest.approx(88.0)
    assert m.avg_waiting_time == pytest.approx(7.25)
    assert_valid(r)


def test_overhead_not_applied_after_idle():
    # P1 0-2, idle 2-5, P2 5-6 (no switch after idle), CS 6-8, P3 8-9
    cfg = SchedulerConfig(context_switch_enabled=True, context_switch_cost=2)
    r = schedule_fcfs([P("P1", 0, 2), P("P2", 5, 1), P("P3", 5, 1)], cfg)
    assert timeline(r) == [("P1", 0, 2), ("Idle", 2, 5), ("P2", 5, 6),
                           ("CS P2→P3", 6, 8), ("P3", 8, 9)]
    assert r.context_switches == 1
    assert (r.metrics.idle_time, r.metrics.overhead_time, r.metrics.busy_time) == (3, 2, 4)
    assert_valid(r)


def test_disabled_overhead_ignores_cost():
    cfg = SchedulerConfig(context_switch_enabled=False, context_switch_cost=5)
    assert timeline(schedule_fcfs(CLASSIC, cfg)) == timeline(schedule_fcfs(CLASSIC))


def test_very_large_burst_times():
    r = schedule_fcfs([P("P1", 0, 5_000_000), P("P2", 1, 3_000_000)])
    assert timeline(r) == [("P1", 0, 5_000_000), ("P2", 5_000_000, 8_000_000)]
    assert r.result_for("P2").waiting_time == 4_999_999
    assert_valid(r)

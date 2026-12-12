"""SRTF (preemptive SJF) tests with hand-calculated expectations."""
import pytest

from algorithms import schedule_srtf
from core.models import SchedulerConfig
from tests.helpers import CLASSIC, P, assert_times, assert_valid, timeline


def test_classic_workload():
    # P1 0-1 (P2 arrives rem 3 < 4) | P2 1-4 | P1 4-8 | P4 8-14 | P3 14-22
    r = schedule_srtf(CLASSIC)
    assert timeline(r) == [("P1", 0, 1), ("P2", 1, 4), ("P1", 4, 8), ("P4", 8, 14),
                           ("P3", 14, 22)]
    assert_times(r,
                 completion={"P1": 8, "P2": 4, "P3": 22, "P4": 14},
                 waiting={"P1": 3, "P2": 0, "P3": 12, "P4": 5},
                 turnaround={"P1": 8, "P2": 3, "P3": 20, "P4": 11},
                 response={"P1": 0, "P2": 0, "P3": 12, "P4": 5})
    assert r.metrics.avg_waiting_time == pytest.approx(5.0)
    assert r.metrics.avg_response_time == pytest.approx(4.25)
    assert r.context_switches == 4
    assert_valid(r)


def test_silberschatz_example():
    # Operating System Concepts: avg waiting time 6.5
    r = schedule_srtf([P("P1", 0, 8), P("P2", 1, 4), P("P3", 2, 9), P("P4", 3, 5)])
    assert timeline(r) == [("P1", 0, 1), ("P2", 1, 5), ("P4", 5, 10), ("P1", 10, 17),
                           ("P3", 17, 26)]
    assert r.metrics.avg_waiting_time == pytest.approx(6.5)
    assert {x.pid: x.response_time for x in r.process_results} == \
        {"P1": 0, "P2": 0, "P3": 15, "P4": 2}
    assert_valid(r)


def test_equal_remaining_time_does_not_preempt():
    # At t=1 P1 has 3 left and P2 needs 3: tie -> running process continues.
    r = schedule_srtf([P("P1", 0, 4), P("P2", 1, 3)])
    assert timeline(r) == [("P1", 0, 4), ("P2", 4, 7)]
    assert r.context_switches == 1


def test_preempted_process_resumes_and_response_time_uses_first_start():
    r = schedule_srtf([P("P1", 0, 6), P("P2", 2, 1)])
    assert timeline(r) == [("P1", 0, 2), ("P2", 2, 3), ("P1", 3, 7)]
    assert r.result_for("P1").response_time == 0
    assert r.result_for("P1").waiting_time == 1


def test_idle_and_late_arrivals():
    r = schedule_srtf([P("P1", 2, 2), P("P2", 6, 3), P("P3", 7, 1)])
    assert timeline(r) == [("Idle", 0, 2), ("P1", 2, 4), ("Idle", 4, 6), ("P2", 6, 7),
                           ("P3", 7, 8), ("P2", 8, 10)]
    assert r.context_switches == 2  # P2->P3, P3->P2 (idle->P1 and idle->P2 not counted)
    assert_valid(r)


def test_switch_overhead_with_arrival_during_switch():
    # cost 1. t=1: P2 (5) preempts P1 (9 left) -> CS 1-2. P3 (1) arrives at 2 when the
    # switch ends and is strictly shorter than P2 -> second switch 2-3 before P2 runs.
    cfg = SchedulerConfig(context_switch_enabled=True, context_switch_cost=1)
    r = schedule_srtf([P("P1", 0, 10), P("P2", 1, 5), P("P3", 2, 1)], cfg)
    assert timeline(r) == [("P1", 0, 1), ("CS P1→P2", 1, 2), ("CS P2→P3", 2, 3), ("P3", 3, 4),
                           ("CS P3→P2", 4, 5), ("P2", 5, 10), ("CS P2→P1", 10, 11),
                           ("P1", 11, 20)]
    assert_times(r, completion={"P1": 20, "P2": 10, "P3": 4},
                 waiting={"P1": 10, "P2": 4, "P3": 1},
                 turnaround={"P1": 20, "P2": 9, "P3": 2},
                 response={"P1": 0, "P2": 4, "P3": 1})
    assert r.context_switches == 4
    assert r.metrics.cpu_utilization == pytest.approx(80.0)
    assert_valid(r)


def test_same_workload_without_overhead():
    r = schedule_srtf([P("P1", 0, 10), P("P2", 1, 5), P("P3", 2, 1)])
    assert timeline(r) == [("P1", 0, 1), ("P2", 1, 2), ("P3", 2, 3), ("P2", 3, 7),
                           ("P1", 7, 16)]
    assert r.metrics.avg_waiting_time == pytest.approx(7 / 3)
    assert r.context_switches == 4


def test_very_large_burst_is_event_driven():
    r = schedule_srtf([P("P1", 0, 1_000_000), P("P2", 1, 5)])
    assert timeline(r) == [("P1", 0, 1), ("P2", 1, 6), ("P1", 6, 1_000_005)]
    assert_valid(r)


def test_zero_arrival_simultaneous():
    r = schedule_srtf([P("P1", 0, 3), P("P2", 0, 3), P("P3", 0, 1)])
    assert [s.pid for s in r.segments] == ["P3", "P1", "P2"]

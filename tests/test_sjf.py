"""Non-preemptive SJF tests with hand-calculated expectations."""
import pytest

from algorithms import schedule_sjf
from core.models import SchedulerConfig
from tests.helpers import CLASSIC, P, assert_times, assert_valid, timeline


def test_classic_workload():
    # t=0 only P1 -> 0-5; at 5: P2(3) P4(6) P3(8) -> P2 5-8, P4 8-14, P3 14-22
    r = schedule_sjf(CLASSIC)
    assert timeline(r) == [("P1", 0, 5), ("P2", 5, 8), ("P4", 8, 14), ("P3", 14, 22)]
    assert_times(r,
                 completion={"P1": 5, "P2": 8, "P3": 22, "P4": 14},
                 waiting={"P1": 0, "P2": 4, "P3": 12, "P4": 5},
                 turnaround={"P1": 5, "P2": 7, "P3": 20, "P4": 11},
                 response={"P1": 0, "P2": 4, "P3": 12, "P4": 5})
    assert r.metrics.avg_waiting_time == pytest.approx(5.25)
    assert r.metrics.avg_turnaround_time == pytest.approx(10.75)
    assert_valid(r)


def test_only_arrived_processes_are_considered():
    # The 1-unit job arrives at 1, but P1 already holds the CPU (non-preemptive).
    r = schedule_sjf([P("P1", 0, 6), P("P2", 1, 1)])
    assert timeline(r) == [("P1", 0, 6), ("P2", 6, 7)]


def test_simultaneous_arrival_picks_shortest():
    r = schedule_sjf([P("P1", 0, 8), P("P2", 0, 2), P("P3", 0, 4)])
    assert timeline(r) == [("P2", 0, 2), ("P3", 2, 6), ("P1", 6, 14)]
    assert r.metrics.avg_waiting_time == pytest.approx((0 + 2 + 6) / 3)


def test_tie_on_burst_uses_arrival_then_pid():
    # At t=4: P4(1) first; then P2/P3 tie on burst=3 and arrival=2 -> P2 by PID.
    r = schedule_sjf([P("P1", 0, 4), P("P2", 2, 3), P("P3", 2, 3), P("P4", 3, 1)])
    assert timeline(r) == [("P1", 0, 4), ("P4", 4, 5), ("P2", 5, 8), ("P3", 8, 11)]
    # Tie on burst, different arrival -> earlier arrival wins.
    r2 = schedule_sjf([P("P1", 0, 4), P("PB", 2, 3), P("PA", 3, 3)])
    assert [s.pid for s in r2.segments] == ["P1", "PB", "PA"]
    # Natural PID ordering: P2 before P10.
    r3 = schedule_sjf([P("P1", 0, 4), P("P10", 1, 3), P("P2", 1, 3)])
    assert [s.pid for s in r3.segments] == ["P1", "P2", "P10"]


def test_idle_periods():
    # idle 0-3, P1 3-5, idle 5-10, P2 10-11, P3 11-15
    r = schedule_sjf([P("P1", 3, 2), P("P2", 10, 1), P("P3", 10, 4)])
    assert timeline(r) == [("Idle", 0, 3), ("P1", 3, 5), ("Idle", 5, 10),
                           ("P2", 10, 11), ("P3", 11, 15)]
    assert_times(r, {"P1": 5, "P2": 11, "P3": 15}, {"P1": 0, "P2": 0, "P3": 1},
                 {"P1": 2, "P2": 1, "P3": 5}, {"P1": 0, "P2": 0, "P3": 1})
    assert r.metrics.idle_time == 8
    assert r.metrics.cpu_utilization == pytest.approx(7 / 15 * 100)
    assert r.context_switches == 1
    assert_valid(r)


def test_overhead_decision_made_before_switch():
    # cost 1: at t=4 P1 done, only P2 ready -> CS 4-5; P3 (burst 1) arrives at 5,
    # but SJF is non-preemptive and P2 was already chosen.
    cfg = SchedulerConfig(context_switch_enabled=True, context_switch_cost=1)
    r = schedule_sjf([P("P1", 0, 4), P("P2", 1, 5), P("P3", 5, 1)], cfg)
    assert timeline(r) == [("P1", 0, 4), ("CS P1→P2", 4, 5), ("P2", 5, 10),
                           ("CS P2→P3", 10, 11), ("P3", 11, 12)]
    assert_valid(r)


def test_single_process():
    r = schedule_sjf([P("X", 0, 3)])
    assert timeline(r) == [("X", 0, 3)]
    assert_valid(r)

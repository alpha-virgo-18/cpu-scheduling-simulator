"""Priority scheduling tests (both variants, both priority orders)."""
import pytest

from algorithms import schedule_priority_non_preemptive as prio_np
from algorithms import schedule_priority_preemptive as prio_p
from core.models import PriorityOrder, SchedulerConfig
from tests.helpers import PRIORITY_SET, P, assert_times, assert_valid, timeline

HIGH = SchedulerConfig(priority_order=PriorityOrder.HIGHER_IS_HIGHER)


def test_non_preemptive_lower_number_is_higher():
    # P1 0-10 | P2(1) 10-11 | P5(2) 11-16 | P3(4) 16-18 | P4(5) 18-19
    r = prio_np(PRIORITY_SET)
    assert timeline(r) == [("P1", 0, 10), ("P2", 10, 11), ("P5", 11, 16), ("P3", 16, 18),
                           ("P4", 18, 19)]
    assert_times(r,
                 completion={"P1": 10, "P2": 11, "P3": 18, "P4": 19, "P5": 16},
                 waiting={"P1": 0, "P2": 9, "P3": 14, "P4": 15, "P5": 7},
                 turnaround={"P1": 10, "P2": 10, "P3": 16, "P4": 16, "P5": 12},
                 response={"P1": 0, "P2": 9, "P3": 14, "P4": 15, "P5": 7})
    assert r.metrics.avg_waiting_time == pytest.approx(9.0)
    assert r.metrics.avg_turnaround_time == pytest.approx(12.8)
    assert_valid(r)


def test_preemptive_lower_number_is_higher():
    # P1 0-1 | P2 1-2 | P1 2-4 | P5 4-9 | P1 9-16 | P3 16-18 | P4 18-19
    r = prio_p(PRIORITY_SET)
    assert timeline(r) == [("P1", 0, 1), ("P2", 1, 2), ("P1", 2, 4), ("P5", 4, 9),
                           ("P1", 9, 16), ("P3", 16, 18), ("P4", 18, 19)]
    assert_times(r,
                 completion={"P1": 16, "P2": 2, "P3": 18, "P4": 19, "P5": 9},
                 waiting={"P1": 6, "P2": 0, "P3": 14, "P4": 15, "P5": 0},
                 turnaround={"P1": 16, "P2": 1, "P3": 16, "P4": 16, "P5": 5},
                 response={"P1": 0, "P2": 0, "P3": 14, "P4": 15, "P5": 0})
    assert r.metrics.avg_waiting_time == pytest.approx(7.0)
    assert r.metrics.avg_response_time == pytest.approx(5.8)
    assert r.context_switches == 6
    assert_valid(r)


def test_non_preemptive_higher_number_is_higher():
    r = prio_np(PRIORITY_SET, HIGH)
    assert timeline(r) == [("P1", 0, 10), ("P4", 10, 11), ("P3", 11, 13), ("P5", 13, 18),
                           ("P2", 18, 19)]
    assert_valid(r)


def test_preemptive_higher_number_is_higher():
    # P1 0-2 | P3 2-3 | P4 3-4 | P3 4-5 | P1 5-13 | P5 13-18 | P2 18-19
    r = prio_p(PRIORITY_SET, HIGH)
    assert timeline(r) == [("P1", 0, 2), ("P3", 2, 3), ("P4", 3, 4), ("P3", 4, 5),
                           ("P1", 5, 13), ("P5", 13, 18), ("P2", 18, 19)]
    assert_times(r,
                 completion={"P1": 13, "P2": 19, "P3": 5, "P4": 4, "P5": 18},
                 waiting={"P1": 3, "P2": 17, "P3": 1, "P4": 0, "P5": 9},
                 turnaround={"P1": 13, "P2": 18, "P3": 3, "P4": 1, "P5": 14},
                 response={"P1": 0, "P2": 17, "P3": 0, "P4": 0, "P5": 9})
    assert_valid(r)


def test_priority_ties_use_arrival_then_pid():
    # Same priority and arrival -> PID order.
    r = prio_np([P("P1", 0, 3, 2), P("P3", 1, 2, 1), P("P2", 1, 2, 1)])
    assert [s.pid for s in r.segments] == ["P1", "P2", "P3"]
    # Same priority, different arrival -> earlier arrival.
    r = prio_np([P("P1", 0, 3, 2), P("P2", 2, 2, 1), P("P3", 1, 2, 1)])
    assert [s.pid for s in r.segments] == ["P1", "P3", "P2"]


def test_preemptive_equal_priority_does_not_preempt():
    r = prio_p([P("P1", 0, 4, 1), P("P2", 1, 2, 1)])
    assert timeline(r) == [("P1", 0, 4), ("P2", 4, 6)]
    assert r.context_switches == 1


def test_idle_cpu():
    r = prio_p([P("P1", 3, 2, 1), P("P2", 9, 1, 1)])
    assert timeline(r) == [("Idle", 0, 3), ("P1", 3, 5), ("Idle", 5, 9), ("P2", 9, 10)]
    assert r.context_switches == 0
    assert_valid(r)


def test_negative_priorities_are_allowed():
    r = prio_np([P("P1", 0, 1, 0), P("P2", 0, 1, -5)])
    assert [s.pid for s in r.segments] == ["P2", "P1"]


def test_preemptive_with_overhead():
    # cost 1: P1(3) 0-1; P2(1) arrives -> CS 1-2; P2 2-3; CS 3-4; P1 4-13
    cfg = SchedulerConfig(context_switch_enabled=True, context_switch_cost=1)
    r = prio_p([P("P1", 0, 10, 3), P("P2", 1, 1, 1)], cfg)
    assert timeline(r) == [("P1", 0, 1), ("CS P1→P2", 1, 2), ("P2", 2, 3),
                           ("CS P2→P1", 3, 4), ("P1", 4, 13)]
    assert r.result_for("P2").response_time == 1
    assert_valid(r)

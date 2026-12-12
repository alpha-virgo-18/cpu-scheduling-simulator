"""Round Robin tests with hand-traced ready queues."""
import pytest

from algorithms import schedule_fcfs, schedule_round_robin
from core.models import SchedulerConfig
from tests.helpers import CLASSIC, P, assert_times, assert_valid, timeline


def rr(processes, q, cost=0):
    return schedule_round_robin(processes, SchedulerConfig(
        time_quantum=q, context_switch_enabled=cost > 0, context_switch_cost=cost or 1))


def test_classic_workload_quantum_2():
    # Queue trace: [P1] -> P1 0-2 -> [P2,P3,P1] -> P2 2-4 -> [P3,P1,P4,P2] -> ...
    r = rr(CLASSIC, 2)
    assert timeline(r) == [
        ("P1", 0, 2), ("P2", 2, 4), ("P3", 4, 6), ("P1", 6, 8), ("P4", 8, 10),
        ("P2", 10, 11), ("P3", 11, 13), ("P1", 13, 14), ("P4", 14, 16), ("P3", 16, 18),
        ("P4", 18, 20), ("P3", 20, 22)]
    assert_times(r,
                 completion={"P1": 14, "P2": 11, "P3": 22, "P4": 20},
                 waiting={"P1": 9, "P2": 7, "P3": 12, "P4": 11},
                 turnaround={"P1": 14, "P2": 10, "P3": 20, "P4": 17},
                 response={"P1": 0, "P2": 1, "P3": 2, "P4": 5})
    assert r.metrics.avg_waiting_time == pytest.approx(9.75)
    assert r.metrics.avg_turnaround_time == pytest.approx(15.25)
    assert r.metrics.avg_response_time == pytest.approx(2.0)
    assert r.context_switches == 11
    assert_valid(r)


def test_silberschatz_example_quantum_4():
    # P1 0-4 | P2 4-7 | P3 7-10 | P1 10-30 (alone: keeps CPU, no switch) -> avg WT 17/3
    r = rr([P("P1", 0, 24), P("P2", 0, 3), P("P3", 0, 3)], 4)
    assert timeline(r) == [("P1", 0, 4), ("P2", 4, 7), ("P3", 7, 10), ("P1", 10, 30)]
    assert r.metrics.avg_waiting_time == pytest.approx(17 / 3)
    assert r.context_switches == 3
    assert_valid(r)


def test_arrival_at_quantum_expiry_is_queued_before_preempted_process():
    r = rr([P("P1", 0, 4), P("P2", 2, 2)], 2)
    assert timeline(r) == [("P1", 0, 2), ("P2", 2, 4), ("P1", 4, 6)]


def test_quantum_1():
    r = rr([P("P1", 0, 2), P("P2", 0, 2)], 1)
    assert timeline(r) == [("P1", 0, 1), ("P2", 1, 2), ("P1", 2, 3), ("P2", 3, 4)]
    assert_times(r, {"P1": 3, "P2": 4}, {"P1": 1, "P2": 2}, {"P1": 3, "P2": 4},
                 {"P1": 0, "P2": 1})


@pytest.mark.parametrize("q", [1, 2, 3, 5, 8, 100])
def test_different_quantum_values_are_valid(q):
    assert_valid(rr(CLASSIC, q))


def test_huge_quantum_behaves_like_fcfs():
    assert timeline(rr(CLASSIC, 100)) == timeline(schedule_fcfs(CLASSIC))


def test_idle_period_and_single_process_continues():
    r = rr([P("P1", 0, 1), P("P2", 5, 3)], 2)
    assert timeline(r) == [("P1", 0, 1), ("Idle", 1, 5), ("P2", 5, 8)]
    assert r.context_switches == 0
    assert_valid(r)


def test_simultaneous_arrivals_natural_order():
    r = rr([P("P10", 0, 1), P("P2", 0, 1), P("P1", 0, 1)], 2)
    assert [s.pid for s in r.segments] == ["P1", "P2", "P10"]


def test_context_switch_overhead():
    # P1 0-2 | CS 2-3 | P2 3-5 | CS 5-6 | P1 6-7
    r = rr([P("P1", 0, 3), P("P2", 0, 2)], 2, cost=1)
    assert timeline(r) == [("P1", 0, 2), ("CS P1→P2", 2, 3), ("P2", 3, 5),
                           ("CS P2→P1", 5, 6), ("P1", 6, 7)]
    assert_times(r, {"P1": 7, "P2": 5}, {"P1": 4, "P2": 3}, {"P1": 7, "P2": 5},
                 {"P1": 0, "P2": 3})
    assert r.context_switches == 2
    assert r.metrics.cpu_utilization == pytest.approx(5 / 7 * 100)
    assert_valid(r)


def test_arrival_during_switch_goes_behind_requeued_process():
    # q=2, cost=2: P1 0-2, requeued; CS 2-4 to P2; P3 arrives at 3 (during switch)
    # -> queue is [P1, P3] -> P2 4-6, then P1, then P3.
    r = rr([P("P1", 0, 3), P("P2", 0, 2), P("P3", 3, 1)], 2, cost=2)
    assert [s.label for s in r.segments] == ["P1", "CS P1→P2", "P2", "CS P2→P1", "P1",
                                             "CS P1→P3", "P3"]
    assert_valid(r)


def test_very_large_bursts():
    r = rr([P("P1", 0, 2_000_000), P("P2", 0, 3)], 1_000_000)
    assert timeline(r) == [("P1", 0, 1_000_000), ("P2", 1_000_000, 1_000_003),
                           ("P1", 1_000_003, 2_000_003)]

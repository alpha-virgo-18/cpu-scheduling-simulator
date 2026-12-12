"""Aging for priority scheduling, with hand-calculated effective priorities.

Rule (core/aging.py): effective priority = base − ⌊waited / k⌋, never better than the
most urgent priority in the workload; waited = t − arrival − executed.
"""
import pytest

from algorithms import schedule_priority_non_preemptive, schedule_priority_preemptive
from core.aging import aged_rank, aging_steps
from core.models import PriorityOrder, SchedulerConfig
from tests.helpers import PRIORITY_SET, P, assert_times, assert_valid, by_pid, timeline


def cfg(k, order=PriorityOrder.LOWER_IS_HIGHER, cost=0):
    return SchedulerConfig(aging_interval=k, priority_order=order,
                           context_switch_enabled=cost > 0, context_switch_cost=cost or 1)


def waits(result):
    return {pid: r.waiting_time for pid, r in by_pid(result).items()}


def test_aged_rank_rule():
    assert aged_rank(5, waited=7, interval=2, best_rank=1) == 2  # 5 − 3
    assert aged_rank(5, waited=20, interval=2, best_rank=1) == 1  # capped at the top
    assert aged_rank(1, waited=99, interval=1, best_rank=1) == 1  # already at the top
    assert aged_rank(5, waited=99, interval=0, best_rank=1) == 5  # aging off


def test_non_preemptive_without_aging_starves_low_priority():
    # P1 0-10; at t=10 the order is by priority alone: P2(1) P5(2) P3(4) P4(5).
    r = schedule_priority_non_preemptive(PRIORITY_SET, cfg(0))
    assert timeline(r) == [("P1", 0, 10), ("P2", 10, 11), ("P5", 11, 16), ("P3", 16, 18),
                           ("P4", 18, 19)]
    assert waits(r) == {"P1": 0, "P2": 9, "P3": 14, "P4": 15, "P5": 7}


def test_non_preemptive_aging_every_2_units():
    # Top priority in the workload is 1 (the cap). At t=10 waited: P2 9, P3 8, P4 7, P5 6
    #   effective: P2 1, P3 4−4=0→1, P4 5−3=2, P5 2−3→1  -> tie at 1, earliest arrival P2
    # t=11: P3 4−⌊9/2⌋→1, P4 5−⌊8/2⌋=1, P5 →1          -> P3 (arrived 2)
    # t=13: P4 →1, P5 →1                                 -> P4 (arrived 3), then P5
    r = schedule_priority_non_preemptive(PRIORITY_SET, cfg(2))
    assert timeline(r) == [("P1", 0, 10), ("P2", 10, 11), ("P3", 11, 13), ("P4", 13, 14),
                           ("P5", 14, 19)]
    assert_times(r,
                 completion={"P1": 10, "P2": 11, "P3": 13, "P4": 14, "P5": 19},
                 waiting={"P1": 0, "P2": 9, "P3": 9, "P4": 10, "P5": 10},
                 turnaround={"P1": 10, "P2": 10, "P3": 11, "P4": 11, "P5": 15},
                 response={"P1": 0, "P2": 9, "P3": 9, "P4": 10, "P5": 10})
    assert r.metrics.avg_waiting_time == pytest.approx(38 / 5)
    assert r.metrics.max_waiting_time == 10  # was 15 without aging
    assert r.algorithm_name == "Priority (Non-preemptive) with aging"
    assert_valid(r)


def test_non_preemptive_aging_every_3_units():
    # t=10: P2 1, P3 4−2=2, P4 5−2=3, P5 2−2→1      -> P2 (arrived before P5)
    # t=11: P3 4−3=1, P4 5−2=3, P5 →1               -> P3 (arrived 2) before P5 (4)
    # t=13: P4 5−3=2, P5 1                          -> P5 13-18, then P4 18-19
    r = schedule_priority_non_preemptive(PRIORITY_SET, cfg(3))
    assert timeline(r) == [("P1", 0, 10), ("P2", 10, 11), ("P3", 11, 13), ("P5", 13, 18),
                           ("P4", 18, 19)]
    assert waits(r) == {"P1": 0, "P2": 9, "P3": 9, "P4": 15, "P5": 9}
    assert r.metrics.avg_waiting_time == pytest.approx(42 / 5)


def test_slow_aging_can_leave_the_order_unchanged():
    # k=4 at t=10: P2 1, P3 4−2=2, P4 5−1=4, P5 2−1=1 -> P2; t=11: P5 1 beats P3 2 ...
    plain = schedule_priority_non_preemptive(PRIORITY_SET, cfg(0))
    assert timeline(schedule_priority_non_preemptive(PRIORITY_SET, cfg(4))) == timeline(plain)


def test_preemptive_aging_preempts_when_a_waiting_process_overtakes():
    # Priorities 1, 2, 5 (cap 1), k=3. P1 0-2. P2 (2) runs from t=2 and does not age
    # while running. P3 waited 12 at t=12: 5−4 = 1 < 2, so it preempts P2.
    # P3 12-16 (now at the top, cannot be overtaken), P2 16-20.
    procs = [P("P1", 0, 2, 1), P("P2", 0, 14, 2), P("P3", 0, 4, 5)]
    plain = schedule_priority_preemptive(procs, cfg(0))
    assert timeline(plain) == [("P1", 0, 2), ("P2", 2, 16), ("P3", 16, 20)]
    r = schedule_priority_preemptive(procs, cfg(3))
    assert timeline(r) == [("P1", 0, 2), ("P2", 2, 12), ("P3", 12, 16), ("P2", 16, 20)]
    assert_times(r,
                 completion={"P1": 2, "P2": 20, "P3": 16},
                 waiting={"P1": 0, "P2": 6, "P3": 12},
                 turnaround={"P1": 2, "P2": 20, "P3": 16},
                 response={"P1": 0, "P2": 2, "P3": 12})
    assert r.context_switches == 3
    assert r.metrics.max_waiting_time == 12 < plain.metrics.max_waiting_time == 16
    assert_valid(r)


def test_waiting_during_a_context_switch_counts_for_aging():
    # Same workload, cost 1. Switch P1→P2 2-3: P2 waited 3 units by t=3 -> priority 1 (the
    # top), so P3 can never overtake it any more: P2 3-17, switch 17-18, P3 18-22.
    procs = [P("P1", 0, 2, 1), P("P2", 0, 14, 2), P("P3", 0, 4, 5)]
    r = schedule_priority_preemptive(procs, cfg(3, cost=1))
    assert timeline(r) == [("P1", 0, 2), ("CS P1→P2", 2, 3), ("P2", 3, 17),
                           ("CS P2→P3", 17, 18), ("P3", 18, 22)]
    assert waits(r) == {"P1": 0, "P2": 3, "P3": 18}
    assert_valid(r)


def test_equal_priorities_never_age_past_each_other():
    # Everyone already has the top priority: aging changes nothing.
    procs = [P("P1", 0, 5, 3), P("P2", 1, 4, 3), P("P3", 2, 2, 3)]
    for schedule in (schedule_priority_non_preemptive, schedule_priority_preemptive):
        assert timeline(schedule(procs, cfg(1))) == timeline(schedule(procs, cfg(0)))


def test_larger_number_means_higher_priority_mirrors_the_rule():
    # The k=3 preemptive example with priorities mirrored (1,2,5 -> 5,4,1).
    procs = [P("P1", 0, 2, 5), P("P2", 0, 14, 4), P("P3", 0, 4, 1)]
    r = schedule_priority_preemptive(procs, cfg(3, PriorityOrder.HIGHER_IS_HIGHER))
    assert timeline(r) == [("P1", 0, 2), ("P2", 2, 12), ("P3", 12, 16), ("P2", 16, 20)]


def test_aging_steps_are_derived_from_the_timeline():
    procs = [P("P1", 0, 2, 1), P("P2", 0, 14, 2), P("P3", 0, 4, 5)]
    r = schedule_priority_preemptive(procs, cfg(3))
    # P3 waits 0-12: steps at waited 3, 6, 9, 12. P2 waited 0-2 then waits again from 12:
    # its 3rd unit of waiting is reached at t=13 (priority 2 -> 1).
    assert aging_steps(r) == [(3, "P3", 5, 4, 3), (6, "P3", 4, 3, 6), (9, "P3", 3, 2, 9),
                              (12, "P3", 2, 1, 12), (13, "P2", 2, 1, 3)]
    assert aging_steps(schedule_priority_preemptive(procs, cfg(0))) == []
    assert aging_steps(r, limit=2) is None  # too many to list


def test_aging_is_off_by_default():
    assert SchedulerConfig().aging_interval == 0
    r = schedule_priority_preemptive(PRIORITY_SET)
    assert r.algorithm_name == "Priority (Preemptive)"


def test_starvation_demo_sample_is_rescued_by_aging():
    from core.process import sample_processes
    procs = sample_processes("Starvation demo (8 processes)")
    # No aging: P1 (priority 5) runs 0-1, then the stream of priority 1/2 jobs keeps the
    # CPU busy until 15; P1 runs 15-20 -> waited 14.
    plain = schedule_priority_preemptive(procs, cfg(0))
    assert by_pid(plain)["P1"].waiting_time == 14
    # k=2: at t=7 P1 has waited 6 -> priority 2, ties with the arriving P5 and wins by
    # arrival; P5 ages to 1 at t=9 and preempts; at t=11 P1 has waited 8 -> priority 1 (top)
    # and runs 11-14 -> waited 8.
    aged = schedule_priority_preemptive(procs, cfg(2))
    assert [s for s in timeline(aged) if s[0] == "P1"] == [("P1", 0, 1), ("P1", 7, 9),
                                                           ("P1", 11, 14)]
    assert by_pid(aged)["P1"].waiting_time == 8

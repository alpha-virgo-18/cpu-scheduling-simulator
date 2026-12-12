"""Multilevel Feedback Queue tests with hand-traced queues (rules: algorithms/mlfq.py)."""
import pytest

from algorithms import schedule_fcfs, schedule_mlfq
from core.models import SchedulerConfig
from core.process import ValidationError, estimate_mlfq_slices, validate_config
from core.scheduler import run_algorithm
from tests.helpers import CLASSIC, P, assert_times, assert_valid, by_pid, timeline


def mlfq(processes, quanta=(2, 4, 0), boost=0, cost=0):
    return schedule_mlfq(processes, SchedulerConfig(
        mlfq_quanta=quanta, mlfq_boost=boost,
        context_switch_enabled=cost > 0, context_switch_cost=cost or 1))


def moves(result, reason):
    return [(e.time, e.pid, e.level) for e in result.trace if e.reason == reason]


def test_classic_workload_three_levels():
    # Q0 q=2, Q1 q=4, Q2 FCFS. Queues (Q0 | Q1 | Q2):
    # t=0 [P1]        P1 0-2 uses q0 -> Q1; P2, P3 arrived      [P2,P3 | P1]
    # t=2 P2 2-4 -> Q1; P4 arrived at 3                         [P3,P4 | P1,P2]
    # t=4 P3 4-6 -> Q1          t=6 P4 6-8 -> Q1                [ | P1,P2,P3,P4]
    # t=8 P1 8-11 done (3 left < q1)   t=11 P2 11-12 done
    # t=12 P3 12-16 uses q1 -> Q2      t=16 P4 16-20 done        t=20 P3 20-22 done
    r = mlfq(CLASSIC)
    assert timeline(r) == [
        ("P1", 0, 2), ("P2", 2, 4), ("P3", 4, 6), ("P4", 6, 8), ("P1", 8, 11),
        ("P2", 11, 12), ("P3", 12, 16), ("P4", 16, 20), ("P3", 20, 22)]
    assert_times(r,
                 completion={"P1": 11, "P2": 12, "P3": 22, "P4": 20},
                 waiting={"P1": 6, "P2": 8, "P3": 12, "P4": 11},
                 turnaround={"P1": 11, "P2": 11, "P3": 20, "P4": 17},
                 response={"P1": 0, "P2": 1, "P3": 2, "P4": 3})
    assert r.metrics.avg_waiting_time == pytest.approx(37 / 4)
    assert r.metrics.avg_response_time == pytest.approx(6 / 4)
    assert r.context_switches == 8
    assert moves(r, "demoted") == [(2, "P1", 1), (4, "P2", 1), (6, "P3", 1), (8, "P4", 1),
                                   (16, "P3", 2)]
    assert r.algorithm_key == "mlfq"
    assert_valid(r)


def test_short_jobs_finish_first_without_knowing_burst_times():
    # P1 0-2 (q0 used) -> Q1. Q0 = [P2, P3]: P2 2-4, P3 4-6 finish in Q0.
    # P1 6-10 uses q1 -> Q2, then 10-24 (FCFS). FCFS would make P2, P3 wait 19 and 20.
    r = mlfq([P("P1", 0, 20), P("P2", 1, 2), P("P3", 2, 2)])
    assert timeline(r) == [("P1", 0, 2), ("P2", 2, 4), ("P3", 4, 6), ("P1", 6, 24)]
    assert {pid: x.waiting_time for pid, x in by_pid(r).items()} == {"P1": 4, "P2": 1, "P3": 2}
    fcfs = schedule_fcfs([P("P1", 0, 20), P("P2", 1, 2), P("P3", 2, 2)])
    assert {pid: x.waiting_time for pid, x in by_pid(fcfs).items()} == {
        "P1": 0, "P2": 19, "P3": 20}


def test_preempted_process_keeps_its_level_and_unused_quantum():
    # P1 0-2 in Q0 -> Q1. In Q1 (q=4) it runs 2-5 and is preempted by P2's arrival after
    # using 3 of its 4 units; it waits at the FRONT of Q1. P2 5-7. P1 uses its last
    # Q1 unit 7-8 -> Q2, then 8-12. (Adjacent P1 blocks are drawn as one bar.)
    r = mlfq([P("P1", 0, 10), P("P2", 5, 2)])
    assert timeline(r) == [("P1", 0, 5), ("P2", 5, 7), ("P1", 7, 12)]
    assert moves(r, "demoted") == [(2, "P1", 1), (8, "P1", 2)]
    assert moves(r, "interrupted") == [(5, "P1", 1)]
    assert {pid: x.waiting_time for pid, x in by_pid(r).items()} == {"P1": 2, "P2": 0}
    assert r.context_switches == 2


def test_last_level_round_robin_when_its_quantum_is_set():
    # Q0 q=1, Q1 q=2 (round robin at the bottom).
    # P1 0-1 -> Q1, P2 1-2 -> Q1 [P1,P2]. P1 2-4 uses q1 -> tail of Q1 [P2,P1].
    # P2 4-6 done. P1 6-8 done.
    r = mlfq([P("P1", 0, 5), P("P2", 0, 3)], quanta=(1, 2))
    assert timeline(r) == [("P1", 0, 1), ("P2", 1, 2), ("P1", 2, 4), ("P2", 4, 6),
                           ("P1", 6, 8)]
    assert moves(r, "demoted") == [(1, "P1", 1), (2, "P2", 1), (4, "P1", 1)]


def test_priority_boost_lifts_a_starving_process():
    # Q0 q=2, Q1 FCFS. Short jobs keep arriving and each finishes inside Q0.
    procs = [P("P1", 0, 3), P("P2", 1, 2), P("P3", 3, 2), P("P4", 5, 2), P("P5", 7, 2)]
    # No boost: P1 0-2 -> Q1, then Q0 is never empty until t=10: P1 waits until 10-11.
    plain = mlfq(procs, quanta=(2, 0))
    assert timeline(plain) == [("P1", 0, 2), ("P2", 2, 4), ("P3", 4, 6), ("P4", 6, 8),
                               ("P5", 8, 10), ("P1", 10, 11)]
    assert by_pid(plain)["P1"].waiting_time == 8
    # Boost every 4: at t=4 P1 moves from Q1 to the tail of Q0 behind P3 (arrived at 3)
    # and runs 6-7. At t=8 P4 (already in Q0) is unaffected and keeps running 7-9.
    boosted = mlfq(procs, quanta=(2, 0), boost=4)
    assert timeline(boosted) == [("P1", 0, 2), ("P2", 2, 4), ("P3", 4, 6), ("P1", 6, 7),
                                 ("P4", 7, 9), ("P5", 9, 11)]
    assert_times(boosted,
                 completion={"P1": 7, "P2": 4, "P3": 6, "P4": 9, "P5": 11},
                 waiting={"P1": 4, "P2": 1, "P3": 1, "P4": 2, "P5": 2},
                 turnaround={"P1": 7, "P2": 3, "P3": 3, "P4": 4, "P5": 4},
                 response={"P1": 0, "P2": 1, "P3": 1, "P4": 2, "P5": 2})
    assert moves(boosted, "boosted") == [(4, "P1", 0)]
    assert boosted.metrics.max_waiting_time == 4 < plain.metrics.max_waiting_time
    assert_valid(boosted)


def test_boost_interrupts_a_lower_level_process_and_arrivals_go_first():
    # Q0 q=2, Q1 FCFS, boost every 5. P1 0-2 -> Q1; P2 2-4 done; P3 (arrived 4) 4-5 is
    # cut by the boost at 5 but stays first in Q0 (not moved: already in Q0), so it
    # continues 5-6. P1 (boosted to the tail of Q0) 6-8 uses its fresh q0 -> Q1;
    # P4 8-10 (boost at 10 lifts P1 behind P5); P5 10-12; P1 12-14.
    r = mlfq([P("P1", 0, 6), P("P2", 2, 2), P("P3", 4, 2), P("P4", 6, 2), P("P5", 8, 2)],
             quanta=(2, 0), boost=5)
    assert timeline(r) == [("P1", 0, 2), ("P2", 2, 4), ("P3", 4, 6), ("P1", 6, 8),
                           ("P4", 8, 10), ("P5", 10, 12), ("P1", 12, 14)]
    assert moves(r, "boosted") == [(5, "P1", 0), (10, "P1", 0)]
    assert {pid: x.waiting_time for pid, x in by_pid(r).items()} == {
        "P1": 8, "P2": 0, "P3": 0, "P4": 2, "P5": 2}


def test_switch_overhead_decision_is_rechecked_after_the_switch():
    # Cost 1. P1 0-5 (as in the preemption test), switch 5-6, P2 6-8, switch 8-9,
    # P1 9-10 (last Q1 unit) -> Q2, 10-14 without a switch (same process).
    r = mlfq([P("P1", 0, 10), P("P2", 5, 2)], cost=1)
    assert timeline(r) == [("P1", 0, 5), ("CS P1→P2", 5, 6), ("P2", 6, 8),
                           ("CS P2→P1", 8, 9), ("P1", 9, 14)]
    assert {pid: x.waiting_time for pid, x in by_pid(r).items()} == {"P1": 4, "P2": 1}
    assert r.context_switches == 2
    assert_valid(r)


def test_arrival_during_switch_preempts_the_process_being_loaded():
    # Q0 q=2, Q1 FCFS, cost 2. P1 0-2 -> Q1. P2 (Q0): switch 2-4, runs 4-6, done.
    # t=6: only P1 (Q1) is left, so the dispatcher loads it (switch 6-8). P3 arrives at 7
    # into Q0, so when the switch ends P3 wins: switch 8-10, P3 10-11. P1 is loaded again
    # (switch 11-13) and finishes 13-15.
    r = mlfq([P("P1", 0, 4), P("P2", 0, 2), P("P3", 7, 1)], quanta=(2, 0), cost=2)
    assert timeline(r) == [("P1", 0, 2), ("CS P1→P2", 2, 4), ("P2", 4, 6),
                           ("CS P2→P1", 6, 8), ("CS P1→P3", 8, 10), ("P3", 10, 11),
                           ("CS P3→P1", 11, 13), ("P1", 13, 15)]
    assert r.context_switches == 4
    assert {pid: x.waiting_time for pid, x in by_pid(r).items()} == {"P1": 11, "P2": 4,
                                                                      "P3": 3}
    assert_valid(r)


def test_huge_top_quantum_behaves_like_fcfs():
    assert timeline(mlfq(CLASSIC, quanta=(100, 0))) == timeline(schedule_fcfs(CLASSIC))


def test_identical_settings_give_identical_schedules():
    a, b = mlfq(CLASSIC, boost=7), mlfq(list(reversed(CLASSIC)), boost=7)
    assert timeline(a) == timeline(b)


def test_config_validation():
    with pytest.raises(ValidationError, match="between 2 and 4"):
        validate_config(SchedulerConfig(mlfq_quanta=(2,)))
    with pytest.raises(ValidationError, match="between 2 and 4"):
        validate_config(SchedulerConfig(mlfq_quanta=(1, 2, 3, 4, 5)))
    with pytest.raises(ValidationError, match="Q0 must be .* at least 1"):
        validate_config(SchedulerConfig(mlfq_quanta=(0, 4)))
    with pytest.raises(ValidationError, match="boost period"):
        validate_config(SchedulerConfig(mlfq_boost=-1))
    validate_config(SchedulerConfig(mlfq_quanta=(1, 0)))  # FCFS bottom level is allowed


def test_slice_estimate_and_limit():
    # Without boost a process passes each upper level once: P(0,10) with (2,4,FCFS) needs
    # at most 3 slices; plus 2 per process for completions/arrivals.
    assert estimate_mlfq_slices([P("P1", 0, 10)], SchedulerConfig(mlfq_quanta=(2, 4, 0))) == 5
    # Round-robin bottom q=1: 2 + 4 slices for the 4 units left after Q0.
    assert estimate_mlfq_slices([P("P1", 0, 6)], SchedulerConfig(mlfq_quanta=(2, 1))) == 7
    with pytest.raises(ValidationError, match="time slices"):
        run_algorithm("mlfq", [P("P1", 0, 50_000)], SchedulerConfig(mlfq_quanta=(1, 1)))
    # FCFS bottom keeps a huge burst cheap.
    assert_valid(run_algorithm("mlfq", [P("P1", 0, 50_000)],
                               SchedulerConfig(mlfq_quanta=(1, 0))))


def test_starvation_demo_sample_starves_without_boost():
    from core.process import sample_processes
    # P1 0-2 in Q0 -> Q1. Every later job (burst 2) finishes inside Q0 and the next one
    # arrives before Q0 empties, so P1 waits in Q1 until 16 and runs 16-20 -> waited 14.
    r = mlfq(sample_processes("Starvation demo (8 processes)"))
    assert timeline(r)[0] == ("P1", 0, 2) and timeline(r)[-1] == ("P1", 16, 20)
    assert by_pid(r)["P1"].waiting_time == 14

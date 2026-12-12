"""Playback of MLFQ queue levels and aged priorities (core/simulation.py)."""
from algorithms import schedule_mlfq, schedule_priority_preemptive
from core.models import SchedulerConfig
from core.simulation import SimulationPlayer
from tests.helpers import CLASSIC, P


def test_mlfq_levels_and_queues_follow_the_hand_trace():
    # See test_mlfq.test_classic_workload_three_levels.
    player = SimulationPlayer(schedule_mlfq(CLASSIC))
    snap = player.snapshot(5)  # P3 runs 4-6 in Q0; P4 waits in Q0; P1, P2 were demoted
    assert snap.running_pid == "P3"
    assert snap.level_queues == (("P4",), ("P1", "P2"), ())
    assert snap.levels == {"P1": 1, "P2": 1, "P3": 0, "P4": 0}
    assert snap.ready_queue == ("P4", "P1", "P2")  # highest level first
    snap = player.snapshot(16)  # P3 used its Q1 quantum at 16 -> Q2; P4 runs in Q1
    assert snap.running_pid == "P4" and snap.level_queues == ((), (), ("P3",))
    assert snap.levels == {"P3": 2, "P4": 1}


def test_mlfq_log_reports_demotions_and_boosts():
    procs = [P("P1", 0, 3), P("P2", 1, 2), P("P3", 3, 2), P("P4", 5, 2), P("P5", 7, 2)]
    result = schedule_mlfq(procs, SchedulerConfig(mlfq_quanta=(2, 0), mlfq_boost=4))
    messages = [(e.time, e.message) for e in SimulationPlayer(result).events
                if e.kind in ("demote", "boost")]
    assert messages == [
        (2, "P1 used its full Q0 quantum (2) → moved down to Q1"),
        (4, "Priority boost: P1 moved up to Q0 with a fresh quantum")]


def test_mlfq_preempted_process_waits_at_the_front_of_its_level():
    # test_mlfq: P1 is preempted in Q1 at t=5 by P2 and waits at the front of Q1.
    player = SimulationPlayer(schedule_mlfq([P("P1", 0, 10), P("P2", 5, 2)]))
    snap = player.snapshot(6)
    assert snap.running_pid == "P2" and snap.level_queues == ((), ("P1",), ())


def test_mlfq_with_switch_overhead_shows_the_process_being_loaded_on_the_cpu():
    result = schedule_mlfq([P("P1", 0, 10), P("P2", 5, 2)], SchedulerConfig(
        context_switch_enabled=True, context_switch_cost=1))
    snap = SimulationPlayer(result).snapshot(5)  # switch P1 -> P2 during 5-6
    assert snap.cpu_state == "context_switch" and snap.switch_to == "P2"
    assert snap.level_queues == ((), ("P1",), ())


def test_aged_priorities_in_the_state_and_queue_order():
    # test_aging: P3 ages 5→4→3→2→1 at t=3,6,9,12 and preempts P2 at 12; P2 ages to 1 at 13.
    procs = [P("P1", 0, 2, 1), P("P2", 0, 14, 2), P("P3", 0, 4, 5)]
    player = SimulationPlayer(schedule_priority_preemptive(procs, SchedulerConfig(
        aging_interval=3)))
    assert player.snapshot(5).priorities == {"P2": 2, "P3": 4}
    assert player.snapshot(12).priorities == {"P2": 2, "P3": 1}
    assert player.snapshot(13).priorities == {"P2": 1, "P3": 1}
    log = [(e.time, e.message) for e in player.events if e.kind == "aging"]
    assert log[0] == (3, "P3 aged: priority 5 → 4 (waited 3 units)")
    assert log[-1] == (13, "P2 aged: priority 2 → 1 (waited 3 units)")
    # The aging step is listed before the preemption it causes.
    at_12 = [e.kind for e in player.events if e.time == 12]
    assert at_12.index("aging") < at_12.index("preempt") < at_12.index("dispatch")


def test_priority_without_aging_shows_base_priorities():
    procs = [P("P1", 0, 3, 2), P("P2", 1, 2, 1)]
    snap = SimulationPlayer(schedule_priority_preemptive(procs)).snapshot(2)
    assert snap.priorities == {"P1": 2, "P2": 1}
    assert snap.levels == {} and snap.level_queues == ()

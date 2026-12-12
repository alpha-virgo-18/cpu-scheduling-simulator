"""Interactive playback model tests (state at time t, ready queue order, events)."""
from algorithms import schedule_fcfs, schedule_round_robin, schedule_srtf
from core.models import ProcessState, SchedulerConfig
from core.simulation import SimulationPlayer
from tests.helpers import CLASSIC, P

S = ProcessState


def test_fcfs_snapshot_states():
    player = SimulationPlayer(schedule_fcfs(CLASSIC))
    snap = player.snapshot(0)
    assert snap.running_pid == "P1"
    assert snap.states == {"P1": S.RUNNING, "P2": S.NEW, "P3": S.NEW, "P4": S.NEW}
    snap = player.snapshot(6)  # P2 running 5-8, P1 completed, P3/P4 waiting
    assert snap.running_pid == "P2"
    assert snap.completed == ("P1",)
    assert snap.ready_queue == ("P3", "P4")
    assert snap.remaining == {"P1": 0, "P2": 2, "P3": 8, "P4": 6}
    end = player.snapshot(22)
    assert end.finished and end.completed == ("P1", "P2", "P3", "P4")


def test_round_robin_ready_queue_order_matches_hand_trace():
    player = SimulationPlayer(schedule_round_robin(CLASSIC, SchedulerConfig(time_quantum=2)))
    # After P2 2-4 the queue was [P3, P1, P4, P2]; P3 is dispatched at 4.
    snap = player.snapshot(4)
    assert snap.running_pid == "P3"
    assert snap.ready_queue == ("P1", "P4", "P2")
    assert snap.remaining == {"P1": 3, "P2": 1, "P3": 8, "P4": 6}
    snap = player.snapshot(10)  # P2 runs 10-11, queue [P3, P1, P4]
    assert snap.running_pid == "P2"
    assert snap.ready_queue == ("P3", "P1", "P4")


def test_snapshot_head_of_queue_is_next_dispatched_in_rr():
    result = schedule_round_robin(CLASSIC, SchedulerConfig(time_quantum=2))
    player = SimulationPlayer(result)
    segs = result.segments
    for prev, nxt in zip(segs, segs[1:]):
        # Just before a slice ends, the head of the queue must be the next process
        # unless an arrival at the boundary jumps ahead (only when queue was empty).
        snap = player.snapshot(prev.end - 1)
        if snap.ready_queue:
            assert snap.ready_queue[0] == nxt.pid


def test_srtf_ready_queue_sorted_by_remaining():
    player = SimulationPlayer(schedule_srtf(CLASSIC))
    snap = player.snapshot(3)  # P2 running; P1 rem 4, P4 rem 6, P3 rem 8
    assert snap.running_pid == "P2"
    assert snap.ready_queue == ("P1", "P4", "P3")


def test_context_switch_snapshot():
    cfg = SchedulerConfig(context_switch_enabled=True, context_switch_cost=1)
    player = SimulationPlayer(schedule_fcfs([P("A", 0, 2), P("B", 0, 2)], cfg))
    snap = player.snapshot(2)  # CS 2-3
    assert snap.cpu_state == "context_switch"
    assert (snap.switch_from, snap.switch_to) == ("A", "B")
    assert snap.running_pid is None
    assert snap.states["B"] is S.READY and snap.ready_queue == ()


def test_idle_snapshot_and_new_state():
    player = SimulationPlayer(schedule_fcfs([P("A", 3, 1)]))
    snap = player.snapshot(1)
    assert snap.cpu_state == "idle"
    assert snap.not_arrived == ("A",)
    assert snap.states["A"] is S.NEW


def test_events_and_step_points():
    player = SimulationPlayer(schedule_fcfs(CLASSIC))
    assert player.step_points == [0, 1, 2, 3, 5, 8, 16, 22]
    assert player.next_event_time(3) == 5
    assert player.previous_event_time(5) == 3
    assert player.next_event_time(22) == 22
    kinds = [e.kind for e in player.events]
    assert kinds.count("arrival") == 4 and kinds.count("complete") == 4
    assert [e.message for e in player.events_until(0)] == ["P1 arrived (New → Ready)",
                                                           "P1 dispatched (Ready → Running)"]


def test_preempt_and_resume_events():
    player = SimulationPlayer(schedule_srtf(CLASSIC))
    messages = [e.message for e in player.events]
    assert "P1 preempted (Running → Ready)" in messages
    assert "P1 resumed (Ready → Running)" in messages


def test_backward_stepping_is_exact():
    player = SimulationPlayer(schedule_round_robin(CLASSIC, SchedulerConfig(time_quantum=3)))
    forward = [player.snapshot(t) for t in range(player.total_time + 1)]
    backward = [player.snapshot(t) for t in reversed(range(player.total_time + 1))]
    assert forward == list(reversed(backward))
    assert player.snapshot(-5) == forward[0] and player.snapshot(999) == forward[-1]

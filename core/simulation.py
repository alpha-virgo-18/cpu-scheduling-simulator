"""Interactive playback model (GUI-independent).

A ``SimulationPlayer`` turns a finished ScheduleResult into the system state at
any integer time ``t``. Because every snapshot is a pure function of the result
and ``t``, stepping backwards is always safe and exact.

Snapshot semantics: the state *during* the time unit [t, t+1).
State model: New (not yet arrived) -> Ready -> Running -> Completed.
A process waiting for the CPU is Ready, never "blocked".

MLFQ: the queue level of every process and the contents of each level come from the
result's queue record (``ScheduleResult.trace``). Priority scheduling: the effective
(aged) priority follows from the timeline and the aging rule in core/aging.py.
"""
from __future__ import annotations

import bisect
from dataclasses import dataclass, field

from core.aging import aged_rank, aging_steps, best_rank
from core.models import ProcessState, ScheduleResult, SegmentKind, natural_key

PRIORITY_ALGORITHMS = ("priority_np", "priority_p")


@dataclass(frozen=True)
class SimulationEvent:
    time: int
    kind: str  # arrival | dispatch | preempt | complete | switch | idle | demote | boost | aging
    pid: str | None
    message: str
    order: int = 0


# Same-instant events are listed in the order the scheduler handles them: aging (which may
# cause a preemption), the process that stops, arrivals, MLFQ moves, then the next dispatch.
ORDER_AGING, ORDER_STOP, ORDER_ARRIVAL, ORDER_QUEUE, ORDER_CPU, ORDER_DISPATCH = -1, 0, 1, 2, 4, 5


@dataclass(frozen=True)
class SimulationSnapshot:
    time: int
    total_time: int
    cpu_state: str  # running | idle | context_switch | finished
    running_pid: str | None
    switch_from: str | None
    switch_to: str | None
    ready_queue: tuple[str, ...]
    completed: tuple[str, ...]
    not_arrived: tuple[str, ...]
    states: dict[str, ProcessState] = field(default_factory=dict)
    remaining: dict[str, int] = field(default_factory=dict)
    executed: dict[str, int] = field(default_factory=dict)
    # MLFQ: queue level of each process in the system; ready processes per level (front first).
    levels: dict[str, int] = field(default_factory=dict)
    level_queues: tuple[tuple[str, ...], ...] = ()
    # Priority algorithms: the priority each process has at this moment (aged, if aging is on).
    priorities: dict[str, int] = field(default_factory=dict)

    @property
    def finished(self) -> bool:
        return self.cpu_state == "finished"


def build_events(result: ScheduleResult) -> list[SimulationEvent]:
    """Derive the state-transition log from the schedule."""
    events: list[SimulationEvent] = []
    completion = {r.pid: r.completion_time for r in result.process_results}
    started: set[str] = set()
    for p in result.processes:
        events.append(SimulationEvent(p.arrival_time, "arrival", p.pid,
                                      f"{p.pid} arrived (New → Ready)", ORDER_ARRIVAL))
    for seg in result.segments:
        if seg.kind is SegmentKind.PROCESS:
            verb = "resumed" if seg.pid in started else "dispatched"
            started.add(seg.pid)
            events.append(SimulationEvent(seg.start, "dispatch", seg.pid,
                                          f"{seg.pid} {verb} (Ready → Running)", ORDER_DISPATCH))
            if completion[seg.pid] == seg.end:
                events.append(SimulationEvent(seg.end, "complete", seg.pid,
                                              f"{seg.pid} completed (Running → Completed)",
                                              ORDER_STOP))
            else:
                events.append(SimulationEvent(seg.end, "preempt", seg.pid,
                                              f"{seg.pid} preempted (Running → Ready)",
                                              ORDER_STOP))
        elif seg.kind is SegmentKind.IDLE:
            events.append(SimulationEvent(seg.start, "idle", None,
                                          f"CPU idle until t={seg.end}", ORDER_CPU))
        else:
            events.append(SimulationEvent(
                seg.start, "switch", seg.to_pid,
                f"Context switch {seg.from_pid} → {seg.to_pid} ({seg.duration} unit overhead)",
                ORDER_CPU))
    events.extend(_mlfq_events(result))
    events.extend(_aging_events(result))
    events.sort(key=lambda e: (e.time, e.order, natural_key(e.pid or "")))
    return events


def _mlfq_events(result: ScheduleResult) -> list[SimulationEvent]:
    """Demotions and priority boosts from the MLFQ queue record."""
    if not result.trace:
        return []
    config = result.config
    events: list[SimulationEvent] = []
    level: dict[str, int] = {}
    boosted: dict[int, list[str]] = {}
    for e in result.trace:
        before = level.get(e.pid, 0)
        level[e.pid] = e.level
        if e.reason == "demoted":
            quantum = config.mlfq_quanta[before]
            where = (f"moved down to Q{e.level}" if e.level != before
                     else f"back to the tail of Q{e.level}")
            events.append(SimulationEvent(
                e.time, "demote", e.pid,
                f"{e.pid} used its full Q{before} quantum ({quantum}) → {where}", ORDER_QUEUE))
        elif e.reason == "boosted":
            boosted.setdefault(e.time, []).append(e.pid)
    for time, pids in boosted.items():
        events.append(SimulationEvent(
            time, "boost", None,
            f"Priority boost: {', '.join(pids)} moved up to Q0 with a fresh quantum",
            ORDER_QUEUE + 1))
    return events


def _aging_events(result: ScheduleResult) -> list[SimulationEvent]:
    if result.algorithm_key not in PRIORITY_ALGORITHMS:
        return []
    steps = aging_steps(result)
    if not steps:  # aging off, nothing aged, or too many steps to list (None)
        return []
    return [SimulationEvent(t, "aging", pid,
                            f"{pid} aged: priority {old} → {new} (waited {waited} units)",
                            ORDER_AGING)
            for t, pid, old, new, waited in steps]


class SimulationPlayer:
    def __init__(self, result: ScheduleResult):
        self.result = result
        self.total_time = result.total_time
        self.events = build_events(result)
        self._event_keys = [e.time for e in self.events]
        self._procs = {p.pid: p for p in result.processes}
        self._completion = {r.pid: r.completion_time for r in result.process_results}
        self._segments = list(result.segments)
        self._segment_starts = [s.start for s in self._segments]
        times = {0, self.total_time}
        times.update(s.start for s in self._segments)
        times.update(p.arrival_time for p in result.processes)
        self.step_points = sorted(t for t in times if 0 <= t <= self.total_time)
        self.is_mlfq = result.algorithm_key == "mlfq" and bool(result.trace)
        # Per process: queue placements in time order -> (times, [(level, order)]).
        self._placements: dict[str, tuple[list[int], list[tuple[int, int]]]] = {}
        for e in result.trace:
            times_, spots = self._placements.setdefault(e.pid, ([], []))
            times_.append(e.time)
            spots.append((e.level, e.order))
        self.shows_priority = result.algorithm_key in PRIORITY_ALGORITHMS
        self._best_rank = best_rank(result.processes, result.config) if result.processes else 0

    # ------------------------------------------------------------------ navigation
    def clamp(self, t: int) -> int:
        return max(0, min(int(t), self.total_time))

    def next_event_time(self, t: int) -> int:
        idx = bisect.bisect_right(self.step_points, t)
        return self.step_points[idx] if idx < len(self.step_points) else self.total_time

    def previous_event_time(self, t: int) -> int:
        idx = bisect.bisect_left(self.step_points, t)
        return self.step_points[idx - 1] if idx > 0 else 0

    def events_until(self, t: int) -> list[SimulationEvent]:
        return self.events[:bisect.bisect_right(self._event_keys, t)]

    def segment_at(self, t: int):
        if t >= self.total_time or not self._segments:
            return None
        idx = bisect.bisect_right(self._segment_starts, t) - 1
        return self._segments[idx] if idx >= 0 else None

    # ------------------------------------------------------------------ snapshot
    def snapshot(self, t: int) -> SimulationSnapshot:
        t = self.clamp(t)
        executed = {pid: 0 for pid in self._procs}
        last_run_end: dict[str, int] = {}
        for seg in self._segments:
            if seg.start >= t:
                break
            if seg.kind is SegmentKind.PROCESS:
                executed[seg.pid] += min(seg.end, t) - seg.start
                if seg.end <= t:
                    last_run_end[seg.pid] = seg.end
        remaining = {pid: p.burst_time - executed[pid] for pid, p in self._procs.items()}

        seg = self.segment_at(t)
        running = switch_from = switch_to = None
        if seg is None:
            cpu_state = "finished"
        elif seg.kind is SegmentKind.PROCESS:
            cpu_state, running = "running", seg.pid
        elif seg.kind is SegmentKind.IDLE:
            cpu_state = "idle"
        else:
            cpu_state, switch_from, switch_to = "context_switch", seg.from_pid, seg.to_pid

        states: dict[str, ProcessState] = {}
        for pid, p in self._procs.items():
            if p.arrival_time > t:
                states[pid] = ProcessState.NEW
            elif self._completion[pid] <= t:
                states[pid] = ProcessState.COMPLETED
            elif pid == running:
                states[pid] = ProcessState.RUNNING
            else:
                states[pid] = ProcessState.READY

        levels: dict[str, int] = {}
        spots: dict[str, tuple[int, int]] = {}
        if self.is_mlfq:
            for pid, st in states.items():
                if st in (ProcessState.READY, ProcessState.RUNNING) and pid in self._placements:
                    times_, places = self._placements[pid]
                    index = bisect.bisect_right(times_, t) - 1
                    if index >= 0:
                        spots[pid] = places[index]
                        levels[pid] = places[index][0]
        priorities: dict[str, int] = {}
        if self.shows_priority:
            config = self.result.config
            for pid, st in states.items():
                if st is not ProcessState.COMPLETED:
                    p = self._procs[pid]
                    waited = max(t - p.arrival_time - executed[pid], 0)
                    rank = aged_rank(config.priority_rank(p.priority), waited,
                                     config.aging_interval, self._best_rank)
                    priorities[pid] = config.priority_from_rank(rank)

        # A process being loaded by the dispatcher is shown on the CPU card, not in the queue.
        ready = [pid for pid, s in states.items() if s is ProcessState.READY and pid != switch_to]
        ready.sort(key=self._ready_order_key(t, remaining, last_run_end, spots, executed))
        level_queues: tuple[tuple[str, ...], ...] = ()
        if self.is_mlfq:
            per_level: list[list[str]] = [[] for _ in self.result.config.mlfq_quanta]
            for pid in ready:
                per_level[levels.get(pid, 0)].append(pid)
            level_queues = tuple(tuple(q) for q in per_level)
        completed = sorted((pid for pid, s in states.items() if s is ProcessState.COMPLETED),
                           key=lambda pid: (self._completion[pid], natural_key(pid)))
        not_arrived = sorted((pid for pid, s in states.items() if s is ProcessState.NEW),
                             key=lambda pid: (self._procs[pid].arrival_time, natural_key(pid)))
        return SimulationSnapshot(t, self.total_time, cpu_state, running, switch_from, switch_to,
                                  tuple(ready), tuple(completed), tuple(not_arrived),
                                  states, remaining, executed, levels, level_queues, priorities)

    def _ready_order_key(self, t: int, remaining: dict[str, int], last_run_end: dict[str, int],
                         spots: dict[str, tuple[int, int]], executed: dict[str, int]):
        """Order the ready set the way the algorithm's ready queue would hold it."""
        algo = self.result.algorithm_key
        config = self.result.config
        procs = self._procs
        if algo == "mlfq":
            # Highest level first, then queue position; without a queue record: arrival order.
            return lambda pid: (spots.get(pid, (0, 0)), procs[pid].arrival_time, natural_key(pid))
        if algo == "rr":
            def rr_key(pid: str):
                arrival = procs[pid].arrival_time
                requeue = last_run_end.get(pid, -1)
                if requeue > arrival:
                    return (requeue, 1, natural_key(pid))  # preempted: after same-time arrivals
                return (arrival, 0, natural_key(pid))
            return rr_key
        if algo == "sjf":
            return lambda pid: (procs[pid].burst_time, procs[pid].arrival_time, natural_key(pid))
        if algo == "srtf":
            return lambda pid: (remaining[pid], procs[pid].arrival_time, natural_key(pid))
        if algo in PRIORITY_ALGORITHMS:
            cap, k = self._best_rank, config.aging_interval

            def priority_key(pid: str):
                p = procs[pid]
                waited = t - p.arrival_time - executed[pid]
                return (aged_rank(config.priority_rank(p.priority), waited, k, cap),
                        p.arrival_time, natural_key(pid))
            return priority_key
        return lambda pid: (procs[pid].arrival_time, natural_key(pid))

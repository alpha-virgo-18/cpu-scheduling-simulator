"""Multilevel Feedback Queue (MLFQ) — preemptive, priorities change with behaviour.

Queue levels Q0 (highest priority) … Q(L-1), 2 <= L <= 4. Each level has a time quantum
(``SchedulerConfig.mlfq_quanta``); the last level may use 0 = FCFS (no time limit).

Rules (deterministic):
  1. A new process joins the tail of Q0 (same-time arrivals in natural PID order).
  2. The dispatcher always runs the head of the highest non-empty level.
  3. Allotment: a process may use q(level) time units at a level in total, counted
     across interruptions. When it has used them all it moves down to the tail of the
     next level with a fresh allotment (on the last level it goes to the tail of the
     same level: round robin). Short jobs therefore finish in the top levels and long,
     CPU-bound jobs sink — MLFQ approximates SJF without knowing burst times.
  4. A process running below Q0 is preempted as soon as a process enters a higher
     level (a new arrival or a priority boost). It keeps its level and the unused part
     of its allotment and goes back to the FRONT of its queue.
  5. Priority boost (``mlfq_boost`` = S > 0): at t = S, 2S, 3S, … every process below Q0
     moves to the tail of Q0 with a fresh allotment, Q1 first, then Q2, … (queue order
     kept). Processes already in Q0 are unaffected. This prevents starvation of long
     jobs when short jobs keep arriving.
  6. At the same instant: arrivals are queued first, then the process that just ran is
     put back (completed, moved down or re-queued), then the boost is applied.
  7. Switch overhead: the decision is taken when the switch starts. Arrivals and boosts
     during the switch take effect when it ends and may preempt the process just loaded.

Every queue placement is recorded as a QueueEvent (``ScheduleResult.trace``) so the
playback can show the contents of each level at any time.
"""
from __future__ import annotations

import itertools
from collections import deque
from typing import Sequence

from core.models import Process, QueueEvent, ScheduleResult, SchedulerConfig
from core.process import sort_by_arrival
from core.timeline import TimelineBuilder

KEY = "mlfq"
NAME = "Multilevel Feedback Queue (MLFQ)"


def schedule_mlfq(processes: Sequence[Process],
                  config: SchedulerConfig | None = None) -> ScheduleResult:
    config = config or SchedulerConfig()
    timeline = TimelineBuilder(processes, config, KEY, NAME)
    quanta = config.mlfq_quanta
    bottom = len(quanta) - 1
    boost = config.mlfq_boost
    pending = sort_by_arrival(processes)
    next_index = 0
    queues: list[deque[str]] = [deque() for _ in quanta]
    used: dict[str, int] = {}  # allotment used at the current level
    trace: list[QueueEvent] = []
    tail_positions = itertools.count(1)  # tail placements get growing keys ...
    front_positions = itertools.count(-1, -1)  # ... front placements shrinking ones
    next_boost = boost if boost > 0 else None
    finished = 0

    def place(pid: str, level: int, reason: str, time: int, front: bool = False) -> None:
        if front:
            queues[level].appendleft(pid)
            order = next(front_positions)
        else:
            queues[level].append(pid)
            order = next(tail_positions)
        trace.append(QueueEvent(time, pid, level, order, reason))

    def admit_arrivals() -> None:
        nonlocal next_index
        while next_index < len(pending) and pending[next_index].arrival_time <= timeline.time:
            proc = pending[next_index]
            next_index += 1
            used[proc.pid] = 0
            place(proc.pid, 0, "arrived", proc.arrival_time)

    def apply_due_boost() -> None:
        nonlocal next_boost
        if next_boost is None or next_boost > timeline.time:
            return
        next_boost = (timeline.time // boost + 1) * boost
        for level in range(1, len(queues)):
            while queues[level]:
                pid = queues[level].popleft()
                used[pid] = 0
                place(pid, 0, "boosted", timeline.time)

    while finished < len(pending):
        admit_arrivals()
        apply_due_boost()
        level = next((i for i, queue in enumerate(queues) if queue), None)
        if level is None:
            timeline.idle_until(pending[next_index].arrival_time)
            continue

        pid = queues[level].popleft()
        if timeline.dispatch(pid) and timeline.switch_cost > 0:
            # Time passed during the switch: re-take the decision with what is known now.
            place(pid, level, "requeued", timeline.time, front=True)
            continue

        quantum = quanta[level]
        run = timeline.remaining(pid)
        if quantum:
            run = min(run, quantum - used[pid])
        if level > 0 and next_index < len(pending):  # an arrival would enter a higher level
            run = min(run, pending[next_index].arrival_time - timeline.time)
        if next_boost is not None:
            run = min(run, next_boost - timeline.time)
        timeline.execute(pid, run)
        used[pid] += run

        admit_arrivals()  # same-instant arrivals are queued before the process is put back
        if timeline.remaining(pid) == 0:
            timeline.complete(pid)
            finished += 1
        elif quantum and used[pid] >= quantum:
            used[pid] = 0
            place(pid, min(level + 1, bottom), "demoted", timeline.time)
        else:
            place(pid, level, "interrupted", timeline.time, front=True)
    return timeline.build(trace=tuple(trace))

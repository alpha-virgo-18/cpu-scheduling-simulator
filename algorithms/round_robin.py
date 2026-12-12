"""Round Robin (RR) — preemptive, time-sliced.

The ready queue is FIFO. The process at the head runs for
min(time quantum, remaining time). If it is not finished it goes to the tail.

Queue ordering rules (deterministic):
  * Processes arriving at the same time are queued in natural PID order.
  * A process that arrives at the exact instant a quantum expires is queued
    BEFORE the preempted process (the common textbook convention).
  * If the ready queue is empty when a quantum expires, the same process keeps
    the CPU (no context switch).
  * With switch overhead, processes arriving during the switch join the tail of
    the queue behind the process that was just preempted.
"""
from __future__ import annotations

from collections import deque
from typing import Sequence

from core.models import Process, ScheduleResult, SchedulerConfig
from core.process import sort_by_arrival
from core.timeline import TimelineBuilder

KEY = "rr"
NAME = "Round Robin (RR)"


def schedule_round_robin(processes: Sequence[Process],
                         config: SchedulerConfig | None = None) -> ScheduleResult:
    config = config or SchedulerConfig()
    timeline = TimelineBuilder(processes, config, KEY, NAME)
    quantum = config.time_quantum
    pending = sort_by_arrival(processes)
    next_index = 0
    queue: deque[Process] = deque()
    finished = 0

    def admit_arrivals() -> None:
        nonlocal next_index
        while next_index < len(pending) and pending[next_index].arrival_time <= timeline.time:
            queue.append(pending[next_index])
            next_index += 1

    while finished < len(pending):
        admit_arrivals()
        if not queue:
            timeline.idle_until(pending[next_index].arrival_time)
            continue

        proc = queue.popleft()
        timeline.dispatch(proc.pid)  # may spend switch overhead
        admit_arrivals()  # arrivals during the switch go behind earlier entries

        slice_length = min(quantum, timeline.remaining(proc.pid))
        timeline.execute(proc.pid, slice_length)
        # Arrivals during the slice (including at its last instant) enter the queue
        # before the preempted process is put back.
        admit_arrivals()

        if timeline.remaining(proc.pid) == 0:
            timeline.complete(proc.pid)
            finished += 1
        else:
            queue.append(proc)
    return timeline.build()

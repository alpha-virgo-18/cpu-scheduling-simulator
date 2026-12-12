"""Shortest Job First (SJF) — non-preemptive.

Whenever the CPU becomes free, choose the *arrived* process with the smallest
burst time and run it to completion.
Tie-breaking: smallest burst -> earliest arrival -> natural process ID.
If no process has arrived, the CPU idles until the next arrival.
"""
from __future__ import annotations

from typing import Sequence

from core.models import Process, ScheduleResult, SchedulerConfig, natural_key
from core.process import sort_by_arrival
from core.timeline import TimelineBuilder

KEY = "sjf"
NAME = "Shortest Job First (SJF)"


def _sjf_key(proc: Process) -> tuple:
    return (proc.burst_time, proc.arrival_time, natural_key(proc.pid))


def schedule_sjf(processes: Sequence[Process],
                 config: SchedulerConfig | None = None) -> ScheduleResult:
    timeline = TimelineBuilder(processes, config or SchedulerConfig(), KEY, NAME)
    pending = sort_by_arrival(processes)  # not yet arrived, in arrival order
    ready: list[Process] = []
    next_index = 0

    while len(ready) + (len(pending) - next_index) > 0:
        # Admit every process that has arrived by the current time.
        while next_index < len(pending) and pending[next_index].arrival_time <= timeline.time:
            ready.append(pending[next_index])
            next_index += 1
        if not ready:
            timeline.idle_until(pending[next_index].arrival_time)
            continue
        chosen = min(ready, key=_sjf_key)
        ready.remove(chosen)
        # Decision is final (non-preemptive); overhead, if any, happens before it runs.
        timeline.dispatch(chosen.pid)
        timeline.execute(chosen.pid, chosen.burst_time)
        timeline.complete(chosen.pid)
    return timeline.build()

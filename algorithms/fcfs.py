"""First Come First Serve (FCFS) — non-preemptive.

Processes run to completion in order of arrival.
Tie-breaking: equal arrival times are ordered by natural process ID (P2 before P10).
If the next process has not arrived yet, the CPU is idle until it does.
"""
from __future__ import annotations

from typing import Sequence

from core.models import Process, ScheduleResult, SchedulerConfig
from core.process import sort_by_arrival
from core.timeline import TimelineBuilder

KEY = "fcfs"
NAME = "First Come First Serve (FCFS)"


def schedule_fcfs(processes: Sequence[Process],
                  config: SchedulerConfig | None = None) -> ScheduleResult:
    timeline = TimelineBuilder(processes, config or SchedulerConfig(), KEY, NAME)
    for proc in sort_by_arrival(processes):
        if timeline.time < proc.arrival_time:
            timeline.idle_until(proc.arrival_time)  # CPU idle gap
        timeline.dispatch(proc.pid)  # may insert context-switch overhead
        timeline.execute(proc.pid, proc.burst_time)  # runs to completion
        timeline.complete(proc.pid)
    return timeline.build()

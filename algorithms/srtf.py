"""Shortest Remaining Time First (SRTF) — preemptive SJF.

At every arrival and completion the scheduler picks the ready process with the
smallest *remaining* burst time. A newly arrived process preempts the running
one only if its remaining time is strictly smaller.
Tie-breaking among waiting processes: remaining time -> arrival time -> natural PID.
On an exact tie with the running process, the running process continues.

With context-switch overhead: the decision is taken when the switch starts.
Processes that arrive during the switch are checked as soon as it ends and may
preempt the newly loaded process before it executes (a second switch).
"""
from __future__ import annotations

from typing import Sequence

from core.models import Process, ScheduleResult, SchedulerConfig, natural_key
from core.process import sort_by_arrival
from core.timeline import TimelineBuilder

KEY = "srtf"
NAME = "Shortest Remaining Time First (SRTF)"


def schedule_srtf(processes: Sequence[Process],
                  config: SchedulerConfig | None = None) -> ScheduleResult:
    timeline = TimelineBuilder(processes, config or SchedulerConfig(), KEY, NAME)
    pending = sort_by_arrival(processes)
    next_index = 0
    ready: list[Process] = []
    running: Process | None = None
    finished = 0

    def key(proc: Process) -> tuple:
        return (timeline.remaining(proc.pid), proc.arrival_time, natural_key(proc.pid))

    while finished < len(pending):
        while next_index < len(pending) and pending[next_index].arrival_time <= timeline.time:
            ready.append(pending[next_index])
            next_index += 1

        if running is None and not ready:
            timeline.idle_until(pending[next_index].arrival_time)
            continue

        best = min(ready, key=key) if ready else None
        if running is None:
            running = best
            ready.remove(best)
        elif best is not None and timeline.remaining(best.pid) < timeline.remaining(running.pid):
            # Strictly shorter remaining time -> preempt the running process.
            ready.append(running)
            ready.remove(best)
            running = best

        switched = timeline.dispatch(running.pid)
        if switched and timeline.switch_cost > 0:
            continue  # time advanced during the switch: re-check new arrivals first

        # Run until the process finishes or the next arrival (a possible preemption point).
        run_for = timeline.remaining(running.pid)
        if next_index < len(pending):
            run_for = min(run_for, pending[next_index].arrival_time - timeline.time)
        timeline.execute(running.pid, run_for)
        if timeline.remaining(running.pid) == 0:
            timeline.complete(running.pid)
            finished += 1
            running = None
    return timeline.build()

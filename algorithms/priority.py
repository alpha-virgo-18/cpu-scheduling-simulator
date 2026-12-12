"""Priority Scheduling — non-preemptive and preemptive variants, optionally with aging.

``SchedulerConfig.priority_order`` decides whether a smaller or a larger number
means higher priority. Internally priorities are mapped to a *rank* where a
smaller rank is always more urgent.

Tie-breaking: priority rank -> earliest arrival -> natural process ID.
Preemptive variant: a process preempts the running one only if its (effective)
priority is strictly higher; on equal priority the running process continues.
With switch overhead, arrivals during a switch are checked when it ends (they may
preempt the newly loaded process before it executes).

Aging (``SchedulerConfig.aging_interval`` = k > 0, see core/aging.py): a process's
effective rank is its base rank minus one for every k units it has waited so far,
never better than the most urgent priority in the workload. The running process does
not age while it runs. In the preemptive variant a waiting process that ages to a
strictly higher priority than the running one preempts it at that instant.
"""
from __future__ import annotations

from typing import Sequence

from core.aging import aged_rank, best_rank
from core.models import Process, ScheduleResult, SchedulerConfig, natural_key
from core.process import sort_by_arrival
from core.timeline import TimelineBuilder

NP_KEY = "priority_np"
NP_NAME = "Priority (Non-preemptive)"
P_KEY = "priority_p"
P_NAME = "Priority (Preemptive)"


def _name(base: str, config: SchedulerConfig) -> str:
    return f"{base} with aging" if config.aging_enabled else base


def schedule_priority_non_preemptive(processes: Sequence[Process],
                                     config: SchedulerConfig | None = None) -> ScheduleResult:
    config = config or SchedulerConfig()
    timeline = TimelineBuilder(processes, config, NP_KEY, _name(NP_NAME, config))
    cap = best_rank(processes, config)
    k = config.aging_interval
    pending = sort_by_arrival(processes)
    next_index = 0
    ready: list[Process] = []
    finished = 0

    def key(proc: Process) -> tuple:
        waited = timeline.time - proc.arrival_time  # has not run yet (non-preemptive)
        return (aged_rank(config.priority_rank(proc.priority), waited, k, cap),
                proc.arrival_time, natural_key(proc.pid))

    while finished < len(pending):
        while next_index < len(pending) and pending[next_index].arrival_time <= timeline.time:
            ready.append(pending[next_index])
            next_index += 1
        if not ready:
            timeline.idle_until(pending[next_index].arrival_time)
            continue
        chosen = min(ready, key=key)
        ready.remove(chosen)
        timeline.dispatch(chosen.pid)
        timeline.execute(chosen.pid, chosen.burst_time)  # runs to completion
        timeline.complete(chosen.pid)
        finished += 1
    return timeline.build()


def schedule_priority_preemptive(processes: Sequence[Process],
                                 config: SchedulerConfig | None = None) -> ScheduleResult:
    config = config or SchedulerConfig()
    timeline = TimelineBuilder(processes, config, P_KEY, _name(P_NAME, config))
    cap = best_rank(processes, config)
    k = config.aging_interval
    pending = sort_by_arrival(processes)
    next_index = 0
    ready: list[Process] = []
    running: Process | None = None
    finished = 0

    def waited(proc: Process) -> int:
        executed = proc.burst_time - timeline.remaining(proc.pid)
        return timeline.time - proc.arrival_time - executed

    def rank(proc: Process) -> int:
        return aged_rank(config.priority_rank(proc.priority), waited(proc), k, cap)

    def key(proc: Process) -> tuple:
        return (rank(proc), proc.arrival_time, natural_key(proc.pid))

    def until_aging_preemption(running_rank: int) -> int | None:
        """Time units until a waiting process ages to a strictly higher priority."""
        if k <= 0 or running_rank <= cap:
            return None
        waits = []
        for proc in ready:
            steps = config.priority_rank(proc.priority) - running_rank + 1
            if steps >= 1:
                waits.append(steps * k - waited(proc))
        return min(waits) if waits else None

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
        elif best is not None and rank(best) < rank(running):
            # Strictly higher (effective) priority -> preempt.
            ready.append(running)
            ready.remove(best)
            running = best

        switched = timeline.dispatch(running.pid)
        if switched and timeline.switch_cost > 0:
            continue  # re-check arrivals (and aging) during the switch

        run_for = timeline.remaining(running.pid)
        if next_index < len(pending):
            run_for = min(run_for, pending[next_index].arrival_time - timeline.time)
        aging_due = until_aging_preemption(rank(running))
        if aging_due is not None:
            run_for = min(run_for, aging_due)
        timeline.execute(running.pid, run_for)
        if timeline.remaining(running.pid) == 0:
            timeline.complete(running.pid)
            finished += 1
            running = None
    return timeline.build()

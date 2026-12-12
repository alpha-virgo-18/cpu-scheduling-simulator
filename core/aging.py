"""Aging for priority scheduling (shared by the algorithms and the playback model).

Rule: a ready process's priority improves by one step for every ``k`` time units it has
waited (``k`` = ``SchedulerConfig.aging_interval``). Waiting time so far is

    W(t) = t - arrival - executed(t)

i.e. every moment the process is in the system but not executing, including dispatcher
overhead. W never decreases, so an aged priority is kept once reached. A priority never
becomes more urgent than the most urgent priority in the workload (the cap), so an aged
process can reach, but not pass, the top priority level.

All comparisons use the *rank* (smaller = more urgent) from ``SchedulerConfig.priority_rank``.
"""
from __future__ import annotations

from core.models import ScheduleResult, SchedulerConfig, SegmentKind

# The playback log lists individual aging steps only up to this many (the state table
# always shows the effective priority).
MAX_AGING_EVENTS = 2_000


def aged_rank(base_rank: int, waited: int, interval: int, best_rank: int) -> int:
    """Effective rank after waiting ``waited`` units (never better than ``best_rank``)."""
    if interval <= 0 or base_rank <= best_rank:
        return base_rank
    return max(base_rank - waited // interval, best_rank)


def best_rank(processes, config: SchedulerConfig) -> int:
    """Rank of the most urgent priority in the workload (the aging cap)."""
    return min(config.priority_rank(p.priority) for p in processes)


def aging_steps(result: ScheduleResult, limit: int = MAX_AGING_EVENTS
                ) -> list[tuple[int, str, int, int, int]] | None:
    """Every moment a process's effective priority improved, from the finished schedule.

    Returns ``(time, pid, old_priority, new_priority, waited)`` tuples sorted by time, an
    empty list when aging is off, or None if there are more than ``limit`` steps.
    """
    config = result.config
    k = config.aging_interval
    if k <= 0 or not result.processes:
        return []
    cap = best_rank(result.processes, config)
    completion = {r.pid: r.completion_time for r in result.process_results}
    runs: dict[str, list[tuple[int, int]]] = {p.pid: [] for p in result.processes}
    for seg in result.segments:
        if seg.kind is SegmentKind.PROCESS:
            runs[seg.pid].append((seg.start, seg.end))
    steps: list[tuple[int, str, int, int, int]] = []
    for p in result.processes:
        base = config.priority_rank(p.priority)
        if base <= cap:
            continue
        levels_needed = base - cap  # improvements until the cap is reached
        # Waiting intervals: time in the system minus the time spent running.
        waits, cursor = [], p.arrival_time
        for start, end in runs[p.pid]:
            if start > cursor:
                waits.append((cursor, start))
            cursor = max(cursor, end)
        if completion[p.pid] > cursor:
            waits.append((cursor, completion[p.pid]))
        waited, step = 0, 1
        for start, end in waits:
            while step <= levels_needed:
                due = step * k - waited  # waiting time still needed for this step
                if start + due > end or start + due >= completion[p.pid]:
                    break
                time = start + due
                steps.append((time, p.pid, config.priority_from_rank(base - step + 1),
                              config.priority_from_rank(base - step), step * k))
                if len(steps) > limit:
                    return None
                step += 1
            waited += end - start
    steps.sort(key=lambda s: s[0])
    return steps

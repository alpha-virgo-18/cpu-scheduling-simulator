"""Independent, deliberately naive tick-by-tick reference schedulers.

They share no code with the real algorithms: each simulates one time unit at a
time and returns the PID running in every unit (None = idle). Used only to
cross-check the event-driven implementations on random workloads
(without context-switch overhead).
"""
from __future__ import annotations

from collections import deque

from core.models import PriorityOrder, Process, natural_key


def _rank(p: Process, order: PriorityOrder) -> int:
    return p.priority if order is PriorityOrder.LOWER_IS_HIGHER else -p.priority


def reference_ticks(algo: str, procs: list[Process], quantum: int = 2,
                    order: PriorityOrder = PriorityOrder.LOWER_IS_HIGHER,
                    aging: int = 0) -> list[str | None]:
    if algo == "mlfq":
        raise ValueError("use reference_mlfq")
    remaining = {p.pid: p.burst_time for p in procs}
    executed = {p.pid: 0 for p in procs}
    top = min(_rank(p, order) for p in procs)

    def prio(p: Process, t: int) -> int:
        """Rank after aging: one step per ``aging`` units waited, never past the top rank."""
        rank = _rank(p, order)
        if not aging or rank <= top:
            return rank
        waited = t - p.arrival_time - executed[p.pid]
        return max(rank - waited // aging, top)

    ticks: list[str | None] = []
    current: Process | None = None
    used = 0
    queue: deque[Process] = deque()
    t = 0
    while any(remaining.values()):
        arrived = [p for p in procs if p.arrival_time <= t and remaining[p.pid] > 0]
        if current is not None and remaining[current.pid] == 0:
            current = None
        if algo == "rr":
            for p in sorted((p for p in procs if p.arrival_time == t), key=lambda p: natural_key(p.pid)):
                queue.append(p)  # arrivals first ...
            if current is not None and used == quantum:
                queue.append(current)  # ... then the preempted process
                current = None
            if current is None and queue:
                current, used = queue.popleft(), 0
        elif algo in ("fcfs", "sjf", "priority_np"):
            if current is None and arrived:
                key = {"fcfs": lambda p: (p.arrival_time, natural_key(p.pid)),
                       "sjf": lambda p: (p.burst_time, p.arrival_time, natural_key(p.pid)),
                       "priority_np": lambda p: (prio(p, t), p.arrival_time,
                                                 natural_key(p.pid))}[algo]
                current = min(arrived, key=key)
        elif algo in ("srtf", "priority_p"):
            if arrived:
                if algo == "srtf":
                    primary = lambda p: remaining[p.pid]  # noqa: E731
                else:
                    primary = lambda p: prio(p, t)  # noqa: E731
                best = min(arrived, key=lambda p: (primary(p), p.arrival_time, natural_key(p.pid)))
                if current is None or primary(best) < primary(current):
                    current = best
        else:
            raise ValueError(algo)
        if current is not None:
            ticks.append(current.pid)
            remaining[current.pid] -= 1
            executed[current.pid] += 1
            used += 1
        else:
            ticks.append(None)
        t += 1
    return ticks


def reference_mlfq(procs: list[Process], quanta: tuple[int, ...],
                   boost: int = 0) -> list[str | None]:
    """Tick-by-tick MLFQ with the rules documented in algorithms/mlfq.py."""
    remaining = {p.pid: p.burst_time for p in procs}
    queues: list[deque[str]] = [deque() for _ in quanta]
    level: dict[str, int] = {}
    used: dict[str, int] = {}
    bottom = len(quanta) - 1
    current: str | None = None
    ticks: list[str | None] = []
    t = 0
    while any(remaining.values()):
        # 1. arrivals join the tail of Q0
        for p in sorted((p for p in procs if p.arrival_time == t), key=lambda p: natural_key(p.pid)):
            queues[0].append(p.pid)
            level[p.pid], used[p.pid] = 0, 0
        # 2. the process that ran during the last tick
        if current is not None:
            q = quanta[level[current]]
            if remaining[current] == 0:
                current = None
            elif q and used[current] == q:  # allotment used up: move down
                level[current] = min(level[current] + 1, bottom)
                used[current] = 0
                queues[level[current]].append(current)
                current = None
            elif any(queues[higher] for higher in range(level[current])):  # preempted
                queues[level[current]].appendleft(current)
                current = None
        # 3. priority boost
        if boost and t > 0 and t % boost == 0:
            if current is not None and level[current] > 0:
                queues[level[current]].appendleft(current)
                current = None
            for lower in range(1, len(quanta)):
                while queues[lower]:
                    pid = queues[lower].popleft()
                    level[pid], used[pid] = 0, 0
                    queues[0].append(pid)
        # 4. dispatch
        if current is None:
            current = next((queue.popleft() for queue in queues if queue), None)
        if current is not None:
            ticks.append(current)
            remaining[current] -= 1
            used[current] += 1
        else:
            ticks.append(None)
        t += 1
    return ticks

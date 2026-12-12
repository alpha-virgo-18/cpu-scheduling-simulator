"""Round Robin quantum sweep: how the choice of time quantum changes the results.

Runs Round Robin on one workload for quantum = 1 … N (N = the longest burst, from which
on every process finishes within one quantum and RR behaves exactly like FCFS) and
records the averages and the number of context switches for each quantum.

Two guides are reported:
  * the knee of the context-switch curve: the quantum where the curve lies furthest
    below the straight line joining its first and last points. Past the knee a larger
    quantum removes few further switches but keeps pushing response time up.
  * the textbook rule of thumb: about 80 % of CPU bursts should be shorter than the
    quantum (Silberschatz), i.e. the 80th percentile of the burst times.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace
from typing import Sequence

from core.models import Process, SchedulerConfig
from core.process import (MAX_TIME_SLICES, ValidationError, count_time_slices,
                          validate_config, validate_processes)
from core.scheduler import run_algorithm

MAX_SWEEP_POINTS = 40


@dataclass(frozen=True)
class SweepPoint:
    quantum: int
    avg_waiting_time: float
    avg_turnaround_time: float
    avg_response_time: float
    context_switches: int
    overhead_time: int
    total_time: int


@dataclass(frozen=True)
class QuantumSweep:
    points: tuple[SweepPoint, ...]
    knee: int | None  # quantum at the knee of the context-switch curve (None = no bend)
    rule_of_thumb: int  # smallest quantum that at least 80 % of bursts fit into
    fcfs_from: int  # from this quantum on RR equals FCFS (the longest burst)
    smallest_allowed: int  # quanta below this exceed the time-slice limit (1 = none skipped)

    def point(self, quantum: int) -> SweepPoint | None:
        return next((p for p in self.points if p.quantum == quantum), None)


def smallest_allowed_quantum(processes: Sequence[Process]) -> int:
    """Smallest quantum whose Round Robin run stays within the time-slice limit."""
    low, high = 1, max(p.burst_time for p in processes)
    while low < high:
        mid = (low + high) // 2
        if count_time_slices(processes, mid) <= MAX_TIME_SLICES:
            high = mid
        else:
            low = mid + 1
    return low


def sweep_quanta(low: int, high: int, max_points: int = MAX_SWEEP_POINTS) -> list[int]:
    """Quanta to try: every value when the range is small, otherwise evenly spread on a
    logarithmic scale (dense where the curves change fastest), always including both ends."""
    if high - low + 1 <= max_points:
        return list(range(low, high + 1))
    ratio = high / low
    values = {low, high}
    for i in range(1, max_points - 1):
        values.add(round(low * ratio ** (i / (max_points - 1))))
    return sorted(v for v in values if low <= v <= high)


def rule_of_thumb_quantum(bursts: Sequence[int], share: float = 0.8) -> int:
    """Smallest quantum that at least ``share`` of the bursts are no longer than."""
    ordered = sorted(bursts)
    needed = math.ceil(share * len(ordered) - 1e-9)
    return ordered[max(needed, 1) - 1]


def find_knee(xs: Sequence[int], ys: Sequence[float]) -> int | None:
    """x of the point furthest below the chord from the first to the last point.

    Both axes are scaled to 0..1 first so the result does not depend on units. Returns
    None when there are fewer than three points or the curve does not drop. Ties go to
    the smallest x.
    """
    if len(xs) < 3:
        return None
    x0, x1 = xs[0], xs[-1]
    y_hi, y_lo = max(ys), min(ys)
    if x1 == x0 or y_hi == y_lo or ys[0] <= ys[-1]:
        return None
    best_x, best_gap = None, 0.0
    for x, y in zip(xs, ys):
        xn = (x - x0) / (x1 - x0)
        yn = (y - y_lo) / (y_hi - y_lo)
        gap = (1 - xn) - yn  # chord from (0, 1) to (1, 0) minus the curve
        if gap > best_gap + 1e-12:
            best_x, best_gap = x, gap
    return best_x


def quantum_sweep(processes: Sequence[Process], config: SchedulerConfig | None = None,
                  max_points: int = MAX_SWEEP_POINTS) -> QuantumSweep:
    """Run Round Robin for a range of quanta with the other settings unchanged."""
    config = config or SchedulerConfig()
    validate_processes(processes)
    validate_config(config)
    longest = max(p.burst_time for p in processes)
    low = smallest_allowed_quantum(processes)
    if low > longest:  # cannot happen: one slice per process always fits
        raise ValidationError("The workload is too large for a quantum sweep.")
    points = []
    for q in sweep_quanta(low, longest, max_points):
        m = run_algorithm("rr", processes, replace(config, time_quantum=q)).metrics
        points.append(SweepPoint(q, m.avg_waiting_time, m.avg_turnaround_time,
                                 m.avg_response_time, m.context_switches, m.overhead_time,
                                 m.total_time))
    knee = find_knee([p.quantum for p in points], [p.context_switches for p in points])
    return QuantumSweep(tuple(points), knee,
                        rule_of_thumb_quantum([p.burst_time for p in processes]),
                        longest, low)

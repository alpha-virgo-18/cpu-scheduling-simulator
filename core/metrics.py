"""Performance metric calculations.

Formulas (all times in simulation time units):
    Turnaround Time (TAT)  = Completion Time - Arrival Time
    Waiting Time (WT)      = TAT - Burst Time
    Response Time (RT)     = First CPU Start Time - Arrival Time
    Average X              = sum(X) / number of processes
    Total Time (makespan)  = end of the last segment = last completion time (timeline starts at 0)
    Busy Time              = time spent executing processes (sum of bursts)
    Overhead Time          = time spent in context switches (dispatcher overhead)
    Idle Time              = Total Time - Busy Time - Overhead Time
    CPU Utilization (%)    = Busy Time / Total Time x 100
    Throughput             = completed processes / Total Time   (processes per time unit)

Fairness and starvation (averages hide the processes that suffer most):
    Max Waiting Time       = largest WT of any process
    Waiting-time Std Dev   = population standard deviation of WT (0 = everyone waited equally)
    Normalized TAT         = TAT / BT per process (1 = never waited; 3 = stayed 3x its burst)
    Jain's Fairness Index  = (sum x)^2 / (n * sum x^2) with x = BT / TAT for each process;
                             1 = every process was slowed down equally, 1/n = maximally unfair
    Starving process       = waiting time above a threshold (see ``starvation_threshold``)

Context-switch overhead is *not* useful work: it lowers CPU utilization and
throughput and increases waiting/turnaround time of the processes that wait for it.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from typing import Iterable, Sequence

from core.models import ExecutionSegment, ProcessResult, SegmentKind


@dataclass(frozen=True)
class Metrics:
    process_count: int
    avg_waiting_time: float
    avg_turnaround_time: float
    avg_response_time: float
    cpu_utilization: float  # percent, 0..100
    throughput: float  # processes per time unit
    total_time: int
    busy_time: int
    idle_time: int
    overhead_time: int
    context_switches: int
    max_waiting_time: int = 0
    waiting_time_stdev: float = 0.0
    avg_normalized_turnaround: float = 0.0
    max_normalized_turnaround: float = 0.0
    jain_fairness: float = 0.0

    def as_dict(self) -> dict:
        return asdict(self)


# Metric metadata used by tables, charts and the "best algorithm" highlighter.
# (attribute, label, unit, lower_is_better)
METRIC_DEFINITIONS: list[tuple[str, str, str, bool]] = [
    ("avg_waiting_time", "Avg Waiting Time", "time units", True),
    ("avg_turnaround_time", "Avg Turnaround Time", "time units", True),
    ("avg_response_time", "Avg Response Time", "time units", True),
    ("cpu_utilization", "CPU Utilization", "%", False),
    ("throughput", "Throughput", "proc/unit", False),
    ("context_switches", "Context Switches", "count", True),
]

# Fairness and starvation measures (Battle, Analysis, reports).
FAIRNESS_DEFINITIONS: list[tuple[str, str, str, bool]] = [
    ("max_waiting_time", "Max Waiting Time", "time units", True),
    ("waiting_time_stdev", "Waiting Time Std Dev", "time units", True),
    ("avg_normalized_turnaround", "Avg Normalized TAT", "× burst", True),
    ("jain_fairness", "Jain's Fairness Index", "0–1", False),
]


def average(values: Sequence[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def compute_metrics(process_results: Sequence[ProcessResult],
                    segments: Sequence[ExecutionSegment],
                    context_switches: int) -> Metrics:
    n = len(process_results)
    total_time = segments[-1].end if segments else 0
    busy = sum(s.duration for s in segments if s.kind is SegmentKind.PROCESS)
    overhead = sum(s.duration for s in segments if s.kind is SegmentKind.CONTEXT_SWITCH)
    idle = sum(s.duration for s in segments if s.kind is SegmentKind.IDLE)
    waits = [r.waiting_time for r in process_results]
    normalized = [r.normalized_turnaround for r in process_results]
    return Metrics(
        process_count=n,
        avg_waiting_time=average([r.waiting_time for r in process_results]),
        avg_turnaround_time=average([r.turnaround_time for r in process_results]),
        avg_response_time=average([r.response_time for r in process_results]),
        cpu_utilization=(busy / total_time * 100.0) if total_time else 0.0,
        throughput=(n / total_time) if total_time else 0.0,
        total_time=total_time,
        busy_time=busy,
        idle_time=idle,
        overhead_time=overhead,
        context_switches=context_switches,
        max_waiting_time=max(waits, default=0),
        waiting_time_stdev=std_dev(waits),
        avg_normalized_turnaround=average(normalized),
        max_normalized_turnaround=max(normalized, default=0.0),
        jain_fairness=jain_index([r.burst_time / r.turnaround_time for r in process_results]),
    )


def std_dev(values: Sequence[float]) -> float:
    """Population standard deviation (0 for fewer than two values)."""
    if len(values) < 2:
        return 0.0
    mean = average(values)
    return math.sqrt(sum((v - mean) ** 2 for v in values) / len(values))


def jain_index(values: Sequence[float]) -> float:
    """Jain's fairness index (sum x)^2 / (n * sum x^2): 1 = equal shares, 1/n = one gets all."""
    squares = sum(v * v for v in values)
    if not values or squares == 0:
        return 0.0
    return sum(values) ** 2 / (len(values) * squares)


def starvation_threshold(waiting_times: Iterable[int], setting: int = 0) -> float:
    """Waiting time above which a process counts as starving.

    ``setting`` > 0 is a fixed threshold in time units. 0 means automatic: twice the
    average waiting time of the processes considered (pass the waiting times of every
    run being compared, so all of them are judged by the same yardstick).
    """
    if setting > 0:
        return float(setting)
    waits = list(waiting_times)
    return 2 * average(waits)


def starving_processes(process_results, threshold: float) -> list[str]:
    """PIDs whose waiting time is above ``threshold`` (input order)."""
    return [r.pid for r in process_results if r.waiting_time > threshold and r.waiting_time > 0]


def best_values(metric_rows: dict[str, Metrics],
                definitions: Sequence[tuple[str, str, str, bool]] = ()
                ) -> dict[str, set[str]]:
    """For each metric, return the set of keys that achieve the best value (ties included).

    ``definitions`` defaults to the performance metrics plus the fairness measures.
    """
    winners: dict[str, set[str]] = {}
    if not metric_rows:
        return winners
    for attr, _label, _unit, lower_better in definitions or (METRIC_DEFINITIONS
                                                             + FAIRNESS_DEFINITIONS):
        values = {key: round(getattr(m, attr), 9) for key, m in metric_rows.items()}
        target = min(values.values()) if lower_better else max(values.values())
        winners[attr] = {key for key, value in values.items() if value == target}
    return winners


def format_metric(attr: str, value: float) -> str:
    if attr == "cpu_utilization":
        return f"{value:.2f}%"
    if attr == "throughput":
        return f"{value:.4f}"
    if attr in ("context_switches", "total_time", "busy_time", "idle_time",
                "overhead_time", "process_count", "max_waiting_time"):
        return f"{int(value)}"
    if attr == "jain_fairness":
        return f"{value:.3f}"
    return f"{value:.2f}"

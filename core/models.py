"""Data models shared by the scheduling engine, GUI, database and report exporter.

Input data (``Process``) is kept separate from computed results (``ProcessResult``)
so a workload can be re-scheduled by any algorithm without being mutated.
All times are integer time units; the timeline always starts at t = 0.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from enum import Enum
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # pragma: no cover - import only for type checkers
    from core.metrics import Metrics


class SegmentKind(str, Enum):
    """What the CPU is doing during an execution segment."""

    PROCESS = "process"
    IDLE = "idle"
    CONTEXT_SWITCH = "context_switch"


class PriorityOrder(str, Enum):
    """How priority numbers are interpreted."""

    LOWER_IS_HIGHER = "lower_is_higher"  # 1 is more urgent than 5 (most textbooks)
    HIGHER_IS_HIGHER = "higher_is_higher"  # 5 is more urgent than 1

    @property
    def label(self) -> str:
        if self is PriorityOrder.LOWER_IS_HIGHER:
            return "Smaller number = higher priority"
        return "Larger number = higher priority"


class ProcessState(str, Enum):
    """Process states shown during interactive playback.

    Waiting for the CPU is *not* a separate state: such a process is READY.
    """

    NEW = "New"
    READY = "Ready"
    RUNNING = "Running"
    COMPLETED = "Completed"


_NATURAL_SPLIT = re.compile(r"(\d+)")


@lru_cache(maxsize=4096)  # schedulers call this in every comparison
def natural_key(pid: str) -> tuple:
    """Sort key giving natural order for process IDs (P2 before P10).

    Each chunk is tagged with its type so integers and strings are never compared.
    The raw PID is appended as a final, fully deterministic tie-breaker.
    """
    parts = []
    for chunk in _NATURAL_SPLIT.split(pid):
        if not chunk:
            continue
        if chunk.isdigit():
            parts.append((0, int(chunk)))
        else:
            parts.append((1, chunk.lower()))
    return (tuple(parts), pid)


@dataclass(frozen=True)
class Process:
    """A process in the workload (input data only)."""

    pid: str
    arrival_time: int
    burst_time: int
    priority: int = 0
    name: str = ""

    @property
    def display_name(self) -> str:
        return self.name or self.pid


@dataclass(frozen=True)
class ExecutionSegment:
    """A half-open interval [start, end) of CPU activity on the timeline."""

    kind: SegmentKind
    start: int
    end: int
    pid: str | None = None  # set for PROCESS segments
    from_pid: str | None = None  # set for CONTEXT_SWITCH segments
    to_pid: str | None = None  # set for CONTEXT_SWITCH segments

    @property
    def duration(self) -> int:
        return self.end - self.start

    @property
    def label(self) -> str:
        if self.kind is SegmentKind.PROCESS:
            return self.pid or "?"
        if self.kind is SegmentKind.IDLE:
            return "Idle"
        return f"CS {self.from_pid}→{self.to_pid}"


@dataclass(frozen=True)
class SchedulerConfig:
    """Simulation parameters shared by every algorithm.

    ``context_switch_cost`` is a *simulation parameter* (time units of dispatcher
    overhead); it does not measure the real Windows scheduler.

    MLFQ: ``mlfq_quanta`` holds one time quantum per queue level, Q0 (highest) first.
    A quantum of 0 is allowed on the last level only and means FCFS (no time limit).
    ``mlfq_boost`` is the priority-boost period (0 = no boost).

    Aging (priority algorithms): a ready process's priority improves by one step for
    every ``aging_interval`` time units it has waited (0 = no aging).
    """

    time_quantum: int = 2
    context_switch_enabled: bool = False
    context_switch_cost: int = 1
    priority_order: PriorityOrder = PriorityOrder.LOWER_IS_HIGHER
    mlfq_quanta: tuple[int, ...] = (2, 4, 0)
    mlfq_boost: int = 0
    aging_interval: int = 0

    @property
    def effective_switch_cost(self) -> int:
        return self.context_switch_cost if self.context_switch_enabled else 0

    @property
    def aging_enabled(self) -> bool:
        return self.aging_interval > 0

    def priority_rank(self, priority: int) -> int:
        """Map a priority number to a rank where *smaller* always means more urgent."""
        if self.priority_order is PriorityOrder.LOWER_IS_HIGHER:
            return priority
        return -priority

    def priority_from_rank(self, rank: int) -> int:
        """Inverse of ``priority_rank``: the priority number shown to the user."""
        return rank if self.priority_order is PriorityOrder.LOWER_IS_HIGHER else -rank

    def mlfq_level_label(self, level: int) -> str:
        """"Q1 · q=4" or "Q2 · FCFS"."""
        quantum = self.mlfq_quanta[level]
        return f"Q{level} · " + (f"q={quantum}" if quantum else "FCFS")

    def mlfq_text(self) -> str:
        """Short description of the MLFQ settings, e.g. "Q0 q=2, Q1 q=4, Q2 FCFS, boost 20"."""
        levels = ", ".join(f"Q{i} " + (f"q={q}" if q else "FCFS")
                           for i, q in enumerate(self.mlfq_quanta))
        boost = f"boost every {self.mlfq_boost}" if self.mlfq_boost else "no boost"
        return f"{levels}; {boost}"

    def aging_rule(self) -> str:
        """"+1 priority every 3 units waited" (empty when aging is off)."""
        if not self.aging_enabled:
            return ""
        unit = "unit" if self.aging_interval == 1 else "units"
        return f"+1 priority every {self.aging_interval} {unit} waited"

    def aging_text(self) -> str:
        return f"aging {self.aging_rule()}" if self.aging_enabled else "no aging"


@dataclass(frozen=True)
class ProcessResult:
    """Per-process outcome of a simulation. Derived times follow the formulas exactly."""

    pid: str
    name: str
    arrival_time: int
    burst_time: int
    priority: int
    first_start_time: int
    completion_time: int

    @property
    def turnaround_time(self) -> int:
        """TAT = Completion Time - Arrival Time."""
        return self.completion_time - self.arrival_time

    @property
    def waiting_time(self) -> int:
        """WT = Turnaround Time - Burst Time."""
        return self.turnaround_time - self.burst_time

    @property
    def response_time(self) -> int:
        """RT = First CPU Start Time - Arrival Time."""
        return self.first_start_time - self.arrival_time

    @property
    def normalized_turnaround(self) -> float:
        """TAT / BT: how many times longer than its own burst the process stayed (1 = never waited)."""
        return self.turnaround_time / self.burst_time


@dataclass(frozen=True)
class QueueEvent:
    """MLFQ bookkeeping: at ``time`` process ``pid`` was placed in queue level ``level``.

    ``order`` positions it inside the level (smaller = nearer the front), so the queue
    contents at any time can be rebuilt for playback. ``reason`` is one of
    arrived | demoted | boosted | interrupted | requeued.
    """

    time: int
    pid: str
    level: int
    order: int
    reason: str


@dataclass(frozen=True)
class ScheduleResult:
    """Uniform output produced by every scheduling algorithm."""

    algorithm_key: str
    algorithm_name: str
    processes: tuple[Process, ...]
    config: SchedulerConfig
    segments: tuple[ExecutionSegment, ...]
    process_results: tuple[ProcessResult, ...]
    context_switches: int
    metrics: "Metrics"
    # MLFQ only: every queue placement in the order it happened (empty for other algorithms).
    trace: tuple[QueueEvent, ...] = ()

    @property
    def total_time(self) -> int:
        return self.segments[-1].end if self.segments else 0

    def result_for(self, pid: str) -> ProcessResult:
        for result in self.process_results:
            if result.pid == pid:
                return result
        raise KeyError(pid)

    def process_segments(self) -> list[ExecutionSegment]:
        return [s for s in self.segments if s.kind is SegmentKind.PROCESS]

    def idle_intervals(self) -> list[tuple[int, int]]:
        return [(s.start, s.end) for s in self.segments if s.kind is SegmentKind.IDLE]

    def context_switch_segments(self) -> list[ExecutionSegment]:
        return [s for s in self.segments if s.kind is SegmentKind.CONTEXT_SWITCH]

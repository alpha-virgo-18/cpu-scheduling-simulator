"""TimelineBuilder: records what the CPU does while an algorithm schedules processes.

Each algorithm module owns its *selection* logic (which process runs next and for
how long). The builder only records the consequences in a uniform format:
execution segments, idle periods, context switches, first-start and completion
times. It also guards the invariants of a valid schedule so a buggy algorithm
fails loudly instead of producing wrong numbers.

Context-switch definition used throughout the project
-----------------------------------------------------
A context switch happens when the dispatcher puts a process on the CPU that is
*different* from the process whose context is currently loaded. Consequently:
  * the very first dispatch at the start of the timeline is not a switch;
  * a dispatch after the CPU has been idle is not a switch (no outgoing context);
  * a process continuing after its own quantum expires is not a switch.
When overhead is enabled, each switch inserts a CONTEXT_SWITCH segment of
``cost`` time units *before* the incoming process starts. Overhead time is not
process execution: it is excluded from busy time and from CPU utilization.
"""
from __future__ import annotations

from typing import Sequence

from core.metrics import compute_metrics
from core.models import (ExecutionSegment, Process, ProcessResult, QueueEvent, ScheduleResult,
                         SchedulerConfig, SegmentKind)
from core.process import (MAX_PROCESSES, MAX_TIME_SLICES, ValidationError, validate_config,
                          validate_processes)

# Hard limit on timeline segments (process, idle and switch blocks). Round Robin and MLFQ
# are checked up front; this also stops any other settings (e.g. a very short aging
# interval with huge bursts) from building a timeline too large to draw and replay.
MAX_SEGMENTS = 2 * (MAX_TIME_SLICES + MAX_PROCESSES)


class SchedulingError(RuntimeError):
    """Raised when an algorithm violates a scheduling invariant (indicates a bug)."""


class ScheduleTooLargeError(ValidationError):
    """The settings would produce more timeline segments than the app can show."""


class TimelineBuilder:
    def __init__(self, processes: Sequence[Process], config: SchedulerConfig,
                 algorithm_key: str, algorithm_name: str):
        validate_processes(processes)
        validate_config(config)
        self.processes = tuple(processes)
        self.config = config
        self.algorithm_key = algorithm_key
        self.algorithm_name = algorithm_name
        self.switch_cost = config.effective_switch_cost
        self.time = 0
        self.context_switches = 0
        self._segments: list[ExecutionSegment] = []
        self._loaded_pid: str | None = None  # process whose context is on the CPU
        self._by_pid = {p.pid: p for p in processes}
        self._executed = {p.pid: 0 for p in processes}
        self._first_start: dict[str, int] = {}
        self._completion: dict[str, int] = {}

    # ------------------------------------------------------------------ queries
    def remaining(self, pid: str) -> int:
        return self._by_pid[pid].burst_time - self._executed[pid]

    def is_complete(self, pid: str) -> bool:
        return pid in self._completion

    @property
    def loaded_pid(self) -> str | None:
        return self._loaded_pid

    # ------------------------------------------------------------------ recording
    def idle_until(self, t: int) -> None:
        """CPU has nothing to run until time ``t``."""
        if t < self.time:
            raise SchedulingError(f"Cannot idle backwards from {self.time} to {t}.")
        if t > self.time:
            self._append(ExecutionSegment(SegmentKind.IDLE, self.time, t))
            self.time = t
        # After idling no process context is loaded, so the next dispatch is not a switch.
        self._loaded_pid = None

    def dispatch(self, pid: str) -> bool:
        """Load ``pid`` onto the CPU. Returns True if this was a context switch.

        If overhead is enabled the switch consumes ``switch_cost`` time units, so
        ``self.time`` advances; callers of preemptive algorithms must re-check
        arrivals that happened during the switch.
        """
        if pid not in self._by_pid:
            raise SchedulingError(f"Unknown process {pid}.")
        if self.is_complete(pid):
            raise SchedulingError(f"{pid} is already complete.")
        if self._by_pid[pid].arrival_time > self.time:
            raise SchedulingError(f"{pid} dispatched at {self.time} before its arrival.")
        switched = self._loaded_pid is not None and self._loaded_pid != pid
        if switched:
            self.context_switches += 1
            if self.switch_cost > 0:
                self._append(ExecutionSegment(SegmentKind.CONTEXT_SWITCH, self.time,
                                              self.time + self.switch_cost,
                                              from_pid=self._loaded_pid, to_pid=pid))
                self.time += self.switch_cost
        self._loaded_pid = pid
        return switched

    def execute(self, pid: str, duration: int) -> None:
        """Run the loaded process for ``duration`` time units."""
        if pid != self._loaded_pid:
            raise SchedulingError(f"{pid} executed without being dispatched.")
        if duration <= 0:
            raise SchedulingError(f"Execution duration must be positive (got {duration}).")
        if duration > self.remaining(pid):
            raise SchedulingError(f"{pid} would run longer than its burst time.")
        start, end = self.time, self.time + duration
        self._first_start.setdefault(pid, start)
        self._executed[pid] += duration
        last = self._segments[-1] if self._segments else None
        if (last is not None and last.kind is SegmentKind.PROCESS and last.pid == pid
                and last.end == start):
            # Same process keeps the CPU (e.g. RR with an empty ready queue): merge.
            self._segments[-1] = ExecutionSegment(SegmentKind.PROCESS, last.start, end, pid=pid)
        else:
            self._append(ExecutionSegment(SegmentKind.PROCESS, start, end, pid=pid))
        self.time = end

    def complete(self, pid: str) -> None:
        if self.remaining(pid) != 0:
            raise SchedulingError(f"{pid} completed with {self.remaining(pid)} units left.")
        if pid in self._completion:
            raise SchedulingError(f"{pid} completed twice.")
        self._completion[pid] = self.time

    def _append(self, segment: ExecutionSegment) -> None:
        if self._segments and self._segments[-1].end != segment.start:
            raise SchedulingError("Timeline segments must be contiguous.")
        if not self._segments and segment.start != 0:
            raise SchedulingError("Timeline must start at time 0.")
        if len(self._segments) >= MAX_SEGMENTS:
            raise ScheduleTooLargeError(
                f"{self.algorithm_name} would split this workload into more than "
                f"{MAX_SEGMENTS:,} timeline blocks, which is too many to draw and replay. "
                "Use a larger time quantum, larger MLFQ quanta, a longer boost period or a "
                "longer aging interval, or smaller burst times.")
        self._segments.append(segment)

    # ------------------------------------------------------------------ result
    def build(self, trace: tuple[QueueEvent, ...] = ()) -> ScheduleResult:
        missing = [p.pid for p in self.processes if p.pid not in self._completion]
        if missing:
            raise SchedulingError(f"Processes never completed: {', '.join(missing)}")
        results = tuple(
            ProcessResult(pid=p.pid, name=p.name, arrival_time=p.arrival_time,
                          burst_time=p.burst_time, priority=p.priority,
                          first_start_time=self._first_start[p.pid],
                          completion_time=self._completion[p.pid])
            for p in self.processes  # keep the user's input order
        )
        segments = tuple(self._segments)
        return ScheduleResult(
            algorithm_key=self.algorithm_key,
            algorithm_name=self.algorithm_name,
            processes=self.processes,
            config=self.config,
            segments=segments,
            process_results=results,
            context_switches=self.context_switches,
            metrics=compute_metrics(results, segments, self.context_switches),
            trace=trace,
        )

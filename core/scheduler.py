"""Scheduling engine facade: algorithm registry and a single entry point for the GUI.

The GUI never calls algorithm modules directly; it calls ``run_algorithm`` or
``run_all`` so every algorithm is executed with identical input and settings.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Sequence

from algorithms import (schedule_fcfs, schedule_mlfq, schedule_priority_non_preemptive,
                        schedule_priority_preemptive, schedule_round_robin, schedule_sjf,
                        schedule_srtf)
from core.models import Process, ScheduleResult, SchedulerConfig
from core.process import (ValidationError, validate_config, validate_mlfq_slices,
                          validate_processes, validate_time_slices)

Scheduler = Callable[[Sequence[Process], SchedulerConfig], ScheduleResult]


@dataclass(frozen=True)
class AlgorithmInfo:
    key: str
    name: str
    short_name: str
    preemptive: bool
    uses_quantum: bool
    uses_priority: bool
    summary: str
    tie_breaking: str
    strengths: str
    weaknesses: str
    function: Scheduler


ALGORITHMS: dict[str, AlgorithmInfo] = {info.key: info for info in [
    AlgorithmInfo(
        "fcfs", "First Come First Serve", "FCFS", False, False, False,
        "Runs processes to completion in the order they arrive.",
        "Equal arrival times: natural process ID order (P2 before P10).",
        "Simple, fair in arrival order, no starvation.",
        "Convoy effect: short jobs wait behind long ones.",
        schedule_fcfs),
    AlgorithmInfo(
        "sjf", "Shortest Job First", "SJF", False, False, False,
        "When the CPU is free, runs the arrived process with the smallest burst time.",
        "Burst time, then arrival time, then process ID.",
        "Minimises average waiting time among non-preemptive policies.",
        "Needs burst times in advance; long jobs can starve.",
        schedule_sjf),
    AlgorithmInfo(
        "srtf", "Shortest Remaining Time First", "SRTF", True, False, False,
        "Preemptive SJF: always runs the process with the least remaining time.",
        "Remaining time, then arrival, then ID; preempts only if strictly shorter.",
        "Lowest average waiting time; very responsive to short jobs.",
        "Many context switches; long jobs can starve.",
        schedule_srtf),
    AlgorithmInfo(
        "rr", "Round Robin", "RR", True, True, False,
        "Each process gets the CPU for at most one time quantum, in FIFO order.",
        "Arrivals at a quantum boundary are queued before the preempted process.",
        "Fair time sharing and good response time.",
        "Higher turnaround; performance depends heavily on the quantum.",
        schedule_round_robin),
    AlgorithmInfo(
        "priority_np", "Priority (Non-preemptive)", "Priority NP", False, False, True,
        "When the CPU is free, runs the arrived process with the highest priority.",
        "Priority, then arrival time, then process ID.",
        "Honours importance of processes; few context switches.",
        "Low-priority processes can starve unless aging is turned on.",
        schedule_priority_non_preemptive),
    AlgorithmInfo(
        "priority_p", "Priority (Preemptive)", "Priority P", True, False, True,
        "A newly arrived higher-priority process immediately preempts the running one.",
        "Priority, then arrival, then ID; preempts only if strictly higher priority.",
        "Urgent processes get the CPU immediately.",
        "Starvation of low-priority work (aging helps); more context switches.",
        schedule_priority_preemptive),
    AlgorithmInfo(
        "mlfq", "Multilevel Feedback Queue", "MLFQ", True, False, False,
        "New processes start in the top queue; a process that uses its whole quantum "
        "moves down a level, so short jobs finish first without knowing burst times.",
        "Highest non-empty level first, FIFO inside a level; a process preempted by a "
        "higher level returns to the front of its queue.",
        "Good response for short jobs with no burst-time knowledge; adapts to behaviour.",
        "Long jobs can starve without a priority boost; several parameters to tune.",
        schedule_mlfq),
]}


def get_algorithm(key: str) -> AlgorithmInfo:
    try:
        return ALGORITHMS[key]
    except KeyError:
        raise ValidationError(f"Unknown scheduling algorithm '{key}'.") from None


def run_algorithm(key: str, processes: Sequence[Process],
                  config: SchedulerConfig | None = None) -> ScheduleResult:
    """Validate input and run one algorithm."""
    config = config or SchedulerConfig()
    info = get_algorithm(key)
    validate_processes(processes)
    validate_config(config)
    if info.uses_quantum:
        validate_time_slices(processes, config.time_quantum)
    if key == "mlfq":
        validate_mlfq_slices(processes, config)
    return info.function(list(processes), config)


def run_all(processes: Sequence[Process],
            config: SchedulerConfig | None = None) -> dict[str, ScheduleResult]:
    """Run every algorithm on the identical workload and settings (Algorithm Battle)."""
    config = config or SchedulerConfig()
    validate_processes(processes)
    validate_config(config)
    validate_time_slices(processes, config.time_quantum)  # Round Robin is part of every battle
    validate_mlfq_slices(processes, config)  # and so is MLFQ
    return {key: info.function(list(processes), config) for key, info in ALGORITHMS.items()}


def with_trace(result: ScheduleResult) -> ScheduleResult:
    """Re-attach the MLFQ queue record to a result rebuilt from storage.

    Scheduling is deterministic, so running the algorithm again on the stored workload
    and settings reproduces the same timeline together with its queue record. If the
    timelines differ (e.g. edited data) the result is returned unchanged; playback then
    shows the queues without levels.
    """
    if result.algorithm_key != "mlfq" or result.trace:
        return result
    try:
        again = run_algorithm(result.algorithm_key, result.processes, result.config)
    except ValidationError:
        return result
    if again.segments != result.segments:
        return result
    return replace(result, trace=again.trace)

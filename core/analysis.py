"""Factual, data-driven observations about simulation results (used by GUI and PDF)."""
from __future__ import annotations

from dataclasses import replace
from typing import Sequence

from core.aging import aging_steps
from core.metrics import (FAIRNESS_DEFINITIONS, METRIC_DEFINITIONS, best_values, format_metric,
                          starvation_threshold, starving_processes)
from core.models import Process, ScheduleResult, SchedulerConfig, natural_key
from core.scheduler import ALGORITHMS, run_algorithm


def _names(pids: Sequence[str], limit: int = 6) -> str:
    shown = list(pids[:limit])
    more = len(pids) - len(shown)
    text = ", ".join(shown) if len(shown) < 2 else ", ".join(shown[:-1]) + " and " + shown[-1]
    return text + (f" (+{more} more)" if more > 0 else "")


def threshold_text(threshold: float, setting: int) -> str:
    if setting > 0:
        return f"{setting} units (your threshold)"
    return f"{threshold:.2f} units (twice the average wait)"


def observations(result: ScheduleResult, starvation_setting: int = 0) -> list[str]:
    m = result.metrics
    rows = result.process_results
    notes = [f"{result.algorithm_name} completed {m.process_count} process"
             f"{'es' if m.process_count != 1 else ''} in {m.total_time} time units "
             f"(throughput {m.throughput:.3f} processes per unit)."]
    if rows:
        # Ties name the first process in natural PID order (P2 before P10), as elsewhere.
        longest = min(rows, key=lambda r: (-r.waiting_time, natural_key(r.pid)))
        shortest = min(rows, key=lambda r: (r.waiting_time, natural_key(r.pid)))
        notes.append(f"Average waiting time is {m.avg_waiting_time:.2f} units; {longest.pid} "
                     f"waited longest ({longest.waiting_time}) and {shortest.pid} least "
                     f"({shortest.waiting_time}).")
        if len(rows) >= 3 and m.avg_waiting_time > 0 and longest.waiting_time > 2 * m.avg_waiting_time:
            notes.append(f"Waiting times are uneven: {longest.pid} waited more than twice the "
                         f"average, so some processes were delayed far more than others.")
    notes.append(f"The CPU executed processes for {m.busy_time} of {m.total_time} units "
                 f"({m.cpu_utilization:.1f}% utilization).")
    if m.idle_time:
        share = m.idle_time / m.total_time * 100
        notes.append(f"The CPU was idle for {m.idle_time} units ({share:.1f}%) because no "
                     f"process was ready at those times.")
    if m.overhead_time:
        share = m.overhead_time / m.total_time * 100
        notes.append(f"Context-switch overhead consumed {m.overhead_time} units ({share:.1f}%) "
                     f"across {m.context_switches} switches; this time is not useful work and "
                     f"is excluded from CPU utilization.")
    else:
        notes.append(f"{m.context_switches} context switch"
                     f"{'es' if m.context_switches != 1 else ''} occurred "
                     f"(overhead {'disabled' if not result.config.context_switch_enabled else 'cost 0'}).")
    if result.algorithm_key == "rr":
        notes.append(f"Time quantum = {result.config.time_quantum}. Smaller quanta usually "
                     f"improve response time but cause more context switches.")
    notes.append(f"Average response time is {m.avg_response_time:.2f} units "
                 f"(time from arrival until a process first gets the CPU).")
    notes.extend(fairness_notes(result, starvation_setting))
    if result.algorithm_key == "mlfq":
        notes.extend(mlfq_notes(result))
    if result.algorithm_key in ("priority_np", "priority_p"):
        notes.extend(aging_notes(result))
    return notes


def fairness_notes(result: ScheduleResult, starvation_setting: int = 0) -> list[str]:
    m = result.metrics
    rows = result.process_results
    if len(rows) < 2:
        return []
    notes = [f"Fairness: Jain's index is {m.jain_fairness:.3f} (1 = every process was slowed "
             f"down by the same factor); turnaround was on average {m.avg_normalized_turnaround:.2f}× "
             f"the burst time, at worst {m.max_normalized_turnaround:.2f}×. Waiting times have a "
             f"standard deviation of {m.waiting_time_stdev:.2f} units."]
    threshold = starvation_threshold([r.waiting_time for r in rows], starvation_setting)
    starving = starving_processes(rows, threshold)
    if starving:
        notes.append(f"Possible starvation: {_names(starving)} waited longer than "
                     f"{threshold_text(threshold, starvation_setting)}.")
    elif m.max_waiting_time > 0:
        notes.append(f"No process waited longer than "
                     f"{threshold_text(threshold, starvation_setting)}.")
    return notes


def mlfq_levels(result: ScheduleResult) -> dict[str, int]:
    """Queue level each process was in when it completed (from the queue record)."""
    final: dict[str, int] = {}
    for event in result.trace:
        final[event.pid] = event.level
    return final


def mlfq_notes(result: ScheduleResult) -> list[str]:
    cfg = result.config
    notes = [f"MLFQ settings: {cfg.mlfq_text()}."]
    if not result.trace:
        return notes
    demotions = sum(1 for e in result.trace if e.reason == "demoted")
    boosts = len({e.time for e in result.trace if e.reason == "boosted"})
    final = mlfq_levels(result)
    top = sorted((pid for pid, level in final.items() if level == 0), key=natural_key)
    sank = sorted((pid for pid, level in final.items() if level > 0), key=natural_key)
    text = f"{demotions} move{'s' if demotions != 1 else ''} down a level"
    if boosts:
        text += f" and {boosts} priority boost{'s' if boosts != 1 else ''}"
    notes.append((f"The queues saw {text}. "
                  + (f"Finished in Q0: {_names(top)}. " if top else "")
                  + (f"Finished in a lower level after using up at least one full quantum: "
                     f"{_names(sank)}." if sank else "")).strip())
    return notes


def aging_notes(result: ScheduleResult) -> list[str]:
    cfg = result.config
    if not cfg.aging_enabled:
        return ["Aging is off: a low-priority process can wait indefinitely while "
                "higher-priority work keeps arriving."]
    steps = aging_steps(result)
    rule = cfg.aging_rule()
    if steps is None:
        return [f"Aging ({rule}) raised priorities many times during this run."]
    if not steps:
        return [f"Aging ({rule}) never changed a priority in this run: no process waited "
                "long enough."]
    aged = sorted({pid for _t, pid, *_rest in steps}, key=natural_key)
    return [f"Aging ({rule}) raised priorities {len(steps)} time"
            f"{'s' if len(steps) != 1 else ''}, for {_names(aged)}."]


def aging_comparison(key: str, processes: Sequence[Process], config: SchedulerConfig,
                     interval: int) -> tuple[ScheduleResult, ScheduleResult]:
    """The same priority run without and with aging (every k = ``interval`` units)."""
    if key not in ("priority_np", "priority_p"):
        raise ValueError(key)
    without = run_algorithm(key, processes, replace(config, aging_interval=0))
    with_aging = run_algorithm(key, processes, replace(config, aging_interval=interval))
    return without, with_aging


def battle_observations(results: dict[str, ScheduleResult]) -> list[str]:
    if not results:
        return []
    metrics = {key: r.metrics for key, r in results.items()}
    winners = best_values(metrics)
    notes = []
    for attr, label, _unit, lower_better in METRIC_DEFINITIONS + FAIRNESS_DEFINITIONS:
        keys = winners.get(attr, set())
        names = ", ".join(ALGORITHMS[k].short_name for k in results if k in keys)
        value = format_metric(attr, getattr(metrics[next(iter(keys))], attr)) if keys else "—"
        if len(keys) == len(results):
            notes.append(f"{label}: all algorithms tie ({value}).")
        else:
            notes.append(f"{label} ({'lowest' if lower_better else 'highest'}): {names} ({value}).")
    notes.append("No algorithm is universally best: the winner depends on the workload "
                 "and on which metric matters (e.g. waiting time vs. fairness vs. response).")
    return notes

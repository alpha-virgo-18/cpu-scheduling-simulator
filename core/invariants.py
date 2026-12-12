"""Independent verification of a ScheduleResult.

These checks do not reuse algorithm code: they re-derive facts from the segment
list alone and compare them with the reported per-process results and metrics.
Used by the test-suite and shown in the GUI as a "schedule verified" badge.
"""
from __future__ import annotations

from core.metrics import compute_metrics
from core.models import ScheduleResult, SegmentKind


def verify_schedule(result: ScheduleResult) -> list[str]:
    """Return a list of violated invariants (empty list = schedule is valid)."""
    problems: list[str] = []
    segments = result.segments
    procs = {p.pid: p for p in result.processes}

    if not segments:
        return ["Schedule has no segments."]
    if segments[0].start != 0:
        problems.append("Timeline does not start at 0.")
    for prev, cur in zip(segments, segments[1:]):
        # Contiguous and non-overlapping => no two processes ever run simultaneously.
        if cur.start != prev.end:
            problems.append(f"Gap/overlap between {prev.label} and {cur.label} at {prev.end}.")
    for seg in segments:
        if seg.duration <= 0:
            problems.append(f"Segment {seg.label} has non-positive duration.")
        if seg.kind is SegmentKind.PROCESS and seg.pid not in procs:
            problems.append(f"Segment for unknown process {seg.pid}.")

    executed = {pid: 0 for pid in procs}
    first_start: dict[str, int] = {}
    last_end: dict[str, int] = {}
    for seg in segments:
        if seg.kind is not SegmentKind.PROCESS or seg.pid not in procs:
            continue
        p = procs[seg.pid]
        if seg.start < p.arrival_time:
            problems.append(f"{seg.pid} runs at {seg.start} before arriving at {p.arrival_time}.")
        executed[seg.pid] += seg.duration
        first_start.setdefault(seg.pid, seg.start)
        last_end[seg.pid] = seg.end

    for pid, p in procs.items():
        if executed[pid] != p.burst_time:
            problems.append(f"{pid} executed {executed[pid]} units, burst is {p.burst_time}.")

    for r in result.process_results:
        if r.pid not in procs:
            problems.append(f"Result for unknown process {r.pid}.")
            continue
        if r.completion_time != last_end.get(r.pid):
            problems.append(f"{r.pid}: completion {r.completion_time} != last segment end "
                            f"{last_end.get(r.pid)}.")
        if r.first_start_time != first_start.get(r.pid):
            problems.append(f"{r.pid}: first start {r.first_start_time} != first segment "
                            f"{first_start.get(r.pid)}.")
        if r.waiting_time < 0 or r.response_time < 0 or r.turnaround_time < r.burst_time:
            problems.append(f"{r.pid}: negative waiting/response time.")
        if r.response_time > r.waiting_time:
            problems.append(f"{r.pid}: response time exceeds waiting time.")
    if len(result.process_results) != len(procs):
        problems.append("Not every process has a result.")

    # Context switches: when overhead is enabled every switch is a visible segment.
    cs_segments = [s for s in segments if s.kind is SegmentKind.CONTEXT_SWITCH]
    cost = result.config.effective_switch_cost
    if cost > 0:
        if len(cs_segments) != result.context_switches:
            problems.append("Context-switch count does not match overhead segments.")
        if any(s.duration != cost for s in cs_segments):
            problems.append("Context-switch segment with wrong duration.")
    elif cs_segments:
        problems.append("Overhead segments present although overhead is disabled.")
    else:
        # Without overhead, a switch is two adjacent process segments with different PIDs.
        expected = sum(1 for a, b in zip(segments, segments[1:])
                       if a.kind is SegmentKind.PROCESS and b.kind is SegmentKind.PROCESS
                       and a.pid != b.pid)
        if expected != result.context_switches:
            problems.append(f"Context switches {result.context_switches} != {expected}.")

    recomputed = compute_metrics(result.process_results, segments, result.context_switches)
    if recomputed != result.metrics:
        problems.append("Reported metrics do not match recomputed metrics.")
    m = result.metrics
    if not 0.0 <= m.cpu_utilization <= 100.0:
        problems.append("CPU utilization outside 0-100%.")
    if m.busy_time + m.idle_time + m.overhead_time != m.total_time:
        problems.append("Busy + idle + overhead time does not equal total time.")
    return problems

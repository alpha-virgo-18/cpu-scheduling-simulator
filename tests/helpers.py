"""Small helpers shared by the test modules."""
from __future__ import annotations

from core.invariants import verify_schedule
from core.models import Process, ScheduleResult


def P(pid: str, arrival: int, burst: int, priority: int = 0) -> Process:
    return Process(pid, arrival, burst, priority)


def timeline(result: ScheduleResult) -> list[tuple[str, int, int]]:
    """Compact (label, start, end) view of the Gantt segments."""
    return [(s.label, s.start, s.end) for s in result.segments]


def by_pid(result: ScheduleResult) -> dict:
    return {r.pid: r for r in result.process_results}


def assert_valid(result: ScheduleResult) -> None:
    problems = verify_schedule(result)
    assert problems == [], problems


def assert_times(result: ScheduleResult, completion: dict, waiting: dict,
                 turnaround: dict, response: dict) -> None:
    rows = by_pid(result)
    assert {pid: r.completion_time for pid, r in rows.items()} == completion
    assert {pid: r.waiting_time for pid, r in rows.items()} == waiting
    assert {pid: r.turnaround_time for pid, r in rows.items()} == turnaround
    assert {pid: r.response_time for pid, r in rows.items()} == response


# Classic textbook workload used across several test modules.
CLASSIC = [P("P1", 0, 5, 2), P("P2", 1, 3, 1), P("P3", 2, 8, 4), P("P4", 3, 6, 3)]
# Priority showcase workload (priority: smaller number = higher priority by default).
PRIORITY_SET = [P("P1", 0, 10, 3), P("P2", 1, 1, 1), P("P3", 2, 2, 4),
                P("P4", 3, 1, 5), P("P5", 4, 5, 2)]

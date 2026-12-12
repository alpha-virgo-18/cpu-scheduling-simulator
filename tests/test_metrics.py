"""Metric formula tests, computed independently from hand-built segments."""
import pytest

from core.metrics import best_values, compute_metrics, format_metric
from core.models import ExecutionSegment, ProcessResult, SegmentKind
from core.scheduler import run_all
from tests.helpers import CLASSIC

PROC = SegmentKind.PROCESS


def test_formulas_on_hand_built_schedule():
    # A: AT 0, BT 3, runs 0-3.  B: AT 1, BT 2, runs 5-7 after idle 3-5 (artificial).
    results = [ProcessResult("A", "", 0, 3, 0, first_start_time=0, completion_time=3),
               ProcessResult("B", "", 1, 2, 0, first_start_time=5, completion_time=7)]
    segments = [ExecutionSegment(PROC, 0, 3, pid="A"),
                ExecutionSegment(SegmentKind.IDLE, 3, 4),
                ExecutionSegment(SegmentKind.CONTEXT_SWITCH, 4, 5, from_pid="A", to_pid="B"),
                ExecutionSegment(PROC, 5, 7, pid="B")]
    m = compute_metrics(results, segments, context_switches=1)
    # TAT: A 3, B 6 -> 4.5 ; WT: A 0, B 4 -> 2.0 ; RT: A 0, B 4 -> 2.0
    assert m.avg_turnaround_time == pytest.approx(4.5)
    assert m.avg_waiting_time == pytest.approx(2.0)
    assert m.avg_response_time == pytest.approx(2.0)
    assert (m.total_time, m.busy_time, m.idle_time, m.overhead_time) == (7, 5, 1, 1)
    assert m.cpu_utilization == pytest.approx(5 / 7 * 100)
    assert m.throughput == pytest.approx(2 / 7)
    assert m.context_switches == 1


def test_process_result_formulas():
    r = ProcessResult("X", "", arrival_time=2, burst_time=4, priority=0,
                      first_start_time=5, completion_time=12)
    assert r.turnaround_time == 10  # 12 - 2
    assert r.waiting_time == 6  # 10 - 4
    assert r.response_time == 3  # 5 - 2


def test_throughput_and_utilization_bounds_for_all_algorithms():
    for result in run_all(CLASSIC).values():
        m = result.metrics
        assert 0 <= m.cpu_utilization <= 100
        assert m.throughput == pytest.approx(4 / 22)  # all work-conserving, makespan 22
        assert m.busy_time == sum(p.burst_time for p in CLASSIC)


def test_best_values_handles_ties_and_direction():
    results = run_all(CLASSIC)
    winners = best_values({k: r.metrics for k, r in results.items()})
    assert winners["avg_waiting_time"] == {"srtf", "priority_p"}  # both 5.00
    assert winners["avg_response_time"] == {"mlfq"}  # 1.50 (RR: 2.00)
    assert winners["cpu_utilization"] == set(results)  # all 100% -> all tie
    assert winners["context_switches"] == {"fcfs", "sjf", "priority_np"}  # 3


def test_format_metric():
    assert format_metric("cpu_utilization", 88) == "88.00%"
    assert format_metric("context_switches", 4) == "4"
    assert format_metric("avg_waiting_time", 5.756) == "5.76"


def test_classic_dataset_summary_table():
    """The README summary table, worked out by hand (quantum 2, no overhead).

    FCFS  P1 0-5 P2 5-8 P3 8-16 P4 16-22          WT 0,4,6,13   -> 23/4
    SJF   P1 0-5 P2 5-8 P4 8-14 P3 14-22          WT 0,4,12,5   -> 21/4
    SRTF  P1 0-1 P2 1-4 P1 4-8 P4 8-14 P3 14-22   WT 3,0,12,5   -> 20/4, RT 0,0,12,5 -> 17/4
    RR    see test_round_robin.test_classic_workload_quantum_2  WT 9,7,12,11 -> 39/4
    Priority NP / P (lower number = higher) give the SJF / SRTF schedules on this data.
    MLFQ  Q0 q=2, Q1 q=4, Q2 FCFS (see test_mlfq.test_classic_workload_three_levels)
          P1 0-2 P2 2-4 P3 4-6 P4 6-8 P1 8-11 P2 11-12 P3 12-16 P4 16-20 P3 20-22
          WT 6,8,12,11 -> 37/4, TAT 11,11,20,17 -> 59/4, RT 0,1,2,3 -> 6/4, 8 switches
    """
    expected = {  # avg WT, avg TAT, avg RT, context switches
        "fcfs": (23 / 4, 45 / 4, 23 / 4, 3),
        "sjf": (21 / 4, 43 / 4, 21 / 4, 3),
        "srtf": (20 / 4, 42 / 4, 17 / 4, 4),
        "rr": (39 / 4, 61 / 4, 8 / 4, 11),
        "priority_np": (21 / 4, 43 / 4, 21 / 4, 3),
        "priority_p": (20 / 4, 42 / 4, 17 / 4, 4),
        "mlfq": (37 / 4, 59 / 4, 6 / 4, 8),
    }
    results = run_all(CLASSIC)
    for key, (wt, tat, rt, switches) in expected.items():
        m = results[key].metrics
        assert (m.avg_waiting_time, m.avg_turnaround_time, m.avg_response_time) == \
            pytest.approx((wt, tat, rt)), key
        assert m.context_switches == switches, key
        assert m.total_time == 22 and m.cpu_utilization == pytest.approx(100.0)
        assert m.throughput == pytest.approx(4 / 22)

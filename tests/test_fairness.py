"""Fairness and starvation measures, worked out by hand."""
import math

import pytest

from algorithms import schedule_fcfs
from core.metrics import (FAIRNESS_DEFINITIONS, best_values, format_metric, jain_index,
                          starvation_threshold, starving_processes, std_dev)
from core.scheduler import run_all
from tests.helpers import CLASSIC, P


def test_fcfs_classic_fairness_by_hand():
    # FCFS: P1 0-5, P2 5-8, P3 8-16, P4 16-22.
    # WT 0, 4, 6, 13 (mean 5.75)   TAT 5, 7, 14, 19   BT 5, 3, 8, 6
    m = schedule_fcfs(CLASSIC).metrics
    assert m.max_waiting_time == 13
    # deviations −5.75, −1.75, 0.25, 7.25 -> squares sum 88.75
    assert m.waiting_time_stdev == pytest.approx(math.sqrt(88.75 / 4))
    # TAT/BT: 1, 7/3, 14/8, 19/6
    assert m.avg_normalized_turnaround == pytest.approx((1 + 7 / 3 + 14 / 8 + 19 / 6) / 4)
    assert m.max_normalized_turnaround == pytest.approx(19 / 6)
    # x = BT/TAT = 1, 3/7, 4/7, 6/19: sum = 44/19, sum of squares = 28478/17689
    # J = (44/19)^2 / (4 * 28478/17689) = 94864 / 113912
    assert m.jain_fairness == pytest.approx(94864 / 113912)


def test_jain_index_extremes():
    assert jain_index([2, 2, 2, 2]) == pytest.approx(1.0)  # equal shares
    assert jain_index([1, 0, 0, 0]) == pytest.approx(1 / 4)  # one gets everything
    assert jain_index([]) == 0.0


def test_std_dev():
    assert std_dev([7]) == 0.0
    assert std_dev([2, 4, 4, 4, 5, 5, 7, 9]) == pytest.approx(2.0)  # textbook example


def test_single_process_is_perfectly_fair():
    m = schedule_fcfs([P("P1", 3, 4)]).metrics
    assert (m.max_waiting_time, m.waiting_time_stdev, m.jain_fairness) == (0, 0.0, 1.0)
    assert m.avg_normalized_turnaround == 1.0


def test_starvation_threshold_and_flags():
    rows = schedule_fcfs(CLASSIC).process_results  # WT 0, 4, 6, 13
    auto = starvation_threshold([r.waiting_time for r in rows])
    assert auto == pytest.approx(11.5)  # twice the average 5.75
    assert starving_processes(rows, auto) == ["P4"]
    assert starvation_threshold([0, 4], setting=5) == 5.0
    assert starving_processes(rows, 5.0) == ["P3", "P4"]
    assert starving_processes(rows, 13.0) == []  # strictly above the threshold
    assert starving_processes(schedule_fcfs([P("P1", 0, 2)]).process_results, 0.0) == []


def test_fairness_winners_in_the_battle():
    results = run_all(CLASSIC)
    winners = best_values({k: r.metrics for k, r in results.items()}, FAIRNESS_DEFINITIONS)
    # Max waiting time (hand traces in test_metrics): FCFS 13, SJF/Priority NP 12,
    # SRTF/Priority P 12, RR 12, MLFQ 12.
    assert winners["max_waiting_time"] == {"sjf", "srtf", "rr", "priority_np", "priority_p",
                                           "mlfq"}
    assert "jain_fairness" in winners


def test_format_fairness_metrics():
    assert format_metric("max_waiting_time", 13) == "13"
    assert format_metric("jain_fairness", 0.83278) == "0.833"
    assert format_metric("avg_normalized_turnaround", 2.0625) == "2.06"

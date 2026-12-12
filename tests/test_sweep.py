"""Round Robin quantum sweep: knee, rule of thumb and consistency with single runs."""
import pytest

from algorithms import schedule_fcfs
from core.models import SchedulerConfig
from core.process import ValidationError
from core.scheduler import run_algorithm
from core.sweep import (find_knee, quantum_sweep, rule_of_thumb_quantum,
                        smallest_allowed_quantum, sweep_quanta)
from tests.helpers import CLASSIC, P


def test_knee_is_the_point_furthest_below_the_chord():
    # x scaled: 0, .25, .5, .75, 1   y = (y−4)/16: 1, .3125, .125, .0625, 0
    # gap = (1 − x) − y:              0, .4375, .375, .1875, 0  -> q = 2
    assert find_knee([1, 2, 3, 4, 5], [20, 9, 6, 5, 4]) == 2


def test_knee_needs_a_falling_curve_with_three_points():
    assert find_knee([1, 2], [10, 5]) is None
    assert find_knee([1, 2, 3], [5, 5, 5]) is None  # flat
    assert find_knee([1, 2, 3], [1, 5, 9]) is None  # rising
    assert find_knee([1, 2, 3], [9, 5, 1]) is None  # straight line: no bend


def test_rule_of_thumb_eighty_percent_of_bursts():
    assert rule_of_thumb_quantum(list(range(1, 11))) == 8  # 8 of 10 bursts are <= 8
    assert rule_of_thumb_quantum([1, 2, 3, 4, 100]) == 4  # 4 of 5
    assert rule_of_thumb_quantum([5, 3, 8, 6]) == 8  # 80 % of 4 needs all four


def test_sweep_quanta_spacing():
    assert sweep_quanta(1, 8) == list(range(1, 9))
    many = sweep_quanta(1, 1000, max_points=40)
    assert many[0] == 1 and many[-1] == 1000 and len(many) <= 40
    assert many == sorted(set(many))


def test_smallest_allowed_quantum():
    # One burst of 30,000: q=1 gives 30,000 slices (> 20,000), q=2 gives 15,000.
    assert smallest_allowed_quantum([P("P1", 0, 30_000)]) == 2
    assert smallest_allowed_quantum(CLASSIC) == 1


def test_sweep_matches_individual_round_robin_runs():
    sweep = quantum_sweep(CLASSIC, SchedulerConfig(time_quantum=2))
    assert [p.quantum for p in sweep.points] == list(range(1, 9))  # longest burst is 8
    for point in sweep.points:
        m = run_algorithm("rr", CLASSIC, SchedulerConfig(time_quantum=point.quantum)).metrics
        assert (point.avg_waiting_time, point.avg_turnaround_time, point.avg_response_time,
                point.context_switches) == (m.avg_waiting_time, m.avg_turnaround_time,
                                            m.avg_response_time, m.context_switches)
    assert sweep.point(2).context_switches == 11  # test_round_robin, quantum 2
    assert sweep.fcfs_from == 8 and sweep.rule_of_thumb == 8 and sweep.smallest_allowed == 1
    assert sweep.knee == find_knee([p.quantum for p in sweep.points],
                                   [p.context_switches for p in sweep.points])


def test_largest_quantum_equals_fcfs():
    last = quantum_sweep(CLASSIC).points[-1]
    fcfs = schedule_fcfs(CLASSIC).metrics
    assert (last.avg_waiting_time, last.context_switches) == (fcfs.avg_waiting_time,
                                                               fcfs.context_switches)


def test_sweep_keeps_switch_overhead():
    cfg = SchedulerConfig(context_switch_enabled=True, context_switch_cost=1)
    sweep = quantum_sweep(CLASSIC, cfg)
    assert all(p.overhead_time == p.context_switches for p in sweep.points)


def test_sweep_needs_processes():
    with pytest.raises(ValidationError):
        quantum_sweep([])

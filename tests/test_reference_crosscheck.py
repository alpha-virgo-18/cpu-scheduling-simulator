"""Randomised verification of every algorithm.

1. Cross-check against the independent tick-based reference schedulers.
2. Check schedule invariants (burst executed exactly, no early execution,
   no overlap, metrics consistent) with and without switch overhead.
3. Check known theoretical properties (SRTF minimises average waiting time,
   all work-conserving algorithms share the same makespan without overhead).
"""
import random

import pytest

from core.invariants import verify_schedule
from core.models import PriorityOrder, Process, SchedulerConfig, SegmentKind
from core.scheduler import ALGORITHMS, run_algorithm, run_all
from tests.reference_impl import reference_mlfq, reference_ticks

CLASSIC_ALGORITHMS = [key for key in ALGORITHMS if key != "mlfq"]


def random_workload(rng: random.Random, max_n=7, max_arrival=12, max_burst=8) -> list[Process]:
    n = rng.randint(1, max_n)
    return [Process(f"P{i}", rng.randint(0, max_arrival), rng.randint(1, max_burst),
                    rng.randint(0, 4)) for i in range(1, n + 1)]


def expand(result) -> list[str | None]:
    ticks: list[str | None] = []
    for seg in result.segments:
        ticks.extend([seg.pid if seg.kind is SegmentKind.PROCESS else None] * seg.duration)
    return ticks


def random_mlfq_settings(rng: random.Random) -> tuple[tuple[int, ...], int]:
    levels = rng.randint(2, 4)
    quanta = [rng.randint(1, 5) for _ in range(levels - 1)] + [rng.choice([0, 1, 2, 3, 6])]
    boost = rng.choice([0, 0, rng.randint(2, 15)])
    return tuple(quanta), boost


@pytest.mark.parametrize("algo", CLASSIC_ALGORITHMS)
@pytest.mark.parametrize("order", list(PriorityOrder))
def test_matches_reference_on_random_workloads(algo, order):
    rng = random.Random(f"{algo}-{order.value}")
    for _ in range(300):
        procs = random_workload(rng)
        q = rng.randint(1, 5)
        cfg = SchedulerConfig(time_quantum=q, priority_order=order)
        result = run_algorithm(algo, procs, cfg)
        assert expand(result) == reference_ticks(algo, procs, q, order), (procs, q)


def test_mlfq_matches_reference_on_random_workloads():
    rng = random.Random("mlfq")
    for _ in range(1500):
        procs = random_workload(rng, max_n=8, max_burst=12)
        quanta, boost = random_mlfq_settings(rng)
        result = run_algorithm("mlfq", procs, SchedulerConfig(mlfq_quanta=quanta,
                                                              mlfq_boost=boost))
        assert expand(result) == reference_mlfq(procs, quanta, boost), (procs, quanta, boost)


@pytest.mark.parametrize("algo", ["priority_np", "priority_p"])
@pytest.mark.parametrize("order", list(PriorityOrder))
def test_aging_matches_reference_on_random_workloads(algo, order):
    rng = random.Random(f"aging-{algo}-{order.value}")
    for _ in range(600):
        procs = random_workload(rng, max_n=8, max_burst=12)
        k = rng.randint(1, 5)
        cfg = SchedulerConfig(priority_order=order, aging_interval=k)
        result = run_algorithm(algo, procs, cfg)
        assert expand(result) == reference_ticks(algo, procs, order=order, aging=k), (procs, k)


@pytest.mark.parametrize("algo", list(ALGORITHMS))
def test_invariants_with_and_without_overhead(algo):
    rng = random.Random(algo)
    for _ in range(300):
        procs = random_workload(rng, max_n=9)
        quanta, boost = random_mlfq_settings(rng)
        cfg = SchedulerConfig(time_quantum=rng.randint(1, 6),
                              context_switch_enabled=rng.random() < 0.5,
                              context_switch_cost=rng.randint(0, 3),
                              priority_order=rng.choice(list(PriorityOrder)),
                              mlfq_quanta=quanta, mlfq_boost=boost,
                              aging_interval=rng.choice([0, 0, rng.randint(1, 6)]))
        result = run_algorithm(algo, procs, cfg)
        assert verify_schedule(result) == [], (procs, cfg)
        assert len(result.process_results) == len(procs)  # every process completes


def test_srtf_minimises_average_waiting_time():
    rng = random.Random(7)
    for _ in range(300):
        procs = random_workload(rng)
        results = run_all(procs, SchedulerConfig(time_quantum=rng.randint(1, 4)))
        best = results["srtf"].metrics.avg_waiting_time
        for r in results.values():
            assert best <= r.metrics.avg_waiting_time + 1e-9


def test_work_conserving_algorithms_share_makespan_and_idle_time():
    rng = random.Random(11)
    for _ in range(200):
        procs = random_workload(rng)
        results = run_all(procs, SchedulerConfig(time_quantum=rng.randint(1, 4)))
        assert len({r.metrics.total_time for r in results.values()}) == 1
        assert len({r.metrics.idle_time for r in results.values()}) == 1


def test_overhead_never_improves_metrics():
    rng = random.Random(3)
    for _ in range(200):
        procs = random_workload(rng)
        for algo in ALGORITHMS:
            base = run_algorithm(algo, procs, SchedulerConfig(time_quantum=2))
            with_cs = run_algorithm(algo, procs, SchedulerConfig(
                time_quantum=2, context_switch_enabled=True, context_switch_cost=1))
            assert with_cs.metrics.cpu_utilization <= base.metrics.cpu_utilization + 1e-9
            assert with_cs.metrics.overhead_time == with_cs.context_switches
            if algo in ("fcfs",):
                # Same dispatch order, so every process waits at least as long.
                assert with_cs.metrics.avg_waiting_time >= base.metrics.avg_waiting_time

"""CSV and PDF export tests (files are written to a temporary directory)."""
import csv

import pytest

from core.analysis import battle_observations, observations
from core.models import SchedulerConfig
from core.process import load_processes_csv
from core.scheduler import ALGORITHMS, run_algorithm, run_all
from reports.exporter import (ExportError, export_comparison_csv, export_metrics_csv,
                              export_pdf_report, export_processes_csv, export_results_csv,
                              export_timeline_csv)
from tests.helpers import CLASSIC

CS = SchedulerConfig(time_quantum=2, context_switch_enabled=True, context_switch_cost=1)


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.reader(handle))


def test_process_csv_round_trip(tmp_path):
    export_processes_csv(CLASSIC, tmp_path / "p.csv")
    assert load_processes_csv(tmp_path / "p.csv") == CLASSIC


def test_results_csv_values(tmp_path):
    result = run_algorithm("rr", CLASSIC, SchedulerConfig(time_quantum=2))
    export_results_csv(result, tmp_path / "r.csv")
    rows = read_rows(tmp_path / "r.csv")
    assert rows[0][1] == "pid" and len(rows) == 5
    p1 = next(r for r in rows[1:] if r[1] == "P1")
    assert p1[7:] == ["14", "14", "9", "0"]  # completion, TAT, WT, RT


def test_metrics_and_timeline_csv(tmp_path):
    result = run_algorithm("fcfs", CLASSIC, CS)
    export_metrics_csv(result, tmp_path / "m.csv")
    metrics = dict(read_rows(tmp_path / "m.csv")[1:])
    assert metrics["Average waiting time"] == "7.2500"
    assert metrics["Context-switch overhead time"] == "3"
    export_timeline_csv(result, tmp_path / "t.csv")
    rows = read_rows(tmp_path / "t.csv")
    assert rows[2] == ["context_switch", "", "5", "6", "1", "P1", "P2"]


def test_comparison_csv(tmp_path):
    results = run_all(CLASSIC)
    export_comparison_csv([ALGORITHMS[k].short_name for k in results],
                          [r.metrics for r in results.values()], tmp_path / "c.csv")
    rows = read_rows(tmp_path / "c.csv")
    assert len(rows) == 1 + len(ALGORITHMS)
    assert rows[1][0] == "FCFS" and rows[1][1] == "5.7500"


@pytest.mark.parametrize("key", list(ALGORITHMS))
def test_pdf_report_is_generated(tmp_path, key):
    path = tmp_path / f"{key}.pdf"
    export_pdf_report(run_algorithm(key, CLASSIC, CS), path)
    data = path.read_bytes()
    assert data.startswith(b"%PDF") and len(data) > 20_000  # contains embedded charts


def test_export_to_invalid_location_raises(tmp_path):
    result = run_algorithm("fcfs", CLASSIC)
    with pytest.raises(ExportError):
        export_results_csv(result, tmp_path / "missing_dir" / "x.csv")
    with pytest.raises(ExportError):
        export_pdf_report(result, tmp_path / "missing_dir" / "x.pdf")


def test_observations_are_factual():
    result = run_algorithm("fcfs", CLASSIC, CS)
    text = " ".join(observations(result))
    assert "25 time units" in text and "P4 waited longest (16)" in text
    assert "overhead consumed 3 units" in text
    notes = battle_observations(run_all(CLASSIC))
    assert any("SRTF, Priority P" in n for n in notes)
    assert "universally best" in notes[-1]

"""CSV and PDF export.

CSV exports: process details, per-process scheduling results, performance
metrics, the execution timeline and algorithm comparisons.
PDF export: a formatted report built with ReportLab, including the Gantt chart
rendered off-screen with Matplotlib's Agg backend (no GUI required).
"""
from __future__ import annotations

import csv
import io
from datetime import datetime
from pathlib import Path
from typing import Sequence
from xml.sax.saxutils import escape

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, KeepTogether, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

from core.analysis import observations, threshold_text
from core.metrics import (FAIRNESS_DEFINITIONS, METRIC_DEFINITIONS, Metrics,
                          starvation_threshold, starving_processes)
from core.models import Process, ScheduleResult, natural_key
from core.process import save_processes_csv
from core.scheduler import ALGORITHMS
from visualization.chart_theme import LIGHT_CHART
from visualization.gantt_chart import draw_gantt, update_label_visibility
from reports import branding, fonts
from visualization.performance_graph import draw_cpu_breakdown, draw_process_times

PROJECT_TITLE = "CPU Scheduling Simulator"


class ExportError(RuntimeError):
    pass


def _open_csv(path: str | Path):
    try:
        return Path(path).open("w", newline="", encoding="utf-8")
    except OSError as exc:
        raise ExportError(f"Cannot write '{path}': {exc.strerror or exc}") from exc


# --------------------------------------------------------------------------- CSV

def export_processes_csv(processes: Sequence[Process], path: str | Path) -> None:
    try:
        save_processes_csv(processes, path)
    except OSError as exc:
        raise ExportError(f"Cannot write '{path}': {exc.strerror or exc}") from exc


def export_results_csv(result: ScheduleResult, path: str | Path) -> None:
    with _open_csv(path) as handle:
        writer = csv.writer(handle)
        writer.writerow(["algorithm", "pid", "name", "arrival_time", "burst_time", "priority",
                         "first_start_time", "completion_time", "turnaround_time",
                         "waiting_time", "response_time"])
        for r in result.process_results:
            writer.writerow([result.algorithm_name, r.pid, r.name, r.arrival_time, r.burst_time,
                             r.priority, r.first_start_time, r.completion_time,
                             r.turnaround_time, r.waiting_time, r.response_time])


def _settings_rows(result: ScheduleResult) -> list[tuple[str, str]]:
    cfg = result.config
    rows = [("Algorithm", result.algorithm_name),
            ("Time quantum", str(cfg.time_quantum) if result.algorithm_key == "rr" else "n/a")]
    if result.algorithm_key == "mlfq":
        rows.append(("MLFQ queues", cfg.mlfq_text()))
    rows.append(("Priority order", cfg.priority_order.label))
    if result.algorithm_key in ("priority_np", "priority_p"):
        rows.append(("Aging", cfg.aging_rule() or "Off"))
    rows.append(("Context-switch overhead",
                 f"{cfg.context_switch_cost} unit(s)" if cfg.context_switch_enabled else "Disabled"))
    return rows


def export_metrics_csv(result: ScheduleResult, path: str | Path) -> None:
    m = result.metrics
    with _open_csv(path) as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for name, value in _settings_rows(result):
            writer.writerow([name, value])
        rows = [("Average waiting time", f"{m.avg_waiting_time:.4f}"),
                ("Average turnaround time", f"{m.avg_turnaround_time:.4f}"),
                ("Average response time", f"{m.avg_response_time:.4f}"),
                ("CPU utilization (%)", f"{m.cpu_utilization:.4f}"),
                ("Throughput (processes/unit)", f"{m.throughput:.6f}"),
                ("Total time", m.total_time), ("Busy time", m.busy_time),
                ("Idle time", m.idle_time), ("Context-switch overhead time", m.overhead_time),
                ("Context switches", m.context_switches), ("Processes", m.process_count),
                ("Max waiting time", m.max_waiting_time),
                ("Waiting time standard deviation", f"{m.waiting_time_stdev:.4f}"),
                ("Average normalized turnaround (TAT/BT)", f"{m.avg_normalized_turnaround:.4f}"),
                ("Max normalized turnaround (TAT/BT)", f"{m.max_normalized_turnaround:.4f}"),
                ("Jain's fairness index", f"{m.jain_fairness:.4f}")]
        writer.writerows(rows)


def export_timeline_csv(result: ScheduleResult, path: str | Path) -> None:
    with _open_csv(path) as handle:
        writer = csv.writer(handle)
        writer.writerow(["kind", "pid", "start", "end", "duration", "from_pid", "to_pid"])
        for s in result.segments:
            writer.writerow([s.kind.value, s.pid or "", s.start, s.end, s.duration,
                             s.from_pid or "", s.to_pid or ""])


def export_comparison_csv(labels: Sequence[str], metrics: Sequence[Metrics],
                          path: str | Path) -> None:
    with _open_csv(path) as handle:
        writer = csv.writer(handle)
        definitions = METRIC_DEFINITIONS + FAIRNESS_DEFINITIONS
        writer.writerow(["algorithm"] + [label for _a, label, _u, _l in definitions]
                        + ["Total time", "Idle time", "Overhead time"])
        for label, m in zip(labels, metrics):
            writer.writerow([label] + [f"{getattr(m, attr):.4f}" if isinstance(getattr(m, attr), float)
                                       else getattr(m, attr)
                                       for attr, _l, _u, _b in definitions]
                            + [m.total_time, m.idle_time, m.overhead_time])


# --------------------------------------------------------------------------- PDF

def _figure_png(draw, width_in: float, height_in: float) -> io.BytesIO:
    fig = Figure(figsize=(width_in, height_in), dpi=180, layout="constrained")
    fig.set_facecolor("#ffffff")
    FigureCanvasAgg(fig)
    draw(fig)
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", facecolor="#ffffff")
    buffer.seek(0)
    return buffer


def gantt_png(result: ScheduleResult, width_in: float = 7.2, flagged=(),
              flag_label: str = "Waited unusually long") -> tuple[io.BytesIO, float]:
    rows = 1 + (len(result.processes) if len(result.processes) <= 20 else 0)
    height_in = 1.3 + 0.3 * rows

    def draw(fig: Figure) -> None:
        ax = fig.add_subplot(111)
        art = draw_gantt(ax, result, LIGHT_CHART, show_time_labels=True,
                         show_process_rows=rows > 1, font_size=7.5, flagged=flagged,
                         flag_label=flag_label)
        fig.canvas.draw()
        update_label_visibility(ax, art)

    return _figure_png(draw, width_in, height_in), height_in


def _table(data: list[list], col_widths=None, header=True, zebra=True,
           font_size: float = 8.5) -> Table:
    table = Table(data, colWidths=col_widths, repeatRows=1 if header else 0)
    style = [("FONT", (0, 0), (-1, -1), fonts.REGULAR, font_size),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
             ("LINEBELOW", (0, 0), (-1, -1), 0.25, colors.HexColor("#d9dde3"))]
    if header:
        style += [("FONT", (0, 0), (-1, 0), fonts.BOLD, font_size),
                  ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef3fb")),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#1b3d6d"))]
    if zebra:
        for i in range(1 if header else 0, len(data)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f7f8fa")))
    table.setStyle(TableStyle(style))
    return table


def _pid_list(pids, limit: int = 3) -> str:
    """Short plain-text list for a table cell ("P3, P7 +2 more")."""
    ordered = sorted(pids, key=natural_key)
    if not ordered:
        return "none"
    more = len(ordered) - limit
    return ", ".join(ordered[:limit]) + (f" +{more} more" if more > 0 else "")


def export_pdf_report(result: ScheduleResult, path: str | Path,
                      generated_at: datetime | None = None, starvation_setting: int = 0) -> None:
    """Write a formatted simulation report to ``path``.

    ``starvation_setting``: threshold for flagging long waits (0 = twice the average wait).
    """
    generated_at = generated_at or datetime.now()
    fonts.register_fonts()  # Unicode font: the formulas use Σ, − and →
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=styles["Title"], fontName=fonts.BOLD, fontSize=20,
                        alignment=TA_LEFT,
                        textColor=colors.HexColor("#0f2a4f"), spaceAfter=4)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontName=fonts.BOLD, fontSize=12.5,
                        textColor=colors.HexColor("#1b64be"), spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle("body", parent=styles["BodyText"], fontName=fonts.REGULAR,
                          fontSize=9.5, leading=13)
    small = ParagraphStyle("small", parent=body, fontSize=8, textColor=colors.HexColor("#666666"))
    m = result.metrics
    info = ALGORITHMS.get(result.algorithm_key)
    threshold = starvation_threshold([r.waiting_time for r in result.process_results],
                                     starvation_setting)
    flagged = set(starving_processes(result.process_results, threshold))

    heading = [Paragraph(PROJECT_TITLE, h1), Paragraph("Simulation report", small)]
    logo = branding.logo_image(1.5 * cm)
    if logo is not None:  # logo beside the title
        header = Table([[logo, heading]], colWidths=[1.9 * cm, None])
        header.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                                    ("TOPPADDING", (0, 0), (-1, -1), 0)]))
        heading = [header]
    story: list = [
        *heading,
        Spacer(1, 10),
        _table([["Simulation date", generated_at.strftime("%Y-%m-%d %H:%M")]]
               + [[k, v] for k, v in _settings_rows(result)]
               + [["Scheduling type", ("Preemptive" if info.preemptive else "Non-preemptive")
                   if info else "—"]],
               col_widths=[5 * cm, 11 * cm], header=False, zebra=False),
    ]

    story.append(Paragraph("Process input", h2))
    story.append(_table([["PID", "Name", "Arrival", "Burst", "Priority"]] +
                        [[p.pid, p.name or "—", p.arrival_time, p.burst_time, p.priority]
                         for p in result.processes],
                        col_widths=[2.5 * cm, 5 * cm, 2.5 * cm, 2.5 * cm, 2.5 * cm]))

    png, height_in = gantt_png(result, flagged=flagged,
                               flag_label=f"Waited longer than {threshold:.2f} units")
    story.append(KeepTogether([Paragraph("Gantt chart", h2),
                               Image(png, width=17 * cm, height=17 * cm * height_in / 7.2),
                               Paragraph("Top row: CPU timeline (hatched = idle, crossed = "
                                         "context-switch overhead). Rows below: each process "
                                         "(thin line = waiting in the ready queue; ⚠ and a thick "
                                         "line = possible starvation).", small)]))

    story.append(Paragraph("Performance metrics", h2))
    metric_rows = [["Metric", "Value", "Formula"],
                   ["Average waiting time", f"{m.avg_waiting_time:.2f}", "Σ(TAT − BT) / n"],
                   ["Average turnaround time", f"{m.avg_turnaround_time:.2f}", "Σ(CT − AT) / n"],
                   ["Average response time", f"{m.avg_response_time:.2f}",
                    "Σ(first start − AT) / n"],
                   ["CPU utilization", f"{m.cpu_utilization:.2f}%", "busy time / total time × 100"],
                   ["Throughput", f"{m.throughput:.4f} proc/unit", "n / total time"],
                   ["Total time", str(m.total_time), "completion of last process"],
                   ["Idle time", str(m.idle_time), "time with no ready process"],
                   ["Context switches", str(m.context_switches), "process → different process"],
                   ["Switch overhead time", str(m.overhead_time), "switches × cost"]]
    story.append(_table(metric_rows, col_widths=[5.5 * cm, 4 * cm, 6.5 * cm]))

    story.append(Paragraph("Fairness and starvation", h2))
    fairness_rows = [["Measure", "Value", "Meaning"],
                     ["Longest waiting time", str(m.max_waiting_time), "worst-off process"],
                     ["Waiting time std dev", f"{m.waiting_time_stdev:.2f}",
                      "0 = everyone waited equally"],
                     ["Avg normalized turnaround", f"{m.avg_normalized_turnaround:.2f}×",
                      "TAT ÷ burst (1 = never waited)"],
                     ["Max normalized turnaround", f"{m.max_normalized_turnaround:.2f}×",
                      "the most slowed-down process"],
                     ["Jain's fairness index", f"{m.jain_fairness:.3f}",
                      "(Σx)² / (n·Σx²), x = burst ÷ TAT; 1 = equal"],
                     ["Possible starvation", _pid_list(flagged),
                      f"waited > {threshold_text(threshold, starvation_setting)}"]]
    story.append(_table(fairness_rows, col_widths=[4.6 * cm, 3.4 * cm, 8.0 * cm]))

    story.append(Paragraph("Per-process results", h2))
    story.append(_table([["PID", "Arrival", "Burst", "Priority", "First start", "Completion",
                          "Turnaround", "Waiting", "Response", "TAT÷BT"]] +
                        [[r.pid, r.arrival_time, r.burst_time, r.priority, r.first_start_time,
                          r.completion_time, r.turnaround_time,
                          f"⚠ {r.waiting_time}" if r.pid in flagged else r.waiting_time,
                          r.response_time, f"{r.normalized_turnaround:.2f}"]
                         for r in result.process_results],
                        col_widths=[c * cm for c in (1.5, 1.5, 1.3, 1.6, 1.9, 2.0, 2.0, 1.7,
                                                     1.8, 1.7)],
                        font_size=8))

    def draw_charts(fig: Figure) -> None:
        ax1, ax2 = fig.subplots(2, 1, height_ratios=[3, 1.2])
        draw_process_times(ax1, result, LIGHT_CHART, font_size=7.5)
        draw_cpu_breakdown(ax2, m, LIGHT_CHART, font_size=7.5)

    if len(result.processes) <= 40:
        story.append(KeepTogether([
            Paragraph("Charts", h2),
            Image(_figure_png(draw_charts, 7.2, 5.4), width=17 * cm, height=17 * cm * 5.4 / 7.2)]))

    story.append(Paragraph("Summary and observations", h2))
    for note in observations(result, starvation_setting):
        story.append(Paragraph(f"• {escape(note)}", body))  # notes contain user PIDs
    story.append(Spacer(1, 10))
    story.append(Paragraph(
        "This report was produced by an educational simulator. Context-switch cost is a "
        "configurable simulation parameter; the simulator does not measure or modify the "
        "Windows CPU scheduler.", small))

    def footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont(fonts.REGULAR, 7.5)
        canvas.setFillColor(colors.HexColor("#888888"))
        canvas.drawString(2 * cm, 1.2 * cm, f"{PROJECT_TITLE} — {result.algorithm_name}")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()

    try:
        doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                                topMargin=1.8 * cm, bottomMargin=2 * cm,
                                title=f"{PROJECT_TITLE} report", author=PROJECT_TITLE)
        doc.build(story, onFirstPage=footer, onLaterPages=footer)
    except OSError as exc:
        raise ExportError(f"Cannot write '{path}': {exc.strerror or exc}") from exc

"""Performance charts drawn on plain Matplotlib Axes (shared by GUI and PDF export).

Conventions: one value axis per chart (never dual axes), recessive grid,
colour follows the entity (process or algorithm) in a fixed slot order,
direct labels only where they help, legends only for >= 2 series.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Sequence

from matplotlib.axes import Axes
from matplotlib.collections import PolyCollection
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import MaxNLocator
from matplotlib.transforms import blended_transform_factory

from core.metrics import METRIC_DEFINITIONS, Metrics, format_metric
from core.models import Process, ScheduleResult, natural_key
import visualization.mpl_setup  # noqa: F401  (chart fonts)
from visualization.chart_theme import ChartTheme, ProcessColorMap

if TYPE_CHECKING:  # pragma: no cover
    from core.sweep import QuantumSweep


def style_axes(ax: Axes, theme: ChartTheme, *, grid_axis: str = "y", font_size: float = 8.5,
               title: str | None = None) -> None:
    ax.set_facecolor(theme.surface)
    for name, spine in ax.spines.items():
        spine.set_visible(name in ("bottom", "left") if grid_axis == "x" else name == "bottom")
        spine.set_color(theme.axis)
    ax.tick_params(colors=theme.text_secondary, labelsize=font_size, length=0, pad=5)
    ax.grid(axis=grid_axis, color=theme.grid, linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, color=theme.text, fontsize=font_size + 1.5, loc="left", pad=8,
                     fontweight="bold")


def empty_message(ax: Axes, theme: ChartTheme, text: str) -> None:
    ax.clear()
    ax.set_facecolor(theme.surface)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.text(0.5, 0.5, text, ha="center", va="center", color=theme.text_secondary,
            fontsize=10, transform=ax.transAxes, wrap=True)


MAX_PID_TICKS = 40  # beyond this, every k-th PID is labelled (keeps large workloads fast)


def _ordered_results(result: ScheduleResult):
    return sorted(result.process_results, key=lambda r: natural_key(r.pid))


def _pid_ticks(ax: Axes, pids: Sequence[str]) -> None:
    """Label the x axis with PIDs, thinned out when there are too many to read."""
    step = max(1, -(-len(pids) // MAX_PID_TICKS))
    x = list(range(0, len(pids), step))
    ax.set_xticks(x)
    ax.set_xticklabels([pids[i] for i in x], rotation=0 if len(x) <= 12 else 90)


def _bar_edge(count: int) -> float:
    """Surface-coloured gap between bars; dropped when bars get too thin to show it."""
    return 1.5 if count <= 60 else 0.0


def _bars(ax: Axes, x: Sequence[float], heights: Sequence[float], colors, *,
          bottoms: Sequence[float] | None = None, width: float = 0.62, edgecolor: str = "none",
          linewidth: float = 0.0, zorder: float = 2) -> PolyCollection:
    """Vertical bars as ONE collection (``ax.bar`` adds a patch per bar, which is slow for
    hundreds of processes). ``colors`` is one colour or one per bar."""
    bottoms = bottoms or [0] * len(heights)
    half = width / 2
    verts = [[(xi - half, b), (xi - half, b + h), (xi + half, b + h), (xi + half, b)]
             for xi, h, b in zip(x, heights, bottoms)]
    bars = PolyCollection(verts, facecolors=colors, edgecolors=edgecolor, linewidths=linewidth,
                          zorder=zorder)
    bars.sticky_edges.y.append(0)  # like ax.bar: no margin below the baseline
    ax.add_collection(bars, autolim=True)
    ax.autoscale_view()
    return bars


def draw_process_times(ax: Axes, result: ScheduleResult, theme: ChartTheme,
                       font_size: float = 8.5,
                       title: str | None = "Turnaround time = execution + waiting (per process)"
                       ) -> None:
    """Stacked bar per process: execution (burst) + waiting = turnaround time."""
    ax.clear()
    rows = _ordered_results(result)
    colors = ProcessColorMap(result.processes, theme)
    x = list(range(len(rows)))
    bursts = [r.burst_time for r in rows]
    waits = [r.waiting_time for r in rows]
    edge = _bar_edge(len(rows))
    bar_colors = [colors.color(r.pid) for r in rows]
    _bars(ax, x, bursts, bar_colors, edgecolor=theme.surface, linewidth=edge)
    _bars(ax, x, waits, theme.waiting, bottoms=bursts, edgecolor=theme.surface, linewidth=edge)
    if len(rows) <= 16:
        for xi, r in zip(x, rows):
            ax.text(xi, r.turnaround_time, f"{r.turnaround_time}", ha="center", va="bottom",
                    fontsize=font_size - 0.5, color=theme.text, fontweight="bold")
    style_axes(ax, theme, font_size=font_size, title=title)
    _pid_ticks(ax, [r.pid for r in rows])
    ax.set_ylabel("Time units", color=theme.text_secondary, fontsize=font_size)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    ax.margins(y=0.12)
    handles = [Patch(facecolor=bar_colors[0] if bar_colors else theme.accent,
                     label="Execution (burst time)"),
               Patch(facecolor=theme.waiting, label="Waiting time")]
    ax.legend(handles=handles, frameon=False, fontsize=font_size,
              labelcolor=theme.text_secondary, loc="upper left", bbox_to_anchor=(0, 1.0), ncol=2)


def draw_response_times(ax: Axes, result: ScheduleResult, theme: ChartTheme,
                        font_size: float = 8.5,
                        title: str | None = "Response time per process") -> None:
    ax.clear()
    rows = _ordered_results(result)
    colors = ProcessColorMap(result.processes, theme)
    x = list(range(len(rows)))
    _bars(ax, x, [r.response_time for r in rows], [colors.color(r.pid) for r in rows],
          edgecolor=theme.surface, linewidth=_bar_edge(len(rows)))
    style_axes(ax, theme, font_size=font_size, title=title)
    _pid_ticks(ax, [r.pid for r in rows])
    ax.set_ylabel("Time units", color=theme.text_secondary, fontsize=font_size)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    if len(rows) <= 16:
        for xi, r in zip(x, rows):
            ax.text(xi, r.response_time, f"{r.response_time}", ha="center", va="bottom",
                    fontsize=font_size - 0.5, color=theme.text)
    ax.margins(y=0.15)


def draw_cpu_breakdown(ax: Axes, metrics: Metrics, theme: ChartTheme,
                       font_size: float = 8.5, show_title: bool = True) -> None:
    """100% horizontal bar: busy (useful work) vs context-switch overhead vs idle."""
    ax.clear()
    total = max(metrics.total_time, 1)
    parts = [("Busy (process execution)", metrics.busy_time, theme.accent, None, "#ffffff"),
             ("Context-switch overhead", metrics.overhead_time, theme.switch, "xx", theme.text),
             ("Idle", metrics.idle_time, theme.idle, "///", theme.text)]
    left = 0.0
    for name, value, color, hatch, ink in parts:
        share = value / total * 100
        if value <= 0:
            continue
        ax.barh([0], [share], left=left, height=0.5, color=color, hatch=hatch,
                edgecolor=theme.surface, linewidth=2, label=f"{name}: {value} ({share:.1f}%)")
        if share >= 9:
            box = dict(facecolor=theme.surface, edgecolor="none", pad=2.0) if hatch else None
            ax.text(left + share / 2, 0, f"{share:.1f}%", ha="center", va="center",
                    fontsize=font_size, color=ink if not hatch else theme.text,
                    fontweight="bold", bbox=box)
        left += share
    style_axes(ax, theme, grid_axis="x", font_size=font_size,
               title=f"CPU time breakdown (total {metrics.total_time} units)" if show_title else None)
    ax.set_xlim(0, 100)
    ax.set_yticks([])
    ax.set_xlabel("% of total time", color=theme.text_secondary, fontsize=font_size)
    # One column to the right of the bar: fits narrow cards as well as the full-width PDF.
    ax.legend(frameon=False, fontsize=font_size, labelcolor=theme.text_secondary,
              loc="center left", bbox_to_anchor=(1.02, 0.5), ncol=1, handlelength=1.6)


def draw_metric_comparison(fig: Figure, labels: Sequence[str], metrics: Sequence[Metrics],
                           theme: ChartTheme, winners: dict[str, set[int]] | None = None,
                           font_size: float = 8.0, ncols: int = 3,
                           definitions: Sequence[tuple[str, str, str, bool]] = METRIC_DEFINITIONS
                           ) -> None:
    """Small multiples: one bar chart per metric, one bar per algorithm/run.

    ``winners`` maps metric attribute -> indexes of the best entries (marked with ★).
    """
    fig.clear()
    fig.set_facecolor(theme.surface)
    n = len(definitions)
    nrows = (n + ncols - 1) // ncols
    colors = [theme.color_for_index(i) for i in range(len(labels))]
    for i, (attr, title, unit, lower_better) in enumerate(definitions):
        ax = fig.add_subplot(nrows, ncols, i + 1)
        values = [getattr(m, attr) for m in metrics]
        x = list(range(len(values)))
        best = (winners or {}).get(attr, set())
        ax.bar(x, values, width=0.66, color=colors, edgecolor=theme.surface, linewidth=1.5,
               zorder=2)
        direction = "lower is better" if lower_better else "higher is better"
        style_axes(ax, theme, font_size=font_size, title=f"{title}  ({direction})")
        ax.set_xticks(x)
        ax.set_xticklabels(labels, rotation=35 if len(labels) > 3 else 0, ha="right"
                           if len(labels) > 3 else "center", fontsize=font_size - 0.5)
        top = max(values) if values and max(values) > 0 else 1
        for xi, v in zip(x, values):
            mark = "★ " if xi in best else ""
            ax.text(xi, v + top * 0.02, mark + format_metric(attr, v), ha="center",
                    va="bottom", fontsize=font_size - 1,
                    color=theme.text if xi in best else theme.text_secondary,
                    fontweight="bold" if xi in best else "normal")
        ax.set_ylim(0, top * 1.22)
        if attr in ("context_switches", "max_waiting_time"):
            ax.yaxis.set_major_locator(MaxNLocator(integer=True))


def draw_history_trend(ax: Axes, run_labels: Sequence[str], avg_wt: Sequence[float],
                       avg_tat: Sequence[float], theme: ChartTheme,
                       font_size: float = 8.5) -> None:
    """Average waiting vs turnaround time across recent runs (same unit, one axis)."""
    ax.clear()
    if not run_labels:
        empty_message(ax, theme, "Run a simulation to see the performance trend.")
        return
    x = list(range(len(run_labels)))
    ax.plot(x, avg_tat, color=theme.color_for_index(0), linewidth=2, marker="o", markersize=6,
            markeredgecolor=theme.surface, markeredgewidth=2, label="Avg turnaround time",
            zorder=3)
    ax.plot(x, avg_wt, color=theme.color_for_index(1), linewidth=2, marker="o", markersize=6,
            markeredgecolor=theme.surface, markeredgewidth=2, label="Avg waiting time", zorder=3)
    style_axes(ax, theme, font_size=font_size)
    ax.set_xticks(x)
    ax.set_xticklabels(run_labels, rotation=30 if len(x) > 5 else 0,
                       ha="right" if len(x) > 5 else "center")
    ax.set_ylabel("Time units", color=theme.text_secondary, fontsize=font_size)
    top = max(list(avg_wt) + list(avg_tat) + [1])
    ax.set_ylim(0, top * 1.3)  # headroom so the legend never covers a data point
    ax.margins(x=0.08)
    ax.legend(frameon=False, fontsize=font_size, labelcolor=theme.text_secondary,
              loc="upper left", ncol=2)


def draw_process_distribution(ax: Axes, processes: Sequence[Process], theme: ChartTheme,
                              font_size: float = 8.5) -> None:
    """Burst time per process (bars) for small workloads, histogram for large ones."""
    ax.clear()
    if not processes:
        empty_message(ax, theme, "No processes yet — add some in Process Manager.")
        return
    ordered = sorted(processes, key=lambda p: natural_key(p.pid))
    if len(ordered) <= 20:
        colors = ProcessColorMap(ordered, theme)
        y = list(range(len(ordered)))
        ax.barh(y, [p.burst_time for p in ordered], height=0.62,
                color=[colors.color(p.pid) for p in ordered], edgecolor=theme.surface,
                linewidth=1.5, zorder=2)
        for yi, p in zip(y, ordered):
            ax.text(p.burst_time, yi, f"  {p.burst_time}", va="center", ha="left",
                    fontsize=font_size - 0.5, color=theme.text_secondary)
        style_axes(ax, theme, grid_axis="x", font_size=font_size)
        ax.set_yticks(y)
        ax.set_yticklabels([p.pid for p in ordered])
        ax.invert_yaxis()
        ax.set_xlabel("Burst time (units)", color=theme.text_secondary, fontsize=font_size)
        ax.xaxis.set_major_locator(MaxNLocator(integer=True))
        ax.margins(x=0.12)
    else:
        bursts = [p.burst_time for p in ordered]
        bins = min(20, max(5, len(set(bursts))))
        ax.hist(bursts, bins=bins, color=theme.accent, edgecolor=theme.surface, linewidth=1.5,
                zorder=2)
        style_axes(ax, theme, font_size=font_size)
        ax.set_xlabel("Burst time (units)", color=theme.text_secondary, fontsize=font_size)
        ax.set_ylabel("Processes", color=theme.text_secondary, fontsize=font_size)
        ax.yaxis.set_major_locator(MaxNLocator(integer=True))


def draw_quantum_sweep(fig: Figure, sweep: "QuantumSweep", theme: ChartTheme,
                       current_quantum: int | None = None, font_size: float = 8.5) -> None:
    """Round Robin quantum sweep as two aligned charts sharing the quantum axis.

    Top: average waiting, turnaround and response time (one unit, one axis).
    Bottom: number of context switches. Vertical guides mark the knee of the switch
    curve, the 80 % rule of thumb and the quantum currently set.
    """
    fig.clear()
    fig.set_facecolor(theme.surface)
    top, bottom = fig.subplots(2, 1, sharex=True, height_ratios=[3, 2])
    q = [p.quantum for p in sweep.points]
    markers = len(q) <= 24
    series = [("Avg turnaround", [p.avg_turnaround_time for p in sweep.points]),
              ("Avg waiting", [p.avg_waiting_time for p in sweep.points]),
              ("Avg response", [p.avg_response_time for p in sweep.points])]
    for index, (name, values) in enumerate(series):
        top.plot(q, values, color=theme.color_for_index(index), linewidth=2, label=name,
                 marker="o" if markers else None, markersize=5, markeredgecolor=theme.surface,
                 markeredgewidth=1.5, zorder=3)
    style_axes(top, theme, font_size=font_size)
    top.set_ylabel("Time units", color=theme.text_secondary, fontsize=font_size)
    highest = max([max(values) for _name, values in series] + [1])
    top.set_ylim(0, highest * 1.35)  # headroom: the legend never covers a line
    legend = top.legend(fontsize=font_size, labelcolor=theme.text_secondary, loc="upper left",
                        ncol=3, frameon=True, facecolor=theme.surface, edgecolor="none",
                        framealpha=1.0)
    legend.set_zorder(5)  # above the guide lines

    switches = [p.context_switches for p in sweep.points]
    bottom.plot(q, switches, color=theme.text_secondary, linewidth=2,
                marker="o" if markers else None, markersize=5, markeredgecolor=theme.surface,
                markeredgewidth=1.5, zorder=3)
    style_axes(bottom, theme, font_size=font_size)
    bottom.set_ylabel("Context switches", color=theme.text_secondary, fontsize=font_size)
    bottom.set_xlabel("Time quantum", color=theme.text_secondary, fontsize=font_size)
    bottom.yaxis.set_major_locator(MaxNLocator(integer=True))
    bottom.set_ylim(0, max(switches + [1]) * 1.15)
    if q and q[-1] / max(q[0], 1) > 60:
        bottom.set_xscale("log")
    else:
        bottom.xaxis.set_major_locator(MaxNLocator(integer=True))

    guides: dict[int, list[str]] = {}
    for value, name in ((sweep.knee, "knee"), (sweep.rule_of_thumb, "80 % rule"),
                        (current_quantum, "current")):
        if value is not None and q and q[0] <= value <= q[-1]:
            guides.setdefault(value, []).append(name)
    styles = {"knee": "--", "80 % rule": "-.", "current": ":"}
    label_transform = blended_transform_factory(top.transData, top.transAxes)
    for value, names in sorted(guides.items()):
        for ax in (top, bottom):
            ax.axvline(value, color=theme.text, linewidth=1.2, linestyle=styles[names[0]],
                       alpha=0.75, zorder=2)
        top.text(value, 1.0, f" {' · '.join(names)} q={value}", transform=label_transform,
                 ha="left", va="bottom", fontsize=font_size - 0.5, color=theme.text,
                 clip_on=False)


def draw_waiting_comparison(ax: Axes, before: ScheduleResult, after: ScheduleResult,
                            theme: ChartTheme, threshold: float | None = None,
                            labels: tuple[str, str] = ("Without aging", "With aging"),
                            font_size: float = 8.5) -> None:
    """Waiting time per process for two runs of the same workload (grouped bars)."""
    ax.clear()
    rows_a = {r.pid: r for r in before.process_results}
    rows_b = {r.pid: r for r in after.process_results}
    pids = sorted(rows_a, key=natural_key)
    x = list(range(len(pids)))
    width = 0.38
    edge = _bar_edge(2 * len(pids))
    for offset, rows, name, slot in ((-width / 2, rows_a, labels[0], 0),
                                     (width / 2, rows_b, labels[1], 1)):
        values = [rows[pid].waiting_time for pid in pids]
        _bars(ax, [xi + offset for xi in x], values, theme.color_for_index(slot), width=width,
              edgecolor=theme.surface, linewidth=edge)
        if len(pids) <= 12:
            for xi, v in zip(x, values):
                ax.text(xi + offset, v, f"{v}", ha="center", va="bottom",
                        fontsize=font_size - 1, color=theme.text_secondary)
    style_axes(ax, theme, font_size=font_size)
    _pid_ticks(ax, pids)
    ax.set_ylabel("Waiting time (units)", color=theme.text_secondary, fontsize=font_size)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True))
    handles = [Patch(facecolor=theme.color_for_index(0), label=labels[0]),
               Patch(facecolor=theme.color_for_index(1), label=labels[1])]
    if threshold is not None and threshold > 0:
        ax.axhline(threshold, color=theme.warning, linewidth=2, linestyle="--", zorder=4)
        handles.append(Line2D([], [], color=theme.warning, linewidth=2, linestyle="--",
                              label=f"⚠ starvation threshold ({threshold:.2f})"))
    top = max([r.waiting_time for r in before.process_results + after.process_results]
              + [threshold or 0, 1])
    ax.set_ylim(0, top * 1.3)
    ax.legend(handles=handles, frameon=False, fontsize=font_size,
              labelcolor=theme.text_secondary, loc="upper left", ncol=len(handles))

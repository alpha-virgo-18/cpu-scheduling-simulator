"""Gantt chart drawing on a plain Matplotlib Axes (shared by the GUI and PDF reports).

Layout: the top row ("CPU") is the classic single-line Gantt chart of what the
CPU executes, including idle time and context-switch overhead. Optional rows
below show each process: thin line = in the system but not running (Ready),
solid bars = running, tick = arrival. Identity is carried by the row position
and a direct PID label, colour is secondary.

Processes flagged as possibly starving get a "⚠" before their row name and a thicker
waiting line in the warning (status) colour, explained in the legend. For MLFQ runs the
hover text names the queue level a process was running in.

Performance: bars are drawn as one collection per colour (not one patch per
segment), and segment / time labels are created only for what is visible at the
current zoom level. A Round Robin run with tens of thousands of time slices
therefore draws in about the same time as a small one.
"""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
from typing import Collection

from matplotlib.axes import Axes
from matplotlib.collections import LineCollection, PolyCollection
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle
from matplotlib.ticker import MaxNLocator

from core.models import ExecutionSegment, ProcessResult, ScheduleResult, SegmentKind, natural_key
import visualization.mpl_setup  # noqa: F401  (chart fonts)
from visualization.chart_theme import ChartTheme, ProcessColorMap

CPU_ROW = 0
CPU_HEIGHT = 0.72
PROCESS_HEIGHT = 0.5
MIN_TIME_LABEL_GAP_PX = 20
# Hatching is ~5x slower to render. Beyond this many idle / switch blocks they are only a
# few pixels wide anyway, so they are drawn in their solid colour instead.
MAX_HATCHED_BLOCKS = 300


@dataclass
class GanttArtists:
    """Data and handles needed for interactivity (hover, labels, playback cursor)."""

    total_time: int = 0
    row_names: list[str] = field(default_factory=list)
    theme: ChartTheme | None = None
    colors: ProcessColorMap | None = None
    font_size: float = 8.5
    # Segments per row, sorted by start time (row 0 = CPU timeline).
    row_segments: dict[int, list[ExecutionSegment]] = field(default_factory=dict)
    row_starts: dict[int, list[int]] = field(default_factory=dict)
    # Process rows: time in the system (arrival -> completion), shown on hover.
    row_spans: dict[int, ProcessResult] = field(default_factory=dict)
    boundaries: list[int] = field(default_factory=list)  # time-label positions (empty = off)
    # Labels currently on the axes (rebuilt by update_label_visibility).
    bar_labels: list[tuple[object, int, int]] = field(default_factory=list)  # (text, start, end)
    time_labels: list[tuple[object, int]] = field(default_factory=list)  # (text, time)
    cursor: object | None = None
    fog: object | None = None
    # MLFQ: per process, the times it was placed in a queue and the level (for hover text).
    levels: dict[str, tuple[list[int], list[int]]] = field(default_factory=dict)
    flagged: frozenset = frozenset()


def _mlfq_levels(result: ScheduleResult) -> dict[str, tuple[list[int], list[int]]]:
    levels: dict[str, tuple[list[int], list[int]]] = {}
    for event in result.trace:
        times, values = levels.setdefault(event.pid, ([], []))
        times.append(event.time)
        values.append(event.level)
    return levels


def _level_at(art: "GanttArtists", pid: str, t: float) -> int | None:
    if pid not in art.levels:
        return None
    times, values = art.levels[pid]
    index = bisect_right(times, t) - 1
    return values[index] if index >= 0 else None


def _describe(seg: ExecutionSegment, level: int | None = None) -> str:
    span = f"t = {seg.start} → {seg.end}  ({seg.duration} unit{'s' if seg.duration != 1 else ''})"
    if seg.kind is SegmentKind.PROCESS:
        where = f" in queue Q{level}" if level is not None else ""
        return f"{seg.pid} running{where}\n{span}"
    if seg.kind is SegmentKind.IDLE:
        return f"CPU idle\n{span}"
    return f"Context switch {seg.from_pid} → {seg.to_pid}\n{span}\n(dispatcher overhead, not useful work)"


def _describe_span(r: ProcessResult, flagged: bool = False) -> str:
    text = (f"{r.pid}: arrived {r.arrival_time}, completed {r.completion_time}\n"
            f"waiting {r.waiting_time}, turnaround {r.turnaround_time}, "
            f"response {r.response_time}")
    return text + ("\n⚠ waited unusually long (possible starvation)" if flagged else "")


def _bar_text(seg: ExecutionSegment, art: GanttArtists) -> tuple[str, str]:
    """(label text, ink colour) for a CPU-row segment."""
    theme = art.theme
    if seg.kind is SegmentKind.PROCESS:
        return seg.pid, art.colors.ink(seg.pid)
    if seg.kind is SegmentKind.IDLE:
        return "Idle", theme.text_secondary
    return "CS", "#ffffff" if theme.name == "dark" else "#191919"


def _span_bars(ax: Axes, spans: list[tuple[int, int]], y: float, height: float, *,
               facecolors, edgecolor: str, linewidth: float, zorder: float,
               hatch: str | None = None) -> None:
    """Add horizontal bars (start, duration) as a single collection (fast for many bars).

    Axis limits are set explicitly by draw_gantt, so no autoscaling is needed here.
    """
    if not spans:
        return
    verts = [[(x, y), (x, y + height), (x + w, y + height), (x + w, y)] for x, w in spans]
    ax.add_collection(PolyCollection(verts, facecolors=facecolors, edgecolors=edgecolor,
                                     linewidths=linewidth, hatch=hatch, zorder=zorder),
                      autolim=False)


def draw_gantt(ax: Axes, result: ScheduleResult, theme: ChartTheme, *,
               show_time_labels: bool = True, show_process_rows: bool = True,
               font_size: float = 8.5, flagged: Collection[str] = (),
               flag_label: str = "Waited unusually long") -> GanttArtists:
    """Draw the Gantt chart for ``result`` on ``ax`` and return interactive handles.

    ``flagged``: PIDs to mark as possibly starving (explained by ``flag_label``).
    """
    ax.clear()
    colors = ProcessColorMap(result.processes, theme)
    ordered = sorted(result.processes, key=lambda p: natural_key(p.pid))
    flagged = frozenset(flagged) & {p.pid for p in ordered}
    pids = [p.pid for p in ordered] if show_process_rows else []
    rows = ["CPU"] + pids
    row_of = {pid: i + 1 for i, pid in enumerate(pids)}
    total = max(result.total_time, 1)
    art = GanttArtists(total_time=result.total_time, row_names=rows, theme=theme,
                       colors=colors, font_size=font_size, levels=_mlfq_levels(result),
                       flagged=flagged)
    ax.set_facecolor(theme.surface)

    # ---- CPU row: one collection for all process bars (colour per bar), one per hatch kind
    cpu_y = CPU_ROW - CPU_HEIGHT / 2
    process_spans: list[tuple[int, int]] = []
    process_colors: list[str] = []
    idle: list[tuple[int, int]] = []
    switches: list[tuple[int, int]] = []
    for seg in result.segments:
        span = (seg.start, seg.duration)
        if seg.kind is SegmentKind.PROCESS:
            process_spans.append(span)
            process_colors.append(colors.color(seg.pid))
        elif seg.kind is SegmentKind.IDLE:
            idle.append(span)
        else:
            switches.append(span)
    _span_bars(ax, process_spans, cpu_y, CPU_HEIGHT, facecolors=process_colors,
               edgecolor=theme.surface, linewidth=1.2, zorder=2)
    hatches = {"idle": "///" if len(idle) <= MAX_HATCHED_BLOCKS else None,
               "switch": "xx" if len(switches) <= MAX_HATCHED_BLOCKS else None}
    for spans, face, hatch, hatch_ink in (
            (idle, theme.idle, hatches["idle"], theme.idle_hatch),
            (switches, theme.switch, hatches["switch"], theme.switch_hatch)):
        _span_bars(ax, spans, cpu_y, CPU_HEIGHT, facecolors=face, edgecolor=hatch_ink,
                   linewidth=0, hatch=hatch, zorder=2)
        # crisp outline in the surface colour so neighbours stay separated
        _span_bars(ax, spans, cpu_y, CPU_HEIGHT, facecolors="none", edgecolor=theme.surface,
                   linewidth=1.2, zorder=3)
    art.row_segments[CPU_ROW] = list(result.segments)

    # ---- process rows
    if show_process_rows:
        waiting_lines, flagged_lines = [], []
        arrivals_x, arrivals_y = [], []
        for r in result.process_results:
            row = row_of[r.pid]
            (flagged_lines if r.pid in flagged else waiting_lines).append(
                [(r.arrival_time, row), (r.completion_time, row)])
            arrivals_x.append(r.arrival_time)
            arrivals_y.append(row)
            art.row_spans[row] = r
            art.row_segments[row] = []
        verts, faces = [], []
        for seg in result.segments:
            if seg.kind is SegmentKind.PROCESS:
                row = row_of[seg.pid]
                art.row_segments[row].append(seg)
                y0, y1 = row - PROCESS_HEIGHT / 2, row + PROCESS_HEIGHT / 2
                verts.append([(seg.start, y0), (seg.start, y1), (seg.end, y1), (seg.end, y0)])
                faces.append(colors.color(seg.pid))
        if verts:
            ax.add_collection(PolyCollection(verts, facecolors=faces, edgecolors=theme.surface,
                                             linewidths=1.0, zorder=2), autolim=False)
        # Thin line = time in the system (arrival -> completion); bars sit on top of it.
        ax.add_collection(LineCollection(waiting_lines, colors=theme.waiting, linewidths=1.6,
                                         capstyle="butt", zorder=1), autolim=False)
        if flagged_lines:  # possibly starving: thicker line in the status colour
            ax.add_collection(LineCollection(flagged_lines, colors=theme.warning, linewidths=3.0,
                                             capstyle="butt", zorder=1), autolim=False)
        ax.plot(arrivals_x, arrivals_y, linestyle="none", marker="|", markersize=11,
                markeredgewidth=2, color=theme.text_secondary, zorder=3)
    for row, segs in art.row_segments.items():
        segs.sort(key=lambda s: s.start)
        art.row_starts[row] = [s.start for s in segs]

    if show_time_labels:  # textbook style boundary labels: 0 5 8 16 22
        art.boundaries = sorted({0} | {s.end for s in result.segments})

    # ---- axes styling: recessive grid, one axis, row names as tick labels
    ax.set_xlim(-total * 0.01, total * 1.01)
    ax.set_ylim(len(rows) - 0.4, -0.75)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([f"⚠ {name}" if name in flagged else name for name in rows],
                       fontsize=font_size + 0.5, color=theme.text)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True, nbins=16))
    ax.tick_params(axis="x", colors=theme.text_secondary, labelsize=font_size)
    ax.tick_params(axis="y", length=0, pad=8)
    ax.grid(axis="x", color=theme.grid, linewidth=0.8, zorder=0)
    ax.set_axisbelow(True)
    for name, spine in ax.spines.items():
        spine.set_visible(name == "bottom")
        spine.set_color(theme.axis)
    ax.set_xlabel("Time (units)", color=theme.text_secondary, fontsize=font_size)
    if show_process_rows and len(rows) > 1:
        ax.axhline(0.5, color=theme.grid, linewidth=1, zorder=0)

    handles = []
    if idle:
        handles.append(Patch(facecolor=theme.idle, edgecolor=theme.idle_hatch,
                             hatch=hatches["idle"], label="CPU idle"))
    if switches:
        handles.append(Patch(facecolor=theme.switch, edgecolor=theme.switch_hatch,
                             hatch=hatches["switch"], label="Context switch"))
    if show_process_rows and flagged:
        handles.append(Line2D([], [], color=theme.warning, linewidth=3.0,
                              label=f"⚠ {flag_label}"))
    if handles:
        legend = ax.legend(handles=handles, loc="lower right", bbox_to_anchor=(1.0, 1.0),
                           ncol=len(handles), frameon=False, fontsize=font_size,
                           labelcolor=theme.text_secondary, borderaxespad=0.2)
        legend.set_zorder(5)
    update_label_visibility(ax, art)
    return art


def update_label_visibility(ax: Axes, art: GanttArtists) -> None:
    """(Re)create the labels that fit at the current zoom level.

    Segment labels appear only where the bar is wide enough for the text; time labels
    are thinned to keep at least MIN_TIME_LABEL_GAP_PX between them. Only visible
    labels exist as artists, so the cost does not grow with the number of segments.
    """
    for text, *_rest in art.bar_labels + art.time_labels:
        text.remove()
    art.bar_labels, art.time_labels = [], []
    if art.theme is None:
        return
    x0, x1 = ax.get_xlim()
    px_per_unit = max(ax.bbox.width, 1) / max(x1 - x0, 1e-9)
    char_px = art.font_size * 0.82  # approximate width of a bold label character

    segs, starts = art.row_segments.get(CPU_ROW, []), art.row_starts.get(CPU_ROW, [])
    first = max(bisect_right(starts, x0) - 1, 0)
    last = bisect_left(starts, x1)
    min_units = 2 * char_px / px_per_unit  # nothing shorter than this can hold a label
    for seg in segs[first:last]:
        if seg.duration < min_units:
            continue
        text, ink = _bar_text(seg, art)
        if seg.duration * px_per_unit < len(text) * char_px + 6:
            continue
        label = ax.text(seg.start + seg.duration / 2, CPU_ROW, text, ha="center", va="center",
                        color=ink, fontsize=art.font_size, fontweight="bold", zorder=4,
                        clip_on=True)
        label.set_in_layout(False)
        art.bar_labels.append((label, seg.start, seg.end))

    if art.boundaries:
        lo = bisect_left(art.boundaries, x0)
        hi = bisect_right(art.boundaries, x1)
        min_gap_units = MIN_TIME_LABEL_GAP_PX / px_per_unit
        last_t = None
        y = CPU_ROW + CPU_HEIGHT / 2 + 0.12
        for t in art.boundaries[lo:hi]:
            if last_t is not None and t - last_t < min_gap_units:
                continue
            label = ax.text(t, y, str(t), ha="center", va="top", fontsize=art.font_size - 1,
                            color=art.theme.text_secondary, zorder=4, clip_on=True)
            label.set_in_layout(False)
            art.time_labels.append((label, t))
            last_t = t


def set_playback_time(ax: Axes, art: GanttArtists, theme: ChartTheme, t: int | None) -> None:
    """Show a time cursor and fade ("fog") the part of the timeline not yet executed."""
    if t is None:
        for artist in (art.cursor, art.fog):
            if artist is not None:
                artist.set_visible(False)
        return
    rows = max(len(art.row_names), 1)
    if art.fog is None:
        art.fog = Rectangle((t, -1), 0, rows + 2, facecolor=theme.surface, edgecolor="none",
                            alpha=theme.fog_alpha, zorder=6)
        ax.add_patch(art.fog)
        art.cursor = ax.axvline(t, color=theme.accent, linewidth=2, zorder=7)
    art.fog.set_x(t)
    art.fog.set_width(max(art.total_time - t, 0) + art.total_time * 0.02 + 1)
    art.fog.set_visible(True)
    art.cursor.set_xdata([t, t])
    art.cursor.set_visible(True)


def lookup_segment(art: GanttArtists, x: float, y: float) -> str | None:
    """Return the hover description for data coordinates (x, y), if any."""
    row = int(round(y))
    if row not in art.row_segments:
        return None
    half = CPU_HEIGHT / 2 if row == CPU_ROW else 0.3
    if abs(y - row) > half:
        return None
    segs, starts = art.row_segments[row], art.row_starts[row]
    index = bisect_right(starts, x) - 1
    if index >= 0 and segs[index].start <= x < segs[index].end:
        seg = segs[index]
        level = _level_at(art, seg.pid, int(x)) if seg.pid else None
        return _describe(seg, level)
    span = art.row_spans.get(row)
    if span is not None and span.arrival_time <= x < span.completion_time:
        return _describe_span(span, span.pid in art.flagged)
    return None

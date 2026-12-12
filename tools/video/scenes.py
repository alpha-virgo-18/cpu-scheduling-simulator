"""On-screen actions of each scene, written against the live app.

Every function receives the director ``d`` and the running ``Session``. ``d.at(k)`` waits
for narration sentence k, ``d.at_word(k, word)`` for a spoken word. In fast mode
(rendering a later scene on its own) the same code runs without drawing, so the app
reaches exactly the state the next scene starts from.

``expect()`` checks every number the narration speaks against what the app shows; a
mismatch stops the render (never invent results). The checked values are collected in
``s.facts`` for the QA report.
"""
from __future__ import annotations

from PySide6.QtCore import QItemSelectionModel, QPointF, QRectF
from PySide6.QtWidgets import QAbstractButton, QLabel, QWidget

import graphics
from engine import axes_rect
from script_data import TITLE

DEMO_NAME = "Demo Student"
DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "Demo-video-2026"  # throw-away account in a temporary database; shown as dots
CLASSIC = "Classic textbook (4 processes)"
STARVATION = "Starvation demo (8 processes)"
VERIFICATION = {"tests": "396", "workloads": "7,500", "qa": "113 / 113", "scenarios": "15",
                "defects": "22"}


# --------------------------------------------------------------------------- helpers

def expect(s, what: str, actual, expected) -> None:
    """Stop if the app does not show the number the narration speaks."""
    shown = str(actual).replace("★", "").replace("⚠", "").strip()
    ok = shown == str(expected)
    s.facts.append({"check": what, "expected": str(expected), "app": shown, "ok": ok})
    if not ok:
        raise AssertionError(f"{what}: app shows {shown!r}, narration needs {expected!r}")


def find_button(root: QWidget, name: str) -> QAbstractButton:
    found = [b for b in root.findChildren(QAbstractButton)
             if b.accessibleName() == name or b.text().strip() == name]
    shown = [b for b in found if b.isVisible()]
    if not (shown or found):
        raise LookupError(f"no button {name!r}")
    return (shown or found)[0]


def find_label(root: QWidget, start: str) -> QLabel:
    for lab in root.findChildren(QLabel):
        if lab.text().startswith(start):
            return lab
    raise LookupError(f"no label starting {start!r}")


def card_of(widget: QWidget) -> QWidget:
    node = widget
    while node is not None and node.objectName() not in ("Card", "AuthCard", "SelectableCard",
                                                         "DialogCard"):
        node = node.parentWidget()
    if node is None:
        raise LookupError(f"{widget!r} is not inside a card")
    return node


def union(d, *targets):
    def rect():
        r = d.rect_of(targets[0])
        for target in targets[1:]:
            r = r.united(d.rect_of(target))
        return r
    return rect


def header_col(table, start: str) -> int:
    for c in range(table.columnCount()):
        item = table.horizontalHeaderItem(c)
        if item is not None and item.text().startswith(start):
            return c
    raise LookupError(f"no column {start!r}")


def find_row(table, text: str, col: int = 0) -> int:
    for r in range(table.rowCount()):
        item = table.item(r, col)
        if item is not None and item.text().replace("⚠", "").replace("★", "").strip() == text:
            return r
    rows = [table.item(r, col).text() for r in range(table.rowCount()) if table.item(r, col)]
    raise LookupError(f"no row {text!r} in column {col}; rows: {rows}")


def cell(table, row: int, col: int) -> str:
    item = table.item(row, col)
    return item.text() if item is not None else ""


def cell_rect(d, table, row: int, col: int, col_end: int | None = None):
    def rect():
        a = table.visualRect(table.model().index(row, col))
        b = table.visualRect(table.model().index(row, col_end if col_end is not None else col))
        r = a.united(b)
        top_left = table.viewport().mapTo(d.window, r.topLeft())
        return QRectF(top_left.x(), top_left.y(), r.width(), r.height())
    return rect


def row_rect(d, table, row: int):
    last = max(c for c in range(table.columnCount()) if not table.isColumnHidden(c))
    return cell_rect(d, table, row, 0, last)


def gantt_box(d, gantt, x0: float, x1: float, row0: float, row1: float, pad: float = 0.42,
              labels: bool = False):
    """Callable → window rectangle of a Gantt region (data x, rows row0..row1)."""
    def rect():
        r = axes_rect(gantt.canvas, gantt.ax, x0, x1, row0 - pad, row1 + pad, d.window)
        if labels:  # stretch left to include the row names
            r.setLeft(d.rect_of(gantt.canvas).x() + 6)
        return r
    return rect


def gantt_point(d, gantt, x: float, row: float):
    def rect():
        return axes_rect(gantt.canvas, gantt.ax, x, x, row, row, d.window).adjusted(-1, -1, 1, 1)
    return rect


def axes_box(d, chart, index: int):
    """Window rectangle of the ``index``-th Matplotlib axes of a ChartView."""
    def rect():
        canvas = chart.canvas
        ax = canvas.figure.axes[index]
        x0, x1 = ax.get_xlim()
        y0, y1 = ax.get_ylim()
        return axes_rect(canvas, ax, x0, x1, y0, y1, d.window)
    return rect


def guide_line(d, chart, x: float, width: float = 26):
    """A vertical guide at data x across both axes of the sweep chart."""
    def rect():
        canvas = chart.canvas
        top, bottom = canvas.figure.axes[0], canvas.figure.axes[1]
        a = axes_rect(canvas, top, x, x, *top.get_ylim(), d.window)
        b = axes_rect(canvas, bottom, x, x, *bottom.get_ylim(), d.window)
        centre = a.center().x()
        return QRectF(centre - width / 2, a.top() - 28, width, b.bottom() - a.top() + 28)
    return rect


def graphic(d, painter_cls, *args):
    d.cursor_visible = False
    if d.audio is not None:
        beats = graphics.Beats(d.audio)
        d.painter_scene = painter_cls(beats, *args).paint
    else:
        d.painter_scene = None


def back_to_app(d, x: float = 1120, y: float = 620) -> None:
    d.painter_scene = None
    d.cursor_visible = True
    d.cursor = QPointF(x, y)


def plan_click(d, value, hold: float = 0.6, highlight_message: bool = False):
    """Answer for the next in-app dialog: show it, then click the button for ``value``."""
    def plan(card):
        d.process()
        h = d.highlight(card, pad=8) if highlight_message else None
        d.wait(hold)
        if h is not None:
            d.unhighlight(h)
        d.click(card.buttons[value])
    d.dialog_plans.append(plan)


def load_sample(d, s, name: str, replace: bool, quick: bool = False) -> None:
    """Process Manager: pick a sample in the list and load it (confirming Replace)."""
    from core.process import SAMPLE_DATASETS
    w = s.window
    if s.window.current_page_key() != "processes":
        d.click(w.nav_buttons["processes"])
    pp = w.pages["processes"]
    names = list(SAMPLE_DATASETS)
    if pp.sample_combo.currentText() != name:
        d.choose_from(pp.sample_combo, names, names.index(name),
                      current=names.index(pp.sample_combo.currentText()), width=300,
                      action=lambda: pp.sample_combo.setCurrentText(name))
    if replace:
        plan_click(d, True, hold=0.4 if quick else 0.7)
    d.click(pp.load_sample_btn)
    expect(s, f"rows after loading {name}", pp.table.rowCount(),
           int(name.split("(")[1].split()[0]))


# --------------------------------------------------------------------------- 0–2 graphics

def scene_0(d, s):
    graphic(d, graphics.TitleCard, TITLE)


def scene_1(d, s):
    graphic(d, graphics.Problem)


def scene_2(d, s):
    graphic(d, graphics.Architecture)


# --------------------------------------------------------------------------- 3

def scene_3(d, s):
    """Sign-in and Dashboard."""
    w = s.window
    auth = w.auth
    back_to_app(d, 1180, 560)
    sign_in, up = auth.sign_in_panel, auth.sign_up_panel
    d.at_word(0, "local", -0.25)
    form = d.highlight(union(d, sign_in.fields["email"], auth.sign_in_btn), pad=10)
    d.move(auth.sign_in_btn, anchor=(0.7, 0.5), block=False)
    d.at_word(0, "guest", -0.3)
    d.move_highlight(form, auth.guest_btn, pad=6)
    d.move(auth.guest_btn, anchor=(0.62, 0.5))
    d.wait(0.15)
    d.unhighlight(form)
    d.click(find_button(sign_in, "Create an account"))
    # "Passwords are stored only as secure hashes": the screen's own footnote says so.
    note = find_label(auth, "Accounts are stored only")
    hashes = d.highlight(note, pad=6)
    for key, value, speed in (("name", DEMO_NAME, 34), ("email", DEMO_EMAIL, 40),
                              ("password", DEMO_PASSWORD, 48), ("confirm", DEMO_PASSWORD, 48)):
        field = up.fields[key]
        d.click(field, action=field.setFocus, anchor=(0.4, 0.5))
        d.type_text(field, value, cps=speed)
        if key == "email":
            d.unhighlight(hashes)
    d.click(find_button(up, "Create Account"))
    expect(s, "signed-in user", s.state.user.display_name, DEMO_NAME)
    user_box = d.highlight(w.sign_out_btn.parentWidget(), pad=4)
    d.move(w.sign_out_btn.parentWidget(), anchor=(0.45, 0.5), block=False)
    d.at(2, -0.25)
    d.unhighlight(user_box)
    dash = w.pages["dashboard"]
    d.at_word(2, "workload", -0.25)
    h = d.highlight(union(d, dash.tile_processes, dash.tile_algorithm), pad=6)
    d.move(dash.tile_algorithm, block=False)
    d.at_word(2, "latest", -0.2)
    d.move_highlight(h, union(d, dash.tile_wt, dash.tile_util), pad=6)
    d.move(dash.tile_wt, block=False)
    d.at_word(2, "recent", -0.45)
    recent = card_of(dash.recent_table)
    d.scroll_to(recent, where="bottom", margin=14, duration=0.5, block=False)
    d.move_highlight(h, recent, pad=4)
    d.move(recent, anchor=(0.5, 0.3), block=False)
    d.at(3)


# --------------------------------------------------------------------------- 4

def scene_4(d, s):
    """Process Manager: sample, validation, random generator."""
    w = s.window
    d.at(0, 0.1)
    d.click(w.nav_buttons["processes"])
    pp = w.pages["processes"]
    d.at_word(1, "sample", -0.25)
    h = d.highlight(union(d, pp.sample_combo, pp.load_sample_btn), pad=5)
    d.at_word(1, "random", -0.2)
    random_btn = find_button(pp, "Random…")
    d.move_highlight(h, random_btn, pad=5)
    d.at_word(1, "imports", -0.2)
    d.move_highlight(h, find_button(pp, "Import CSV"), pad=5)
    d.at_word(1, "typed", -0.35)
    d.move_highlight(h, card_of(pp.pid_edit), pad=3)
    d.at(2, -0.1)
    d.unhighlight(h)
    expect(s, "sample selected", pp.sample_combo.currentText(), CLASSIC)
    d.click(pp.load_sample_btn)  # empty workload: no confirmation needed
    expect(s, "classic sample rows", pp.table.rowCount(), 4)
    d.at_word(2, "four", -0.2)
    table = d.highlight(card_of(pp.table), pad=3)
    d.move(pp.table, anchor=(0.3, 0.25), block=False)
    d.at_word(2, "arrival", -0.2)
    c0, c1 = header_col(pp.table, "Arrival"), header_col(pp.table, "Priority")
    d.move_highlight(table, union(d, cell_rect(d, pp.table, 0, c0, c1),
                                  cell_rect(d, pp.table, 3, c0, c1)), clip=pp.table, pad=4)
    d.at(3, -0.1)
    d.unhighlight(table)
    for field, value in ((pp.pid_edit, "P5"), (pp.arrival_edit, "4"), (pp.burst_edit, "0")):
        d.click(field, action=field.setFocus)
        d.type_text(field, value, cps=12)
    d.at_word(4, "rejected", -0.45)
    d.click(pp.add_btn)
    expect(s, "process count after a rejected burst of 0", len(s.state.processes), 4)
    error = d.highlight(union(d, pp.burst_edit, pp.form_error), clip=pp.form_error, pad=6)
    d.move(pp.form_error, anchor=(0.25, 0.5), block=False)
    d.at(5, -0.3)
    d.unhighlight(error)
    d.click(find_button(pp, "Clear Form"))

    def random_plan(card):
        d.process()
        d.wait(0.4)
        preview = d.highlight(card.preview, pad=4)
        d.move(card.preview, anchor=(0.5, 0.3))
        d.until(max(d.t + 0.8, d.audio.sentence_ends[5] - 0.2) if d.audio else d.t)
        d.unhighlight(preview)
        d.click(card.buttons["cancel"])
    d.dialog_plans.append(random_plan)
    d.click(random_btn)
    expect(s, "processes kept after Cancel", len(s.state.processes), 4)


# --------------------------------------------------------------------------- 5

def scene_5(d, s):
    """Scheduling Algorithms: seven cards and the shared parameters."""
    w = s.window
    d.at(0, -0.1)
    d.click(w.nav_buttons["algorithms"])
    algo = w.pages["algorithms"]
    expect(s, "algorithm cards", len(algo.cards), 7)
    cues = [("first", 1, "fcfs"), ("shortest", 1, "sjf"), ("shortest", 2, "srtf"),
            ("round", 1, "rr"), ("non-preemptive", 1, "priority_np"),
            ("preemptive", 1, "priority_p"),
            ("multilevel", 1, "mlfq")]
    h = None
    for word, nth, key in cues:
        d.at_word(0, word, -0.15, nth=nth)
        card = algo.cards[key]
        if h is None:
            h = d.highlight(card, pad=4)
        else:
            d.move_highlight(h, card, pad=4)
        d.move(card, anchor=(0.55, 0.62), block=False)
    rr = algo.cards["rr"]
    d.at_word(1, "preemptive", -0.2)
    d.move_highlight(h, find_label(rr, "Preemptive"), pad=6)
    d.move(find_label(rr, "Preemptive"), block=False)
    d.at_word(1, "ties", -0.2)
    ties = find_label(rr, "Ties")
    d.move_highlight(h, ties, pad=5)
    d.at_word(1, "strengths", -0.2)
    pros = [lab for lab in rr.findChildren(QLabel) if lab.text()[:1] in "✔✖"]
    d.move_highlight(h, union(d, *pros) if pros else rr, clip=rr, pad=5)
    d.at(2, -0.1)
    d.unhighlight(h)
    d.scroll_to(card_of(algo.quantum), where="top", margin=20)
    expect(s, "time quantum", algo.quantum.value(), 2)
    d.at_word(2, "quantum", -0.2)
    p = d.highlight(algo.quantum, pad=6)
    d.move(algo.quantum, anchor=(0.3, 0.5), block=False)
    d.at_word(2, "priority", -0.2)
    d.move_highlight(p, algo.priority_order, pad=6)
    d.move(algo.priority_order, anchor=(0.3, 0.5), block=False)
    d.at_word(2, "optional", -0.2)
    d.move_highlight(p, card_of(algo.cs_enabled), pad=3)
    d.move(algo.cs_enabled, block=False)
    d.at(3)


# --------------------------------------------------------------------------- 6

def scene_6(d, s):
    """Simulation and Playback (Round Robin, q = 2)."""
    from visualization.gantt_chart import lookup_segment
    w = s.window
    algo = w.pages["algorithms"]

    d.at(0, -0.15)
    d.scroll_value(d.page_scroll(algo.run_btn), 0)
    d.click(algo.cards["rr"], anchor=(0.30, 0.18))
    d.click(algo.run_btn)  # runs Round Robin and opens the Simulation page
    sim = w.pages["simulation"]
    gantt = sim.gantt
    result = s.state.current_result
    expect(s, "algorithm run", result.algorithm_key, "rr")
    total = result.total_time
    expect(s, "RR total time", total, 22)
    banner = d.highlight(sim.summary, pad=4)
    d.move(sim.summary, anchor=(0.45, 0.5))
    d.at(1, -0.2)
    d.unhighlight(banner)

    d.at_word(1, "CPU", -0.25)
    cpu = d.highlight(gantt_box(d, gantt, 0, total, 0, 0, pad=0.45, labels=True),
                      clip=gantt.canvas)
    d.move(gantt_point(d, gantt, total * 0.42, 0.6), block=False)
    d.at_word(1, "row", -0.15)
    d.unhighlight(cpu)
    rows = d.highlight(gantt_box(d, gantt, 0, total, 1, 4, pad=0.45, labels=True),
                       clip=gantt.canvas)
    d.move(gantt_point(d, gantt, total * 0.42, 4.6), block=False)
    d.at(2, -0.25)
    d.unhighlight(rows)

    d.at(2)
    p4 = next(r for r in result.process_results if r.pid == "P4")
    expect(s, "P4 arrival", p4.arrival_time, 3)
    line = gantt_box(d, gantt, 3, 8, 4, 4, pad=0.30)
    d.zoom(line, factor=1.35, duration=0.8, block=False)
    d.move(gantt_point(d, gantt, 5.5, 4.28), duration=0.8)
    waiting = d.highlight(line, pad=3, clip=gantt.canvas)
    d.at(3, -0.4)
    d.unhighlight(waiting)
    d.unzoom(duration=0.6, block=False)

    d.at(3, -0.1)
    d.move(gantt.zoom_in_btn)
    d.at_word(3, "zoomed", -0.1)
    d.click(gantt.zoom_in_btn, move=False)
    d.at_word(3, "hovering", -0.25)
    d.move(gantt_point(d, gantt, 9, 0.05))
    d.tooltip(lookup_segment(gantt.art, 9, 0.05))
    d.at(4, -0.75)
    d.hide_tooltip()
    d.click(gantt.reset_btn)

    d.at(4, 0.1)
    d.click(sim.reset_btn)
    d.move(sim.next_btn)
    for _ in range(7):
        if d.narration_over(0.35):  # shortened (test) scene: stop with the voice
            break
        d.click(sim.next_btn, move=False)
        d.wait(0.08)

    d.at(5, -0.1)
    cpu_card = card_of(sim.cpu_title)
    d.scroll_to(cpu_card, where="top", margin=14, duration=0.6)
    h = d.highlight(cpu_card, pad=3)
    d.move(sim.cpu_title, anchor=(0.6, 0.5), block=False)
    d.at(6, -0.1)
    d.move_highlight(h, union(d, sim.ready_name, sim.ready_row), clip=sim.ready_row, pad=6)
    d.move(sim.ready_row, anchor=(0.2, 0.5), block=False)
    d.at(7, -0.1)
    state_card = card_of(sim.state_table)
    d.scroll_to(state_card, where="top", margin=14, duration=0.6, block=False)
    d.move_highlight(h, state_card, pad=3)
    d.move(sim.state_table, anchor=(0.4, 0.3), block=False)
    d.at_word(7, "log", -0.25)
    d.move_highlight(h, card_of(sim.log), pad=3)
    d.move(sim.log, anchor=(0.5, 0.35), block=False)
    d.at(8, -0.1)
    d.unhighlight(h)
    tiles = sim.tiles
    d.scroll_to(card_of(tiles["avg_waiting_time"]), where="center", duration=0.7)
    expect(s, "RR average waiting time", tiles["avg_waiting_time"].value_label.text(), "9.75")
    expect(s, "RR context switches", tiles["context_switches"].value_label.text(), "11")
    d.at_word(8, "9.75", -0.25)
    t1 = d.highlight(tiles["avg_waiting_time"], pad=4)
    d.move(tiles["avg_waiting_time"].value_label, block=False)
    d.at_word(8, "eleven", -0.25)
    d.move_highlight(t1, tiles["context_switches"], pad=4)
    d.move(tiles["context_switches"].value_label, block=False)
    d.at(9)


# --------------------------------------------------------------------------- 7

def scene_7(d, s):
    """Performance Analysis."""
    w = s.window
    d.at(0, -0.1)
    d.click(w.nav_buttons["analysis"])
    an = w.pages["analysis"]
    expect(s, "analysis average waiting (RR)", an.tiles["avg_waiting_time"].value_label.text(),
           "9.75")
    h = d.highlight(an.tiles_grid, pad=4)
    for word, key in (("waiting", "avg_waiting_time"), ("turnaround", "avg_turnaround_time"),
                      ("response", "avg_response_time"), ("utilization", "cpu_utilization"),
                      ("throughput", "throughput")):
        d.at_word(0, word, -0.15)
        d.move_highlight(h, an.tiles[key], pad=4)
        d.move(an.tiles[key].caption_label, anchor=(0.4, 0.5), block=False)
    d.at(1, -0.1)
    d.unhighlight(h)
    d.scroll_to(an.fair_card, where="top", margin=14)
    expect(s, "RR Jain's index", an.fair_tiles["jain_fairness"].value_label.text(), "0.990")
    h = None
    for word, key in (("longest", "max_waiting_time"), ("spread", "waiting_time_stdev"),
                      ("normalized", "avg_normalized_turnaround"), ("jain's", "jain_fairness")):
        d.at_word(2, word, -0.15)
        tile = an.fair_tiles[key]
        h = d.highlight(tile, pad=4) if h is None else d.move_highlight(h, tile, pad=4)
        d.move(tile.value_label, anchor=(0.6, 0.5), block=False)
    d.at(3, -0.1)
    d.unhighlight(h)
    times = card_of(an.times_chart)
    d.scroll_to(times, where="top", margin=14)
    h = d.highlight(times, pad=3)
    d.at_word(3, "observations", -0.6)
    obs = card_of(an.obs_label)
    d.scroll_to(obs, where="center", block=False)
    d.move_highlight(h, obs, pad=3)
    d.move(an.obs_label, anchor=(0.3, 0.3), block=False)
    d.at(4)


# --------------------------------------------------------------------------- 8

def scene_8(d, s):
    """Algorithm Battle."""
    w = s.window
    d.at(0, -0.1)
    d.click(w.nav_buttons["battle"])
    bt = w.pages["battle"]
    d.at_word(0, "seven", -0.2)
    d.click(bt.run_btn)
    table = bt.table
    expect(s, "battle rows", table.rowCount(), 7)
    d.at(1, -0.1)
    h = d.highlight(card_of(table), pad=3)
    d.move(table, anchor=(0.5, 0.4), block=False)

    def show(sentence, algo_name, column, expected, word=None, tbl=None):
        tbl = tbl or table
        row = find_row(tbl, algo_name)
        col = header_col(tbl, column)
        text = cell(tbl, row, col)
        expect(s, f"battle {algo_name} {column}", text, expected)
        if word:
            d.at_word(sentence, word, -0.2)
        else:
            d.at(sentence, -0.1)
        d.move_highlight(h, cell_rect(d, tbl, row, col), clip=tbl, pad=5)
        d.move(cell_rect(d, tbl, row, col), block=False)
        return text

    show(2, "Shortest Remaining Time First", "Avg Waiting", "5.00", word="5.00")
    srtf = cell(table, find_row(table, "Shortest Remaining Time First"),
                header_col(table, "Avg Waiting"))
    expect(s, "SRTF average waiting is starred", "★" in srtf, True)
    show(3, "Multilevel Feedback Queue", "Avg Response", "1.50", word="1.50")
    d.at(4, -0.3)
    fair = bt.fair_table
    d.scroll_to(card_of(fair), where="top", margin=14, duration=0.6)
    show(4, "Round Robin", "Jain", "0.990", word="0.990", tbl=fair)
    show(5, "First Come First Serve", "Max Waiting", "13", word="thirteen", tbl=fair)
    d.at(6, -0.2)
    chart = card_of(bt.chart)
    d.scroll_to(chart, where="top", margin=14, duration=0.6, block=False)
    d.move_highlight(h, chart, pad=3)
    d.move(bt.chart, anchor=(0.5, 0.4), block=False)
    d.at(7)


# --------------------------------------------------------------------------- 9

def _waiting(s, pid: str) -> int:
    return next(r.waiting_time for r in s.state.current_result.process_results if r.pid == pid)


def _show_p1_waiting(d, s, expected: int, sentence: int, word: str):
    w = s.window
    d.click(w.nav_buttons["analysis"])
    an = w.pages["analysis"]
    table = an.table
    d.scroll_to(card_of(table), where="center", duration=0.6)
    row, col = find_row(table, "P1"), header_col(table, "Waiting")
    expect(s, f"P1 waiting ({s.state.current_result.algorithm_key})", cell(table, row, col),
           expected)
    d.at_word(sentence, word, -0.3)
    h = d.highlight(cell_rect(d, table, row, col), clip=table, pad=5)
    d.move(cell_rect(d, table, row, col), block=False)
    return h


def scene_9(d, s):
    """Multilevel Feedback Queue on the starvation demo."""
    w = s.window
    algo = w.pages["algorithms"]
    d.at(0, -0.1)
    d.click(w.nav_buttons["algorithms"])
    d.scroll_value(d.page_scroll(algo.run_btn), 0, duration=0.6)
    d.click(algo.cards["mlfq"], anchor=(0.3, 0.12))
    mlfq_card = card_of(algo.mlfq_levels)
    d.scroll_to(mlfq_card, where="top", margin=14, duration=0.7)
    expect(s, "MLFQ levels", algo.mlfq_levels.value(), 3)
    expect(s, "MLFQ quanta", [q.value() for q in algo.mlfq_quanta[:3]], [2, 4, 0])
    h = d.highlight(algo.mlfq_levels, pad=6)
    d.move(algo.mlfq_levels, anchor=(0.3, 0.5), block=False)
    d.at_word(1, "Q0", -0.2)
    d.move_highlight(h, union(d, algo.mlfq_quantum_labels[0], algo.mlfq_quanta[0]), pad=6)
    d.move(algo.mlfq_quanta[0], anchor=(0.3, 0.5), block=False)
    d.at_word(2, "down", -0.3)
    d.move_highlight(h, union(d, algo.mlfq_quantum_labels[0], algo.mlfq_quanta[1]), pad=6)
    d.move(algo.mlfq_quanta[1], anchor=(0.3, 0.5), block=False)
    d.at(3, -0.15)
    d.unhighlight(h)
    load_sample(d, s, STARVATION, replace=True)
    d.click(w.nav_buttons["simulation"])
    sim = w.pages["simulation"]
    d.click(find_button(sim, "Run"))
    result = s.state.current_result
    expect(s, "algorithm run", result.algorithm_key, "mlfq")
    expect(s, "MLFQ P1 waiting (no boost)", _waiting(s, "P1"), 14)
    demotions = [e for e in result.trace if e.reason == "demoted"]
    expect(s, "MLFQ demotions", [(e.time, e.pid, e.level) for e in demotions], [(2, "P1", 1)])

    d.at(4, -0.1)
    d.click(sim.reset_btn)
    d.move(sim.next_btn)
    for _ in range(3):
        d.click(sim.next_btn, move=False)
        d.wait(0.12)
    queues = card_of(sim.ready_row)
    d.scroll_to(queues, where="top", margin=14, duration=0.6)
    d.at_word(4, "level", -0.25)
    levels = d.highlight(union(d, sim.level_names[0], sim.level_rows[1]), clip=sim.level_rows[1],
                         pad=6)
    d.move(sim.level_rows[1], anchor=(0.15, 0.5), block=False)
    d.at_word(4, "log", -0.3)
    log = sim.log
    item = next(log.item(i) for i in range(log.count())
                if "P1" in log.item(i).text() and "Q1" in log.item(i).text())
    log.scrollToItem(item)

    def item_rect():
        r = log.visualItemRect(item)
        top_left = log.viewport().mapTo(d.window, r.topLeft())
        return QRectF(top_left.x(), top_left.y(), r.width(), r.height())
    d.scroll_to(card_of(log), where="top", margin=14, duration=0.5, block=False)
    d.move_highlight(levels, item_rect, clip=log, pad=4)
    s.facts.append({"check": "log line shown", "expected": "P1 → Q1", "app": item.text(),
                    "ok": True})
    d.move(item_rect, anchor=(0.3, 0.5), block=False)
    d.at(5, -0.1)
    d.unhighlight(levels)
    h = _show_p1_waiting(d, s, 14, 5, "fourteen")
    d.at(6, -0.15)
    d.unhighlight(h)
    d.click(w.nav_buttons["algorithms"])
    d.scroll_to(algo.mlfq_boost, where="center", duration=0.6)
    d.at_word(6, "five", -0.4)
    d.set_spin(algo.mlfq_boost, 5)
    d.scroll_value(d.page_scroll(algo.run_btn), 0, duration=0.6)
    d.click(algo.run_btn)
    expect(s, "MLFQ boost", s.state.current_result.config.mlfq_boost, 5)
    expect(s, "MLFQ P1 waiting (boost 5)", _waiting(s, "P1"), 10)
    _show_p1_waiting(d, s, 10, 6, "ten")
    d.at(7)


# --------------------------------------------------------------------------- 10

def scene_10(d, s):
    """Aging under preemptive priority scheduling."""
    w = s.window
    algo = w.pages["algorithms"]
    d.at(0, -0.1)
    d.click(w.nav_buttons["algorithms"])
    d.scroll_value(d.page_scroll(algo.run_btn), 0, duration=0.6)
    d.click(algo.cards["priority_p"], anchor=(0.3, 0.12))
    d.at(1, -0.2)
    d.click(algo.run_btn)
    sim = w.pages["simulation"]
    gantt = sim.gantt
    result = s.state.current_result
    expect(s, "algorithm run", result.algorithm_key, "priority_p")
    expect(s, "Priority (P) P1 waiting", _waiting(s, "P1"), 14)
    d.at_word(1, "P1", -0.2)
    p1 = d.highlight(gantt_box(d, gantt, 0, result.total_time, 1, 1, pad=0.45, labels=True),
                     clip=gantt.canvas)
    d.move(gantt_point(d, gantt, result.total_time * 0.5, 1.3), block=False)
    d.at(2, -0.15)
    d.unhighlight(p1)
    d.click(w.nav_buttons["algorithms"])
    aging_card = card_of(algo.aging)
    d.scroll_to(aging_card, where="top", margin=14, duration=0.7)
    d.at_word(2, "two", -0.35)
    d.set_spin(algo.aging, 2)
    h = d.highlight(algo.aging, pad=6)
    d.at(3, -0.1)
    d.unhighlight(h)
    d.click(find_button(algo, "Compare With / Without Aging"))
    table = algo.aging_table
    d.scroll_to(algo.aging_card, where="top", margin=14, duration=0.7)
    row_max = find_row(table, "Max Waiting Time")
    expect(s, "aging: max wait without", cell(table, row_max, 1), "14")
    expect(s, "aging: max wait with", cell(table, row_max, 2), "8")
    d.at(4, -0.1)
    h = d.highlight(row_rect(d, table, row_max), clip=table, pad=4)
    d.move(cell_rect(d, table, row_max, 2), block=False)
    d.at(5, -0.1)
    d.move_highlight(h, algo.aging_chart, pad=3)
    d.move(algo.aging_chart, anchor=(0.6, 0.5), block=False)
    row_avg = find_row(table, "Avg waiting time")
    row_jain = find_row(table, "Jain's Fairness Index")
    expect(s, "aging: avg wait without", cell(table, row_avg, 1), "1.75")
    expect(s, "aging: avg wait with (shown)", cell(table, row_avg, 2), "3.12")
    with_aging = algo._aging_runs[1].metrics.avg_waiting_time
    expect(s, "aging: avg wait with (exact, core)", with_aging, 3.125)
    expect(s, "aging: Jain without", cell(table, row_jain, 1), "0.940")
    expect(s, "aging: Jain with", cell(table, row_jain, 2), "0.778")
    d.at_word(6, "average", -0.25)
    d.move_highlight(h, row_rect(d, table, row_avg), clip=table, pad=4)
    d.move(cell_rect(d, table, row_avg, 2), block=False)
    d.at_word(6, "jain's", -0.25)
    d.move_highlight(h, row_rect(d, table, row_jain), clip=table, pad=4)
    d.move(cell_rect(d, table, row_jain, 2), block=False)
    d.at(7, -0.1)
    d.move_highlight(h, algo.aging_card, pad=3)
    d.at(8)


# --------------------------------------------------------------------------- 11

def scene_11(d, s):
    """Round Robin quantum sweep."""
    w = s.window
    algo = w.pages["algorithms"]
    d.at(0, -0.6)  # as the chapter card fades: loading the sample takes a few seconds
    load_sample(d, s, CLASSIC, replace=True, quick=True)
    d.at(1, -0.2)
    d.click(w.nav_buttons["algorithms"])
    d.scroll_to(algo.sweep_card, where="top", margin=14, duration=0.8)
    d.at_word(1, "sweep", -0.1)
    d.click(algo.sweep_btn)
    sweep = algo.sweep
    expect(s, "sweep quanta", [pt.quantum for pt in sweep.points], list(range(1, 9)))
    switches = [pt.context_switches for pt in sweep.points]
    expect(s, "sweep switches q=1 / q=8", (switches[0], switches[-1]), (20, 3))
    responses = [pt.avg_response_time for pt in sweep.points]
    expect(s, "sweep response rises", responses[-1] > responses[0], True)
    expect(s, "sweep knee", sweep.knee, 3)
    expect(s, "sweep 80 % rule", sweep.rule_of_thumb, 8)
    d.scroll_to(algo.sweep_chart, where="top", margin=10, duration=0.7)
    chart = algo.sweep_chart
    d.at_word(2, "context", -0.2)
    h = d.highlight(axes_box(d, chart, 1), clip=chart, pad=6)
    d.move(axes_box(d, chart, 1), anchor=(0.2, 0.25), block=False)
    d.at_word(2, "response", -0.2)
    d.move_highlight(h, axes_box(d, chart, 0), clip=chart, pad=6)
    d.move(axes_box(d, chart, 0), anchor=(0.75, 0.6), block=False)
    d.at(3, -0.1)
    d.move_highlight(h, guide_line(d, chart, sweep.knee), clip=chart, pad=2)
    d.move(guide_line(d, chart, sweep.knee), anchor=(0.5, 0.55), block=False)
    d.at(4, -0.1)
    d.move_highlight(h, guide_line(d, chart, sweep.rule_of_thumb), clip=chart, pad=2)
    d.move(guide_line(d, chart, sweep.rule_of_thumb), anchor=(0.5, 0.55), block=False)
    d.at(5, -0.2)
    d.unhighlight(h)
    d.scroll_to(algo.use_knee_btn, where="center", duration=0.6)
    expect(s, "knee button offers q = 3", "Use q = 3" in algo.use_knee_btn.text(), True)
    d.click(algo.use_knee_btn)
    expect(s, "time quantum after one click", algo.quantum.value(), 3)
    d.scroll_to(algo.quantum, where="center", duration=0.7)
    q = d.highlight(algo.quantum, pad=6)
    d.move(algo.quantum, anchor=(0.25, 0.5), block=False)
    d.at(6)
    d.unhighlight(q)


# --------------------------------------------------------------------------- 12

def scene_12(d, s):
    """Context-switch overhead."""
    w = s.window
    algo = w.pages["algorithms"]
    d.at(0, -0.6)  # as the chapter card fades
    d.set_spin(algo.quantum, 2)
    d.scroll_value(d.page_scroll(algo.run_btn), 0, duration=0.5)
    d.click(algo.cards["rr"], anchor=(0.3, 0.12))
    expect(s, "algorithm selected", s.state.algorithm_key, "rr")
    compare = find_button(algo, "Compare With / Without Overhead")
    d.scroll_to(card_of(compare), where="top", margin=14, duration=0.5)
    d.at(1, -0.2)
    d.click(compare)
    table = algo.overhead_table
    d.scroll_to(algo.overhead_card, where="center", duration=0.6)
    row_total = find_row(table, "Total time")
    row_util = find_row(table, "CPU Utilization")
    expect(s, "overhead: total time without", cell(table, row_total, 1), "22")
    expect(s, "overhead: total time with", cell(table, row_total, 2), "33")
    expect(s, "overhead: utilization without", cell(table, row_util, 1), "100.00%")
    expect(s, "overhead: utilization with", cell(table, row_util, 2), "66.67%")
    d.at_word(1, "total", -0.2)
    h = d.highlight(row_rect(d, table, row_total), clip=table, pad=4)
    d.move(cell_rect(d, table, row_total, 2), block=False)
    d.at_word(1, "utilization", -0.2)
    d.move_highlight(h, row_rect(d, table, row_util), clip=table, pad=4)
    d.move(cell_rect(d, table, row_util, 2), block=False)
    d.at(2, -0.1)
    note = find_label(algo, "This is a simulation parameter")
    d.scroll_to(note, where="center", duration=0.6)
    d.move_highlight(h, note, pad=8)
    d.move(note, anchor=(0.5, 0.6), block=False)
    d.at(3)


# --------------------------------------------------------------------------- 13

def scene_13(d, s):
    """History, comparison and the PDF report."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtPdf import QPdfDocument

    from gui.export_actions import EXPORTS
    w = s.window
    d.at(0, -0.1)
    d.click(w.nav_buttons["dashboard"])
    dash = w.pages["dashboard"]
    d.scroll_to(dash.trend_card, where="top", margin=14, duration=0.6)
    h = d.highlight(dash.trend_card, pad=3)
    d.move(dash.trend_chart, anchor=(0.6, 0.5), block=False)
    d.at(1, -0.1)
    d.unhighlight(h)
    d.click(w.nav_buttons["history"])
    hp = w.pages["history"]
    table = hp.table
    algo_col, settings_col = header_col(table, "Algorithm"), header_col(table, "Settings")
    mlfq_rows = [r for r in range(table.rowCount()) if "MLFQ" in cell(table, r, algo_col)
                 or "Multilevel" in cell(table, r, algo_col)]
    expect(s, "saved MLFQ runs", len(mlfq_rows), 2)
    first, second = mlfq_rows[:2]
    d.click(cell_rect(d, table, first, algo_col), action=lambda: table.selectRow(first))
    d.click(cell_rect(d, table, second, algo_col), action=lambda: table.selectionModel().select(
        table.model().index(second, 0),
        QItemSelectionModel.Select | QItemSelectionModel.Rows))
    d.click(find_button(hp, "Compare Selected"))
    d.scroll_to(hp.compare_card, where="top", margin=14, duration=0.7)
    h = d.highlight(hp.compare_card, pad=3)
    d.move(hp.compare_table, anchor=(0.4, 0.4), block=False)
    d.at(2, -0.15)
    d.unhighlight(h)
    d.scroll_value(d.page_scroll(table), 0, duration=0.6)
    rr_row = next(r for r in range(table.rowCount()) if cell(table, r, algo_col) in
                  ("Round Robin", "RR", "Round Robin (RR)") and "q=2" in
                  cell(table, r, settings_col).replace(" ", ""))
    d.click(cell_rect(d, table, rr_row, algo_col), action=lambda: table.selectRow(rr_row))
    d.click(find_button(hp, "Open"))
    expect(s, "reopened run", s.state.current_result.algorithm_key, "rr")
    sim = w.pages["simulation"]
    d.scroll_value(d.page_scroll(sim.summary), 0, duration=0.5)
    export = next(b for b in sim.findChildren(QAbstractButton)
                  if b.menu() is not None and b.accessibleName() == "Export")
    labels = [text for text, _k, _f, _fn in EXPORTS]
    menu_actions = export.menu().actions()
    d.choose_from(export, labels, 0, width=300, action=menu_actions[0].trigger)
    pdf = s.export_path
    expect(s, "PDF report written", pdf.exists() and pdf.stat().st_size > 10_000, True)
    if d.render:
        doc = QPdfDocument()
        doc.load(str(pdf))
        expect(s, "PDF pages", doc.pageCount() >= 2, True)
        page = doc.pagePointSize(0)
        width = 640
        height = round(width * page.height() / page.width())
        page_image = doc.render(0, QSize(width * 2, height * 2))  # transparent background
        image = QImage(page_image.size(), QImage.Format_RGB32)
        image.fill(QColor("#ffffff"))
        painter = QPainter(image)
        painter.drawImage(0, 0, page_image)
        painter.end()
        rect = QRectF(1920 - width - 70, 1080 - height - 40, width, height)
        if rect.y() < 110:
            scale = (1080 - 150) / height
            rect = QRectF(1920 - width * scale - 70, 110, width * scale, height * scale)
        d.at_word(2, "PDF", -0.1)
        d.show_picture(image, rect, caption="Exported PDF report · page 1")
    d.at(3)


# --------------------------------------------------------------------------- 14–15

def scene_14(d, s):
    graphic(d, graphics.Verification, s.terminal_lines(), VERIFICATION)


def scene_15(d, s):
    graphic(d, graphics.Conclusion, TITLE)


# --------------------------------------------------------------------------- set-ups

def prepare_scene_6(d, s):
    """Direct set-up for the checkpoint test clip: the state at the end of scene 5."""
    from core.process import sample_processes
    state, w = s.state, s.window
    state.sign_up(DEMO_NAME, DEMO_EMAIL, DEMO_PASSWORD, DEMO_PASSWORD)
    d.process()
    state.set_processes(sample_processes(CLASSIC))
    w.navigate("algorithms")
    d.process()
    algo = w.pages["algorithms"]
    area = d.page_scroll(algo.quantum)
    area.verticalScrollBar().setValue(area.verticalScrollBar().maximum() // 2)
    d.process()
    d.cursor.setX(1240)
    d.cursor.setY(560)


SCRIPTS = {i: globals()[f"scene_{i}"] for i in range(16)}

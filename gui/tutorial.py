"""First-time guided tour: a dimmed overlay that highlights real widgets step by step.

The tour walks through the normal workflow (load processes → choose an algorithm → run →
Gantt chart → playback → analysis → fairness → battle → MLFQ and aging → quantum sweep →
history → export → settings). Each step navigates to its page, scrolls the highlighted
widget into view and explains it. Some steps offer an optional "do it for me" action. The overlay follows window resizes and
theme changes; Esc closes it, the arrow keys move between steps.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QScrollArea, QVBoxLayout, QWidget

from core.process import DEFAULT_SAMPLE, ValidationError, sample_processes
from gui.dialogs import Choice, DialogCard, run_dialog
from gui.theme import Icons, palette
from gui.widgets import button, label

BUBBLE_WIDTH = 380
SPOT_PADDING = 8


@dataclass
class TourStep:
    page: str
    title: str
    text: str
    target: Callable[[], QWidget]
    action_text: str = ""
    action: Callable[[], str | None] | None = None  # returns a message to show, or None


def build_steps(window) -> list[TourStep]:
    """The tour, pointing at the live widgets of ``window`` (pages are created on demand)."""
    state = window.state
    pages = window.pages

    def load_sample() -> str | None:
        if state.processes:
            return "You already have processes — the tour keeps them."
        state.set_processes(sample_processes(DEFAULT_SAMPLE))
        return f"Loaded the sample “{DEFAULT_SAMPLE}”."

    def run_now() -> str | None:
        try:
            state.run_simulation()
        except ValidationError as exc:
            return str(exc)
        return "Simulation finished. The next steps show its results."

    def run_sweep() -> str | None:
        if not state.processes:
            return "Load processes first (step 1), then run the sweep."
        page = pages["algorithms"]
        page._run_sweep()
        sweep = page.sweep
        if sweep is None:
            return None  # the page has already explained the problem
        knee = f"the knee is at q = {sweep.knee}" if sweep.knee else "there is no clear knee"
        return (f"Swept {len(sweep.points)} quanta: {knee}, and the 80 % rule gives "
                f"q = {sweep.rule_of_thumb}. Scroll down to see the chart.")

    history_text = ("Every run is saved to your account automatically (Settings → auto-save). "
                    "Open a run to replay it, or select 2–8 runs and press Compare Selected."
                    if state.user is not None else
                    "Guest runs are not saved. Sign in or create an account to keep a private "
                    "history you can reopen and compare.")
    return [
        TourStep("processes", "Load a workload",
                 "Every simulation starts with processes. Pick a sample dataset and press Load "
                 "Sample, type processes into the form, generate random ones, or import a CSV "
                 "file. Each process needs an ID, an arrival time and a burst time. The "
                 "“Starvation demo” sample shows MLFQ and aging at work.",
                 lambda: pages["processes"].load_sample_btn,
                 "Load the sample for me", load_sample),
        TourStep("algorithms", "Choose an algorithm",
                 "Click a card to select one of the seven algorithms, from FCFS to the "
                 "Multilevel Feedback Queue. Each card says whether it is preemptive, how ties "
                 "are broken, and its strengths and weaknesses.",
                 lambda: pages["algorithms"].cards_grid),
        TourStep("algorithms", "Set parameters and run",
                 "Set the Round Robin time quantum, the priority direction and optional "
                 "context-switch overhead below (the MLFQ and aging settings follow further "
                 "down), then press Run Simulation.",
                 lambda: pages["algorithms"].run_btn,
                 "Run it for me", run_now),
        TourStep("simulation", "Read the Gantt chart",
                 "The top row is the CPU: coloured bars are processes, hatched blocks are idle "
                 "time, crossed blocks are context switches. Rows below show each process; a ⚠ "
                 "marks one that waited unusually long. Scroll to zoom, drag to pan and hover "
                 "for details.",
                 lambda: pages["simulation"].gantt_card),
        TourStep("simulation", "Replay it step by step",
                 "Press Play or step one time unit (or one event) at a time. The CPU card, "
                 "ready queue and process states below update as the schedule unfolds. MLFQ "
                 "runs show one queue per level; priority runs show each process's current "
                 "(aged) priority.",
                 lambda: pages["simulation"].playback_card),
        TourStep("analysis", "Analyse performance",
                 "Average waiting, turnaround and response time, CPU utilisation and throughput, "
                 "each with its formula, plus per-process charts and generated observations.",
                 lambda: pages["analysis"].tiles_grid),
        TourStep("analysis", "Fairness and starvation",
                 "Averages hide the processes that suffer most. The longest wait, the spread of "
                 "waiting times, normalized turnaround (TAT ÷ burst) and Jain's fairness index "
                 "show how evenly the waiting was shared, and processes that waited unusually "
                 "long are named and marked ⚠.",
                 lambda: pages["analysis"].fair_card),
        TourStep("battle", "Compare all algorithms",
                 "Run Battle runs all seven algorithms on the same processes and settings and "
                 "marks the best value of each metric with ★, including fairness. No algorithm "
                 "wins everything.",
                 lambda: pages["battle"].run_btn),
        TourStep("algorithms", "MLFQ, aging and starvation",
                 "Configure the Multilevel Feedback Queue (2–4 levels, a quantum per level, an "
                 "optional priority boost) and aging for the priority algorithms. Set when a "
                 "wait counts as starvation, and press Compare With / Without Aging to see what "
                 "aging changes.",
                 lambda: pages["algorithms"].adaptive_grid),
        TourStep("algorithms", "Choose the time quantum",
                 "Run Quantum Sweep simulates Round Robin for every quantum on your processes "
                 "and charts waiting, response time and context switches, marking the knee and "
                 "the 80 % rule. A Use q = … button applies the value you pick.",
                 lambda: pages["algorithms"].sweep_card,
                 "Run the sweep for me", run_sweep),
        TourStep("history", "Your simulation history", history_text,
                 lambda: (pages["history"].saved_card if state.user is not None
                          else pages["history"].guest_card)),
        TourStep("simulation", "Export results",
                 "Save a PDF report (Gantt chart, metrics, observations) or CSV files of the "
                 "results, metrics and timeline.",
                 lambda: pages["simulation"].export_btn),
        TourStep("settings", "Settings and help",
                 "Switch between dark and light themes, manage your account and preferences, "
                 "replay this tour or open the user manual at any time.",
                 lambda: pages["settings"].appearance_card),
    ]


class TourOverlay(QWidget):
    """Dims the window, cuts out the highlighted widget and shows an explanation bubble."""

    finished = Signal(str)  # "done" when completed, "skipped" when closed early

    def __init__(self, window, steps: list[TourStep]):
        super().__init__(window)
        self.window_ = window
        self.steps = steps
        self.index = 0
        self.target: QWidget | None = None
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self._build_bubble()
        self._relayout_timer = QTimer(self)  # owned: never fires after the overlay is gone
        self._relayout_timer.setSingleShot(True)
        self._relayout_timer.setInterval(0)
        self._relayout_timer.timeout.connect(self._settle)
        window.installEventFilter(self)
        window.state.theme_changed.connect(lambda _name: self.update())

    # ------------------------------------------------------------------ building
    def _build_bubble(self) -> None:
        self.bubble = QFrame(self)
        self.bubble.setObjectName("TourBubble")
        self.bubble.setFixedWidth(BUBBLE_WIDTH)
        layout = QVBoxLayout(self.bubble)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(8)
        top = QHBoxLayout()
        self.counter = label("", "small")
        top.addWidget(self.counter)
        top.addStretch(1)
        self.skip_btn = button("Skip tour", self.skip, variant="link")
        top.addWidget(self.skip_btn)
        layout.addLayout(top)
        self.title = label("", "card-title", wrap=True)
        self.text = label("", "muted", wrap=True)
        self.feedback = label("", "success", wrap=True)
        layout.addWidget(self.title)
        layout.addWidget(self.text)
        layout.addWidget(self.feedback)
        self.action_btn = button("", self._run_action, icon=Icons.PLAY)
        layout.addWidget(self.action_btn)
        nav = QHBoxLayout()
        self.back_btn = button("Back", self.back, icon=Icons.PREV)
        self.next_btn = button("Next", self.next, variant="primary")
        nav.addWidget(self.back_btn)
        nav.addStretch(1)
        nav.addWidget(self.next_btn)
        layout.addLayout(nav)

    # ------------------------------------------------------------------ control
    def start(self) -> None:
        self.setGeometry(self.window_.rect())
        self.show()
        self.raise_()
        self.go(0)

    def go(self, index: int) -> None:
        self.index = max(0, min(index, len(self.steps) - 1))
        step = self.steps[self.index]
        self.window_.navigate(step.page)
        self.target = step.target()
        self._scroll_into_view(self.target)
        self.counter.setText(f"Step {self.index + 1} of {len(self.steps)}")
        self.title.setText(step.title)
        self.text.setText(step.text)
        self.feedback.hide()
        self.action_btn.setVisible(step.action is not None)
        self.action_btn.setText(f"{Icons.PLAY}  {step.action_text}")
        self.back_btn.setEnabled(self.index > 0)
        last = self.index == len(self.steps) - 1
        self.next_btn.setText("Finish" if last else "Next")
        self.setFocus()
        self._place()
        self._relayout_timer.start()  # once more after the page has finished laying out

    def next(self) -> None:
        if self.index == len(self.steps) - 1:
            self._close("done")
        else:
            self.go(self.index + 1)

    def back(self) -> None:
        if self.index > 0:
            self.go(self.index - 1)

    def skip(self) -> None:
        self._close("skipped")

    def _run_action(self) -> None:
        step = self.steps[self.index]
        message = step.action() if step.action else None
        if message:
            self.feedback.setText(message)
            self.feedback.show()
        self._place()

    def _close(self, how: str) -> None:
        self.dismiss()
        self.finished.emit(how)

    def dismiss(self) -> None:
        """Close without reporting a result (e.g. the user signed out mid-tour)."""
        self.window_.removeEventFilter(self)
        self.hide()
        self.deleteLater()

    # ------------------------------------------------------------------ geometry
    def _settle(self) -> None:
        """Once the page has finished laying out: scroll the target fully into view again
        (a page just shown may still have grown below it), then place the bubble."""
        if self.target is not None:
            self._scroll_into_view(self.target)
        self._place()

    @staticmethod
    def _scroll_into_view(widget: QWidget) -> None:
        parent = widget.parentWidget()
        while parent is not None and not isinstance(parent, QScrollArea):
            parent = parent.parentWidget()
        if isinstance(parent, QScrollArea):
            parent.ensureWidgetVisible(widget, 40, 40)

    def target_rect(self) -> QRect:
        """The highlighted area in overlay coordinates (empty if the target is hidden)."""
        target = self.target
        if target is None or not target.isVisible():
            return QRect()
        top_left = target.mapTo(self.window_, QPoint(0, 0))
        rect = QRect(top_left, target.size()).adjusted(-SPOT_PADDING, -SPOT_PADDING,
                                                       SPOT_PADDING, SPOT_PADDING)
        return rect.intersected(self.rect().adjusted(4, 4, -4, -4))

    def _place(self) -> None:
        """Cover the window and put the bubble next to the target, inside the window."""
        self.setGeometry(self.window_.rect())
        spot = self.target_rect()
        # The bubble has a fixed width; its height follows the wrapped text at that width.
        height = self.bubble.heightForWidth(BUBBLE_WIDTH)
        size = QSize(BUBBLE_WIDTH, height if height > 0 else self.bubble.sizeHint().height())
        bounds = self.rect().adjusted(12, 12, -12, -12)
        if spot.isEmpty():
            x, y = bounds.center().x() - size.width() // 2, bounds.center().y() - size.height() // 2
        elif spot.bottom() + 12 + size.height() <= bounds.bottom():  # below
            x, y = spot.left(), spot.bottom() + 12
        elif spot.top() - 12 - size.height() >= bounds.top():  # above
            x, y = spot.left(), spot.top() - 12 - size.height()
        elif spot.right() + 12 + size.width() <= bounds.right():  # right
            x, y = spot.right() + 12, spot.top()
        else:  # left, or over the target as a last resort
            x, y = spot.left() - 12 - size.width(), spot.top()
        x = max(bounds.left(), min(x, bounds.right() - size.width()))
        y = max(bounds.top(), min(y, bounds.bottom() - size.height()))
        self.bubble.setGeometry(x, y, size.width(), size.height())
        self.bubble.raise_()
        self.update()

    def eventFilter(self, obj, event):  # noqa: N802 (Qt naming)
        if obj is self.window_ and event.type() in (QEvent.Resize, QEvent.Show):
            self._relayout_timer.start()
        return False

    # ------------------------------------------------------------------ painting & input
    def paintEvent(self, _event):  # noqa: N802
        pal = palette(self.window_.state.settings.theme)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        shade = QPainterPath()
        shade.setFillRule(Qt.OddEvenFill)
        shade.addRect(QRectF(self.rect()))
        spot = self.target_rect()
        if not spot.isEmpty():
            shade.addRoundedRect(QRectF(spot), 12, 12)
        painter.fillPath(shade, QColor(0, 0, 0, 150))
        if not spot.isEmpty():
            painter.setPen(QPen(QColor(pal.accent), 2.5))
            painter.drawRoundedRect(QRectF(spot), 12, 12)

    def keyPressEvent(self, event):  # noqa: N802
        key = event.key()
        if key == Qt.Key_Escape:
            self.skip()
        elif key in (Qt.Key_Right, Qt.Key_Return, Qt.Key_Enter):
            self.next()
        elif key == Qt.Key_Left:
            self.back()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):  # noqa: N802
        event.accept()  # the tour is modal: clicks on the dimmed area do nothing


class TourPrompt(DialogCard):
    """Welcome dialog: Start Tour / Not Now / Don't Show Again (Esc = Not Now)."""

    def __init__(self, name: str | None):
        super().__init__(f"Welcome, {name}!" if name else "Welcome!",
                         "Take a quick tour of the CPU Scheduling Simulator? Ten short steps "
                         "show where everything is, from loading processes to exporting a "
                         "report. It takes about a minute.",
                         kind="question",
                         choices=[Choice("Don't Show Again", "never", variant="ghost", left=True),
                                  Choice("Not Now", "later"),
                                  Choice("Start Tour", "start", variant="primary",
                                         icon=Icons.PLAY)],
                         default="start", cancel="later", width=480)
        self.add(label("You can replay the tour any time from Settings or About.", "small",
                       wrap=True))


def ask_take_tour(parent: QWidget | None, name: str | None) -> str:
    """Ask whether to take the tour: returns "start", "later" or "never"."""
    return run_dialog(parent, TourPrompt(name))

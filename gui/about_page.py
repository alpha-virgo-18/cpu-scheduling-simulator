"""About: purpose, concepts, conventions and technology."""
from __future__ import annotations

from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout

from core.scheduler import ALGORITHMS
from gui.app_state import AppState
from gui.theme import Icons
from gui.widgets import BasePage, Card, LogoMark, button, label

CONVENTIONS = [
    "Time is measured in integer time units and the timeline starts at t = 0.",
    "Ties are broken by the algorithm's key, then earlier arrival, then natural process ID "
    "(P2 before P10).",
    "Preemptive algorithms preempt only when the newcomer is strictly better; on an exact tie "
    "the running process keeps the CPU.",
    "Round Robin: a process arriving at the instant a quantum expires joins the queue before "
    "the preempted process.",
    "A context switch is counted when the CPU moves directly from one process to a different "
    "process. The first dispatch and dispatches after idle time are not counted.",
    "Context-switch overhead (optional) is inserted before the incoming process and is never "
    "counted as busy CPU time.",
]

FORMULAS = [
    "Turnaround Time = Completion Time − Arrival Time",
    "Waiting Time = Turnaround Time − Burst Time",
    "Response Time = First CPU Start Time − Arrival Time",
    "CPU Utilization = Busy (process execution) Time / Total Time × 100",
    "Throughput = Completed Processes / Total Time",
]


def bullets(lines: list[str]) -> str:
    return "\n".join(f"•  {line}" for line in lines)


class AboutPage(BasePage):
    def __init__(self, state: AppState):
        super().__init__("About", "CPU Scheduling Simulator — what it does, the concepts it "
                                  "demonstrates and how it works")
        self.help_btn = self.header.add_action(
            button("Replay the Tour", lambda: self.window().start_tour(), icon=Icons.HELP))
        self.manual_btn = self.header.add_action(
            button("User Manual", lambda: self.window().open_manual(), icon=Icons.BOOK))
        brand = Card()
        row = QHBoxLayout()
        row.setSpacing(18)
        self.logo = LogoMark(80)
        row.addWidget(self.logo)
        names = QVBoxLayout()
        names.setSpacing(2)
        names.addStretch(1)
        names.addWidget(label("CPU Scheduling Simulator", "brand-title"))
        names.addWidget(label("Process Scheduling Simulator — visualize, compare and learn how "
                              "an operating system schedules processes on the CPU.", "muted",
                              wrap=True))
        names.addStretch(1)
        row.addLayout(names, 1)
        brand.add(row)
        self.body.addWidget(brand)

        intro = Card("What this application does")
        intro.add(label(
            "An interactive desktop simulator that demonstrates how an operating system's "
            "short-term scheduler decides which ready process runs on the CPU. You define a "
            "workload, run seven scheduling algorithms (six classic ones and a multilevel "
            "feedback queue), watch the schedule unfold step by step, and compare waiting, "
            "turnaround and response times, CPU utilization, throughput, context switches and "
            "fairness. Aging, priority boosts and a Round Robin quantum sweep show how the "
            "classic problems are solved.", wrap=True))
        intro.add(label(
            "Important: this is an educational simulation. It does not modify, control or "
            "measure the Windows CPU scheduler; context-switch cost is a configurable "
            "simulation parameter.", "warning-banner", wrap=True))
        self.body.addWidget(intro)

        row = QHBoxLayout()
        row.setSpacing(16)
        algos = Card("Algorithms")
        algos.add(label(bullets([f"{a.name} — {'preemptive' if a.preemptive else 'non-preemptive'}"
                                 for a in ALGORITHMS.values()]), wrap=True))
        row.addWidget(algos, 1)
        concepts = Card("OS concepts demonstrated")
        concepts.add(label(bullets([
            "Process states: New → Ready → Running → Completed",
            "Ready queue management and dispatching",
            "Preemptive vs non-preemptive scheduling",
            "Context switching and dispatcher overhead",
            "CPU idle time and utilization",
            "Multilevel feedback queues: demotion and priority boost",
            "Starvation and its remedy, aging; fairness measures (Jain's index)",
            "Choosing the Round Robin time quantum; convoy effect"]), wrap=True))
        row.addWidget(concepts, 1)
        self.body.addLayout(row)

        rules = Card("Simulation conventions (deterministic)")
        rules.add(label(bullets(CONVENTIONS), wrap=True))
        self.body.addWidget(rules)

        row2 = QHBoxLayout()
        row2.setSpacing(16)
        formulas = Card("Metric formulas")
        formulas.add(label(bullets(FORMULAS), wrap=True, selectable=True))
        row2.addWidget(formulas, 1)
        tech = Card("Technology")
        tech.add(label(bullets(["Python 3.12+ · PySide6 (Qt Widgets)",
                                "Matplotlib (embedded charts) · NumPy",
                                "SQLite (sqlite3) for accounts and simulation history",
                                "google-auth for optional Google sign-in (OAuth 2.0)",
                                "ReportLab for PDF reports · psutil for host readings",
                                "pytest test-suite with hand-calculated and randomized checks"]),
                       wrap=True))
        row2.addWidget(tech, 1)
        self.body.addLayout(row2)
        self.body.addStretch(1)

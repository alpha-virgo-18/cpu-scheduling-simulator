"""Chart colours shared by the Qt widgets and the PDF exporter (no Qt imports).

Categorical process colours come from a validated 8-slot palette (checked for
colour-vision-deficiency separation and contrast against both chart surfaces).
Colour follows the process *identity* (its position in the workload), so the
same process keeps its colour on every chart. Identity is never colour-only:
every bar carries a direct PID label and every chart has a table view.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from core.models import Process, natural_key

# Validated order (slot order is the CVD-safety mechanism; do not reorder).
CATEGORICAL_LIGHT = ["#257de0", "#f47230", "#00b894", "#f2a600",
                     "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
CATEGORICAL_DARK = ["#338ced", "#e76624", "#00a888", "#d28e05",
                    "#e24d8b", "#0aac23", "#9887ef", "#eb6263"]
# Slot 4 (yellow) needs dark ink for labels placed inside the fill.
_DARK_INK_SLOTS = {3}


@dataclass(frozen=True)
class ChartTheme:
    name: str
    surface: str
    text: str
    text_secondary: str
    grid: str
    axis: str
    idle: str
    idle_hatch: str
    switch: str
    switch_hatch: str
    waiting: str
    categorical: tuple[str, ...]
    accent: str
    cursor: str
    fog_alpha: float
    warning: str  # status colour for flagged (possibly starving) processes; never a series

    def color_for_index(self, index: int) -> str:
        return self.categorical[index % len(self.categorical)]

    def label_ink(self, index: int) -> str:
        return "#0b0b0b" if index % len(self.categorical) in _DARK_INK_SLOTS else "#ffffff"


DARK_CHART = ChartTheme(
    name="dark", surface="#1a1d24", text="#efefef", text_secondary="#9c9c9c",
    grid="#2c3038", axis="#474b55", idle="#262a32", idle_hatch="#4a505c",
    switch="#5b616e", switch_hatch="#9aa1ad", waiting="#4a505c",
    categorical=tuple(CATEGORICAL_DARK), accent="#338ced", cursor="#efefef", fog_alpha=0.72,
    warning="#fbb315")

LIGHT_CHART = ChartTheme(
    name="light", surface="#ffffff", text="#191919", text_secondary="#666666",
    grid="#e7e7e7", axis="#c2c2c2", idle="#f1f2f4", idle_hatch="#b9bdc5",
    switch="#9aa1ad", switch_hatch="#5b616e", waiting="#c9cdd4",
    categorical=tuple(CATEGORICAL_LIGHT), accent="#257de0", cursor="#191919", fog_alpha=0.75,
    warning="#b77900")


def chart_theme(name: str) -> ChartTheme:
    return LIGHT_CHART if name == "light" else DARK_CHART


class ProcessColorMap:
    """Stable PID -> colour slot mapping based on natural PID order of the workload."""

    def __init__(self, processes: Sequence[Process] | Sequence[str], theme: ChartTheme):
        pids = [p.pid if isinstance(p, Process) else str(p) for p in processes]
        self.theme = theme
        self.index = {pid: i for i, pid in enumerate(sorted(set(pids), key=natural_key))}

    def color(self, pid: str) -> str:
        return self.theme.color_for_index(self.index.get(pid, 0))

    def ink(self, pid: str) -> str:
        return self.theme.label_ink(self.index.get(pid, 0))

    def slot(self, pid: str) -> int:
        """Palette slot (0-7) of a process; the GUI styles chips by slot."""
        return self.index.get(pid, 0) % len(self.theme.categorical)

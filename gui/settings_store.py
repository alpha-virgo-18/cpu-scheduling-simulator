"""User preferences persisted as JSON inside the project folder (settings.json)."""
from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

log = logging.getLogger(__name__)


@dataclass
class AppSettings:
    theme: str = "dark"
    time_quantum: int = 2
    context_switch_enabled: bool = False
    context_switch_cost: int = 1
    priority_order: str = "lower_is_higher"
    algorithm_key: str = "fcfs"
    autosave_history: bool = True
    show_time_labels: bool = True
    show_process_rows: bool = True
    playback_speed: float = 2.0  # time units per second
    tutorial: str = "ask"  # first-time tour: "ask" (offer it), "never" or "done"
    mlfq_quanta: list = field(default_factory=lambda: [2, 4, 0])  # Q0.. ; last 0 = FCFS
    mlfq_boost: int = 0  # priority-boost period (0 = off)
    aging_interval: int = 0  # priority aging: one step per this many units waited (0 = off)
    starvation_threshold: int = 0  # flag waits above this many units (0 = twice the average)


def valid_mlfq_quanta(value: object) -> bool:
    """2-4 whole numbers; every level >= 1 except the last, which may be 0 (FCFS)."""
    if not isinstance(value, list) or not 2 <= len(value) <= 4:
        return False
    if any(type(q) is not int for q in value):
        return False
    return all(q >= 1 for q in value[:-1]) and value[-1] >= 0


def settings_from_dict(data: object, base: AppSettings | None = None) -> AppSettings:
    """Build settings from stored values; anything missing or of the wrong type comes from
    ``base`` (or the defaults). Used for settings.json and for per-user settings."""
    base = base or AppSettings()
    values = asdict(base)
    if isinstance(data, dict):
        for f in fields(AppSettings):
            if f.name not in data:
                continue
            value, current = data[f.name], getattr(base, f.name)
            if isinstance(value, bool) != isinstance(current, bool):
                continue  # True is an int in Python; never mix booleans and numbers
            if isinstance(value, type(current)):
                values[f.name] = value
            elif isinstance(current, float) and isinstance(value, int):
                values[f.name] = float(value)
    settings = AppSettings(**values)
    if settings.theme not in ("dark", "light"):
        settings.theme = "dark"
    if settings.tutorial not in ("ask", "never", "done"):
        settings.tutorial = "ask"
    if not valid_mlfq_quanta(settings.mlfq_quanta):
        settings.mlfq_quanta = AppSettings().mlfq_quanta
    for name in ("mlfq_boost", "aging_interval", "starvation_threshold"):
        if getattr(settings, name) < 0:
            setattr(settings, name, 0)
    return settings


def load_settings(path: Path) -> AppSettings:
    """Load settings; missing or corrupt files fall back to defaults (with a log message)."""
    if not path.exists():
        return AppSettings()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        log.warning("Ignoring unreadable settings file %s: %s", path, exc)
        return AppSettings()
    return settings_from_dict(data)


def save_settings(settings: AppSettings, path: Path) -> None:
    path.write_text(json.dumps(asdict(settings), indent=2), encoding="utf-8")

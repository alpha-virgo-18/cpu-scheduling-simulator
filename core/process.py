"""Process creation, validation, sample datasets, random generation and CSV import.

Everything here is GUI-independent so it can be unit-tested directly.
"""
from __future__ import annotations

import csv
import io
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence

from core.models import PriorityOrder, Process, SchedulerConfig, natural_key

MAX_TIME_VALUE = 10_000_000  # sanity limit for arrival/burst values
MAX_PROCESSES = 500
MAX_PID_LENGTH = 20
MAX_NAME_LENGTH = 40
MAX_QUANTUM = MAX_TIME_VALUE
MAX_SWITCH_COST = 1_000
# Round Robin splits every burst into quantum-sized slices. Beyond this many slices the
# timeline becomes too large to draw and replay interactively.
MAX_TIME_SLICES = 20_000
MIN_MLFQ_LEVELS, MAX_MLFQ_LEVELS = 2, 4


class ValidationError(ValueError):
    """Raised when user input or a workload is invalid. Holds every problem found."""

    def __init__(self, errors: str | Iterable[str]):
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("\n".join(self.errors))


def parse_int(value: object, field: str, minimum: int | None = None,
              maximum: int | None = None) -> int:
    """Parse an integer from user input with a readable error message.

    Accepts ints and integer-looking strings ("7", " 7 ", "7.0").
    Rejects booleans, fractions ("2.5") and text ("abc").
    """
    if isinstance(value, bool):
        raise ValidationError(f"{field} must be a whole number.")
    if isinstance(value, int):
        number = value
    elif isinstance(value, float):
        if not value.is_integer():
            raise ValidationError(f"{field} must be a whole number (got {value}).")
        number = int(value)
    else:
        text = str(value).strip()
        if not text:
            raise ValidationError(f"{field} is required.")
        try:
            number = int(text)
        except ValueError:
            try:
                as_float = float(text)
            except ValueError:
                raise ValidationError(f"{field} must be a whole number (got '{text}').") from None
            if not as_float.is_integer():
                raise ValidationError(f"{field} must be a whole number (got '{text}').") from None
            number = int(as_float)
    if minimum is not None and number < minimum:
        if minimum == 0:
            raise ValidationError(f"{field} cannot be negative (got {number}).")
        raise ValidationError(f"{field} must be at least {minimum} (got {number}).")
    if maximum is not None and number > maximum:
        raise ValidationError(f"{field} must be at most {maximum:,} (got {number:,}).")
    return number


def validate_pid(pid: object) -> str:
    text = str(pid).strip() if pid is not None else ""
    if not text:
        raise ValidationError("Process ID is required.")
    if len(text) > MAX_PID_LENGTH:
        raise ValidationError(f"Process ID must be at most {MAX_PID_LENGTH} characters.")
    if any(ch in text for ch in ",;<>\t\n\r"):
        raise ValidationError("Process ID cannot contain commas, semicolons, angle brackets (< >), "
                              "tabs or line breaks.")
    return text


def make_process(pid: object, arrival: object, burst: object, priority: object = 0,
                 name: object = "") -> Process:
    """Build a validated Process from raw (possibly string) user input."""
    errors: list[str] = []
    clean_pid = ""
    values: dict[str, int] = {}
    try:
        clean_pid = validate_pid(pid)
    except ValidationError as exc:
        errors.extend(exc.errors)
    for key, raw, label, low in (("arrival", arrival, "Arrival Time", 0),
                                 ("burst", burst, "Burst Time", 1),
                                 ("priority", priority, "Priority", None)):
        try:
            values[key] = parse_int(raw, label, minimum=low,
                                    maximum=MAX_TIME_VALUE if key != "priority" else 1_000_000)
        except ValidationError as exc:
            if key == "burst" and "at least 1" in exc.errors[0]:
                errors.append(f"Burst Time must be greater than zero (got {raw}).")
            else:
                errors.extend(exc.errors)
    clean_name = str(name).strip() if name is not None else ""
    if len(clean_name) > MAX_NAME_LENGTH:
        errors.append(f"Process name must be at most {MAX_NAME_LENGTH} characters.")
    if errors:
        raise ValidationError(errors)
    return Process(clean_pid, values["arrival"], values["burst"], values["priority"], clean_name)


def validate_processes(processes: Sequence[Process]) -> None:
    """Validate a complete workload; raise ValidationError listing all problems."""
    errors: list[str] = []
    if not processes:
        raise ValidationError("Add at least one process before running a simulation.")
    if len(processes) > MAX_PROCESSES:
        errors.append(f"At most {MAX_PROCESSES} processes are supported.")
    seen: dict[str, str] = {}
    for index, proc in enumerate(processes, start=1):
        if not isinstance(proc, Process):
            errors.append(f"Item {index} is not a Process.")
            continue
        where = f"Process {proc.pid or '#' + str(index)}"
        if not str(proc.pid).strip():
            errors.append(f"Process #{index} has an empty Process ID.")
        key = str(proc.pid).strip().lower()
        if key in seen:
            errors.append(f"Duplicate Process ID '{proc.pid}' (IDs must be unique).")
        seen[key] = proc.pid
        for value, label in ((proc.arrival_time, "Arrival Time"), (proc.burst_time, "Burst Time"),
                             (proc.priority, "Priority")):
            if isinstance(value, bool) or not isinstance(value, int):
                errors.append(f"{where}: {label} must be an integer.")
        if isinstance(proc.arrival_time, int) and proc.arrival_time < 0:
            errors.append(f"{where}: Arrival Time cannot be negative.")
        if isinstance(proc.burst_time, int) and proc.burst_time <= 0:
            errors.append(f"{where}: Burst Time must be greater than zero.")
        if isinstance(proc.arrival_time, int) and proc.arrival_time > MAX_TIME_VALUE:
            errors.append(f"{where}: Arrival Time is too large.")
        if isinstance(proc.burst_time, int) and proc.burst_time > MAX_TIME_VALUE:
            errors.append(f"{where}: Burst Time is too large.")
    if errors:
        raise ValidationError(errors)


def validate_config(config: SchedulerConfig) -> None:
    errors: list[str] = []
    q = config.time_quantum
    if isinstance(q, bool) or not isinstance(q, int) or q < 1:
        errors.append("Time Quantum must be a whole number of at least 1.")
    elif q > MAX_QUANTUM:
        errors.append(f"Time Quantum must be at most {MAX_QUANTUM:,}.")
    c = config.context_switch_cost
    if isinstance(c, bool) or not isinstance(c, int) or c < 0:
        errors.append("Context-switch cost must be a whole number of at least 0.")
    elif c > MAX_SWITCH_COST:
        errors.append(f"Context-switch cost must be at most {MAX_SWITCH_COST:,}.")
    if not isinstance(config.priority_order, PriorityOrder):
        errors.append("Unknown priority order.")
    errors.extend(_mlfq_config_errors(config.mlfq_quanta))
    for value, label in ((config.mlfq_boost, "MLFQ boost period"),
                         (config.aging_interval, "Aging interval")):
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            errors.append(f"{label} must be a whole number of at least 0 (0 = off).")
        elif value > MAX_TIME_VALUE:
            errors.append(f"{label} must be at most {MAX_TIME_VALUE:,}.")
    if errors:
        raise ValidationError(errors)


def _mlfq_config_errors(quanta: object) -> list[str]:
    if not isinstance(quanta, tuple) or not MIN_MLFQ_LEVELS <= len(quanta) <= MAX_MLFQ_LEVELS:
        return [f"MLFQ needs between {MIN_MLFQ_LEVELS} and {MAX_MLFQ_LEVELS} queue levels."]
    errors = []
    last = len(quanta) - 1
    for level, q in enumerate(quanta):
        lowest = 0 if level == last else 1
        if isinstance(q, bool) or not isinstance(q, int) or q < lowest:
            errors.append(f"MLFQ quantum of Q{level} must be a whole number of at least {lowest}"
                          + (" (0 = FCFS)." if level == last else "."))
        elif q > MAX_QUANTUM:
            errors.append(f"MLFQ quantum of Q{level} must be at most {MAX_QUANTUM:,}.")
    return errors


def count_time_slices(processes: Sequence[Process], quantum: int) -> int:
    """Upper bound on the number of Round Robin dispatches: sum of ceil(burst / quantum)."""
    return sum(-(-p.burst_time // quantum) for p in processes)


def validate_time_slices(processes: Sequence[Process], quantum: int) -> None:
    """Reject Round Robin runs that would produce an unmanageably large timeline."""
    slices = count_time_slices(processes, quantum)
    if slices <= MAX_TIME_SLICES:
        return
    low, high = quantum, max(p.burst_time for p in processes)
    while low < high:  # smallest quantum that stays within the limit
        mid = (low + high) // 2
        if count_time_slices(processes, mid) <= MAX_TIME_SLICES:
            high = mid
        else:
            low = mid + 1
    raise ValidationError(
        f"Round Robin with time quantum {quantum} would split this workload into "
        f"{slices:,} time slices (limit {MAX_TIME_SLICES:,}). Use a time quantum of at "
        f"least {low:,}, or smaller burst times.")


def estimate_mlfq_slices(processes: Sequence[Process], config: SchedulerConfig) -> int:
    """Upper bound on the number of MLFQ dispatches (ignoring switch overhead).

    A slice ends when a process completes, uses up its allotment, is preempted by an
    arrival or is interrupted by a priority boost. Without boosts a process passes each
    upper level at most once; with boosts every allotment used up still consumes at
    least the smallest quantum.
    """
    quanta = config.mlfq_quanta
    smallest = min(q for q in quanta if q > 0)
    bottom = quanta[-1]
    slices = 2 * len(processes)  # completions + preemptions by arrivals
    for p in processes:
        if config.mlfq_boost:
            slices += p.burst_time // smallest
            continue
        rest = p.burst_time
        for q in quanta[:-1]:  # one slice per upper level it reaches
            if rest <= 0:
                break
            slices += 1
            rest -= q
        if rest > 0:  # the last level: round robin, or one FCFS slice
            slices += -(-rest // bottom) if bottom else 1
    if config.mlfq_boost:
        span = (max(p.arrival_time for p in processes)
                + sum(p.burst_time for p in processes))
        slices += span // config.mlfq_boost
    return slices


def validate_mlfq_slices(processes: Sequence[Process], config: SchedulerConfig) -> None:
    """Reject MLFQ runs that would produce an unmanageably large timeline."""
    slices = estimate_mlfq_slices(processes, config)
    if slices > MAX_TIME_SLICES:
        raise ValidationError(
            f"MLFQ with these quanta{' and this boost period' if config.mlfq_boost else ''} "
            f"could split this workload into up to {slices:,} time slices (limit "
            f"{MAX_TIME_SLICES:,}). Use larger quanta, make the last level FCFS, use a "
            f"longer boost period, or smaller burst times.")


def sort_by_arrival(processes: Iterable[Process]) -> list[Process]:
    """Arrival order with deterministic tie-break by natural PID."""
    return sorted(processes, key=lambda p: (p.arrival_time, natural_key(p.pid)))


def next_pid(existing: Iterable[Process]) -> str:
    """Suggest the next free ID of the form P<n>."""
    used = {p.pid.lower() for p in existing}
    n = 1
    while f"p{n}" in used:
        n += 1
    return f"P{n}"


# --------------------------------------------------------------------------- samples

SAMPLE_DATASETS: dict[str, list[tuple[str, int, int, int]]] = {
    # (pid, arrival, burst, priority)
    "Classic textbook (4 processes)": [
        ("P1", 0, 5, 2), ("P2", 1, 3, 1), ("P3", 2, 8, 4), ("P4", 3, 6, 3),
    ],
    "Priority showcase (5 processes)": [
        ("P1", 0, 10, 3), ("P2", 1, 1, 1), ("P3", 2, 2, 4), ("P4", 3, 1, 5), ("P5", 4, 5, 2),
    ],
    "Idle gaps (5 processes)": [
        ("P1", 2, 4, 2), ("P2", 3, 2, 1), ("P3", 12, 3, 3), ("P4", 13, 5, 1), ("P5", 25, 2, 2),
    ],
    "Convoy effect (5 processes)": [
        ("P1", 0, 24, 3), ("P2", 1, 3, 1), ("P3", 2, 3, 2), ("P4", 3, 2, 1), ("P5", 4, 1, 2),
    ],
    "Mixed workload (8 processes)": [
        ("P1", 0, 7, 3), ("P2", 2, 4, 1), ("P3", 4, 1, 4), ("P4", 5, 4, 2),
        ("P5", 6, 6, 5), ("P6", 9, 2, 1), ("P7", 11, 8, 3), ("P8", 14, 3, 2),
    ],
    # A long low-priority job and a steady stream of short urgent ones: P1 starves under
    # Priority (Preemptive), SRTF and MLFQ; aging or an MLFQ priority boost rescue it.
    "Starvation demo (8 processes)": [
        ("P1", 0, 6, 5), ("P2", 1, 2, 1), ("P3", 3, 2, 2), ("P4", 5, 2, 1),
        ("P5", 7, 2, 2), ("P6", 9, 2, 1), ("P7", 11, 2, 2), ("P8", 13, 2, 1),
    ],
}

DEFAULT_SAMPLE = "Classic textbook (4 processes)"


def sample_processes(name: str = DEFAULT_SAMPLE) -> list[Process]:
    try:
        rows = SAMPLE_DATASETS[name]
    except KeyError:
        raise ValidationError(f"Unknown sample dataset '{name}'.") from None
    return [Process(pid, at, bt, pr, f"Process {pid[1:]}") for pid, at, bt, pr in rows]


# --------------------------------------------------------------------------- random generator

@dataclass(frozen=True)
class RandomWorkloadConfig:
    count: int = 6
    max_arrival: int = 10
    min_burst: int = 1
    max_burst: int = 10
    min_priority: int = 1
    max_priority: int = 5
    seed: int | None = None

    def validate(self) -> None:
        errors = []
        if not 1 <= self.count <= MAX_PROCESSES:
            errors.append(f"Number of processes must be between 1 and {MAX_PROCESSES}.")
        if self.max_arrival < 0:
            errors.append("Maximum arrival time cannot be negative.")
        if self.min_burst < 1:
            errors.append("Minimum burst time must be at least 1.")
        if self.max_burst < self.min_burst:
            errors.append("Maximum burst time must be >= minimum burst time.")
        if self.max_priority < self.min_priority:
            errors.append("Maximum priority must be >= minimum priority.")
        if max(self.max_arrival, self.max_burst) > MAX_TIME_VALUE:
            errors.append("Time values are too large.")
        if errors:
            raise ValidationError(errors)


def generate_random_processes(cfg: RandomWorkloadConfig) -> list[Process]:
    """Generate a valid random workload (always includes an arrival at t = 0)."""
    cfg.validate()
    rng = random.Random(cfg.seed)
    processes = []
    for i in range(1, cfg.count + 1):
        arrival = 0 if i == 1 else rng.randint(0, cfg.max_arrival)
        processes.append(Process(
            pid=f"P{i}",
            arrival_time=arrival,
            burst_time=rng.randint(cfg.min_burst, cfg.max_burst),
            priority=rng.randint(cfg.min_priority, cfg.max_priority),
            name=f"Process {i}",
        ))
    return processes


# --------------------------------------------------------------------------- CSV

_COLUMN_ALIASES = {
    "pid": {"pid", "id", "process_id", "process id", "process"},
    "name": {"name", "process_name", "process name"},
    "arrival": {"arrival", "arrival_time", "arrival time", "at"},
    "burst": {"burst", "burst_time", "burst time", "bt", "cpu_burst"},
    "priority": {"priority", "prio", "pr"},
}


def _map_header(header: Sequence[str]) -> dict[str, int]:
    mapping: dict[str, int] = {}
    for index, raw in enumerate(header):
        cleaned = raw.strip().lower().lstrip("﻿")
        for field, aliases in _COLUMN_ALIASES.items():
            if cleaned in aliases and field not in mapping:
                mapping[field] = index
    missing = [f for f in ("pid", "arrival", "burst") if f not in mapping]
    if missing:
        raise ValidationError(
            "CSV header must contain columns for Process ID, Arrival Time and Burst Time "
            f"(missing: {', '.join(missing)}). Example header: pid,name,arrival_time,burst_time,priority"
        )
    return mapping


def _read_csv_text(path: Path) -> str:
    """Read a CSV as text: UTF-8 (with or without BOM), else Windows-1252 as saved by Excel."""
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise ValidationError(f"Could not read '{path.name}': {exc.strerror or exc}") from exc
    if b"\x00" in raw[:4096]:
        raise ValidationError(f"'{path.name}' is not a text CSV file.")
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValidationError(f"'{path.name}' is not a UTF-8 or Windows text CSV file.")


def _detect_delimiter(text: str) -> str:
    """Comma by default; semicolon or tab when the header clearly uses them (Excel locales)."""
    header = next((line for line in text.splitlines() if line.strip()), "")
    counts = {d: header.count(d) for d in (",", ";", "\t")}
    best = max(counts, key=counts.get)
    return best if counts[best] > 0 else ","


def load_processes_csv(path: str | Path) -> list[Process]:
    """Import processes from CSV. Raises ValidationError listing every bad row."""
    path = Path(path)
    text = _read_csv_text(path)
    rows = list(csv.reader(io.StringIO(text, newline=""), delimiter=_detect_delimiter(text)))
    rows = [r for r in rows if any(cell.strip() for cell in r)]
    if not rows:
        raise ValidationError(f"'{path.name}' is empty.")
    mapping = _map_header(rows[0])
    processes: list[Process] = []
    errors: list[str] = []

    def cell(row: list[str], field: str, default: str = "") -> str:
        idx = mapping.get(field)
        return row[idx].strip() if idx is not None and idx < len(row) else default

    for line_no, row in enumerate(rows[1:], start=2):
        try:
            processes.append(make_process(cell(row, "pid"), cell(row, "arrival"),
                                          cell(row, "burst"), cell(row, "priority", "0") or "0",
                                          cell(row, "name")))
        except ValidationError as exc:
            errors.extend(f"Row {line_no}: {msg}" for msg in exc.errors)
    if not errors and processes:
        try:
            validate_processes(processes)
        except ValidationError as exc:
            errors.extend(exc.errors)
    if not processes and not errors:
        errors.append(f"'{path.name}' contains a header but no process rows.")
    if errors:
        raise ValidationError(errors)
    return processes


def save_processes_csv(processes: Sequence[Process], path: str | Path) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["pid", "name", "arrival_time", "burst_time", "priority"])
        for p in processes:
            writer.writerow([p.pid, p.name, p.arrival_time, p.burst_time, p.priority])

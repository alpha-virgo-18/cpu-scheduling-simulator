"""Simulation history stored in cpu_scheduler.db (tables defined in database/store.py).

    simulations          one row per run: settings, summary metrics and owner (user_id)
    simulation_processes the process input and per-process results of a run
    simulation_segments  the execution timeline (Gantt segments) of a run

Every run belongs to the account that saved it (``user_id``). Runs saved before
accounts existed have no owner until a user imports them. The GUI always passes the
signed-in user as ``owner``; omitting it (``ALL``) is for tools and tests.
All statements are parameterised.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from core.metrics import compute_metrics
from core.models import (ExecutionSegment, PriorityOrder, Process, ProcessResult, ScheduleResult,
                         SchedulerConfig, SegmentKind)
from core.scheduler import with_trace
from database.store import (CorruptDatabaseError, StorageError, backup_corrupt_file, connect,
                            get_meta, set_meta)

# Historical name kept for the rest of the app: every database problem is a HistoryError.
HistoryError = StorageError
__all__ = ["ALL", "CorruptDatabaseError", "HistoryEntry", "HistoryError", "SimulationHistory"]


class _AllOwners:
    def __repr__(self) -> str:
        return "ALL"


ALL = _AllOwners()  # owner filter meaning "every run" (no filtering)
LEGACY_IMPORT_KEY = "legacy_import"  # pending | imported | declined


@dataclass(frozen=True)
class HistoryEntry:
    id: int
    created_at: str
    algorithm_key: str
    algorithm_name: str
    process_count: int
    time_quantum: int
    context_switch_enabled: bool
    context_switch_cost: int
    priority_order: str
    avg_waiting_time: float
    avg_turnaround_time: float
    avg_response_time: float
    cpu_utilization: float
    throughput: float
    total_time: int
    idle_time: int
    context_switches: int
    note: str | None
    params: dict = field(default_factory=dict)  # MLFQ / aging settings (params_json)

    @property
    def settings_text(self) -> str:
        parts = []
        if self.algorithm_key == "rr":
            parts.append(f"q={self.time_quantum}")
        if self.algorithm_key == "mlfq":
            quanta = self.params.get("mlfq_quanta") or []
            parts.append("/".join(str(q) if q else "FCFS" for q in quanta) or "MLFQ")
            if self.params.get("mlfq_boost"):
                parts.append(f"boost {self.params['mlfq_boost']}")
        if self.algorithm_key in ("priority_np", "priority_p") and self.params.get("aging_interval"):
            parts.append(f"aging {self.params['aging_interval']}")
        parts.append(f"CS={self.context_switch_cost}" if self.context_switch_enabled else "no CS")
        return ", ".join(parts)


def _params_json(config: SchedulerConfig) -> str:
    return json.dumps({"mlfq_quanta": list(config.mlfq_quanta), "mlfq_boost": config.mlfq_boost,
                       "aging_interval": config.aging_interval})


def _params(text: str | None) -> dict:
    """Stored MLFQ / aging settings; anything unreadable counts as the defaults."""
    try:
        data = json.loads(text or "{}")
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _config_with_params(config: SchedulerConfig, params: dict) -> SchedulerConfig:
    quanta = params.get("mlfq_quanta")
    values = {}
    if isinstance(quanta, list) and quanta and all(type(q) is int for q in quanta):
        values["mlfq_quanta"] = tuple(quanta)
    for key in ("mlfq_boost", "aging_interval"):
        if type(params.get(key)) is int:
            values[key] = params[key]
    return replace(config, **values)


def _owner_filter(owner) -> tuple[str, tuple]:
    """SQL condition (to follow WHERE ...) restricting rows to ``owner``."""
    if owner is ALL:
        return "", ()
    if owner is None:
        return " AND user_id IS NULL", ()
    return " AND user_id = ?", (int(owner),)


class SimulationHistory:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        try:
            with connect(self.db_path):
                pass
        except CorruptDatabaseError:
            raise
        except StorageError as exc:
            raise HistoryError(f"Cannot open history database '{self.db_path}': {exc}") from exc

    @staticmethod
    def backup_corrupt_file(db_path: str | Path) -> Path:
        """Rename a damaged database out of the way (never deletes it); return the backup path."""
        return backup_corrupt_file(db_path)

    # ------------------------------------------------------------------ write
    def save(self, result: ScheduleResult, note: str | None = None,
             owner: int | None = None) -> int:
        m, cfg = result.metrics, result.config
        with connect(self.db_path) as conn:
            if owner is not None and not conn.execute("SELECT 1 FROM users WHERE id = ?",
                                                      (owner,)).fetchone():
                raise HistoryError("Your account no longer exists in the database (was "
                                   "cpu_scheduler.db deleted or replaced?). Sign out and "
                                   "create the account again to save runs.")
            cur = conn.execute(
                """INSERT INTO simulations (created_at, algorithm_key, algorithm_name,
                   process_count, time_quantum, context_switch_enabled, context_switch_cost,
                   priority_order, avg_waiting_time, avg_turnaround_time, avg_response_time,
                   cpu_utilization, throughput, total_time, busy_time, idle_time,
                   overhead_time, context_switches, note, user_id, params_json)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (datetime.now().isoformat(timespec="seconds"), result.algorithm_key,
                 result.algorithm_name, m.process_count, cfg.time_quantum,
                 int(cfg.context_switch_enabled), cfg.context_switch_cost,
                 cfg.priority_order.value, m.avg_waiting_time, m.avg_turnaround_time,
                 m.avg_response_time, m.cpu_utilization, m.throughput, m.total_time,
                 m.busy_time, m.idle_time, m.overhead_time, result.context_switches, note,
                 owner, _params_json(cfg)))
            sim_id = cur.lastrowid
            conn.executemany(
                """INSERT INTO simulation_processes (simulation_id, position, pid, name,
                   arrival_time, burst_time, priority, first_start_time, completion_time)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                [(sim_id, i, r.pid, r.name, r.arrival_time, r.burst_time, r.priority,
                  r.first_start_time, r.completion_time)
                 for i, r in enumerate(result.process_results)])
            conn.executemany(
                """INSERT INTO simulation_segments (simulation_id, seq, kind, start_time,
                   end_time, pid, from_pid, to_pid) VALUES (?,?,?,?,?,?,?,?)""",
                [(sim_id, i, s.kind.value, s.start, s.end, s.pid, s.from_pid, s.to_pid)
                 for i, s in enumerate(result.segments)])
        return int(sim_id)

    def delete(self, sim_id: int, owner=ALL) -> bool:
        condition, params = _owner_filter(owner)
        with connect(self.db_path) as conn:
            return conn.execute(f"DELETE FROM simulations WHERE id = ?{condition}",
                                (sim_id, *params)).rowcount > 0

    def clear(self, owner=ALL) -> int:
        condition, params = _owner_filter(owner)
        with connect(self.db_path) as conn:
            return conn.execute(f"DELETE FROM simulations WHERE 1 = 1{condition}",
                                params).rowcount

    # ------------------------------------------------------------------ read
    def count(self, owner=ALL) -> int:
        condition, params = _owner_filter(owner)
        with connect(self.db_path) as conn:
            return int(conn.execute(f"SELECT COUNT(*) FROM simulations WHERE 1 = 1{condition}",
                                    params).fetchone()[0])

    def list_entries(self, limit: int | None = None, owner=ALL) -> list[HistoryEntry]:
        condition, params = _owner_filter(owner)
        sql = f"""SELECT id, created_at, algorithm_key, algorithm_name, process_count,
                  time_quantum, context_switch_enabled, context_switch_cost, priority_order,
                  avg_waiting_time, avg_turnaround_time, avg_response_time, cpu_utilization,
                  throughput, total_time, idle_time, context_switches, note, params_json
                  FROM simulations WHERE 1 = 1{condition} ORDER BY id DESC"""
        if limit is not None:
            sql += " LIMIT ?"
            params = (*params, int(limit))
        with connect(self.db_path) as conn:
            rows = conn.execute(sql, params).fetchall()
        entries = []
        for row in rows:
            values = dict(row)
            values["params"] = _params(values.pop("params_json"))
            values["context_switch_enabled"] = bool(values["context_switch_enabled"])
            entries.append(HistoryEntry(**values))
        return entries

    def load(self, sim_id: int, owner=ALL) -> ScheduleResult:
        """Rebuild a full ScheduleResult (processes, timeline, metrics) from the database."""
        condition, params = _owner_filter(owner)
        with connect(self.db_path) as conn:
            sim = conn.execute(f"SELECT * FROM simulations WHERE id = ?{condition}",
                               (sim_id, *params)).fetchone()
            if sim is None:
                raise HistoryError(f"Simulation #{sim_id} does not exist.")
            procs = conn.execute("SELECT * FROM simulation_processes WHERE simulation_id = ? "
                                 "ORDER BY position", (sim_id,)).fetchall()
            segs = conn.execute("SELECT * FROM simulation_segments WHERE simulation_id = ? "
                                "ORDER BY seq", (sim_id,)).fetchall()
        try:
            return self._rebuild(sim, procs, segs)
        except (ValueError, TypeError, KeyError) as exc:
            raise HistoryError(f"Simulation #{sim_id} is damaged and cannot be opened: {exc}") from exc

    # ------------------------------------------------------------------ runs from before accounts
    def unowned_count(self) -> int:
        """Runs saved before accounts existed (no owner yet)."""
        return self.count(owner=None)

    def claim_unowned(self, owner: int) -> int:
        """Give every unowned run to ``owner``; returns how many were imported."""
        with connect(self.db_path) as conn:
            moved = conn.execute("UPDATE simulations SET user_id = ? WHERE user_id IS NULL",
                                 (int(owner),)).rowcount
            set_meta(conn, LEGACY_IMPORT_KEY, "imported")
        return moved

    def legacy_import_state(self) -> str:
        with connect(self.db_path) as conn:
            return get_meta(conn, LEGACY_IMPORT_KEY, "pending")

    def set_legacy_import_state(self, state: str) -> None:
        if state not in ("pending", "imported", "declined"):
            raise ValueError(state)
        with connect(self.db_path) as conn:
            set_meta(conn, LEGACY_IMPORT_KEY, state)

    def pre_accounts_backup(self) -> str | None:
        """File name of the copy written when the database was upgraded for accounts."""
        with connect(self.db_path) as conn:
            return get_meta(conn, "pre_accounts_backup")

    @staticmethod
    def _rebuild(sim, procs, segs) -> ScheduleResult:
        config = _config_with_params(
            SchedulerConfig(time_quantum=sim["time_quantum"],
                            context_switch_enabled=bool(sim["context_switch_enabled"]),
                            context_switch_cost=sim["context_switch_cost"],
                            priority_order=PriorityOrder(sim["priority_order"])),
            _params(sim["params_json"]))
        processes = tuple(Process(r["pid"], r["arrival_time"], r["burst_time"], r["priority"],
                                  r["name"]) for r in procs)
        results = tuple(ProcessResult(r["pid"], r["name"], r["arrival_time"], r["burst_time"],
                                      r["priority"], r["first_start_time"], r["completion_time"])
                        for r in procs)
        segments = tuple(ExecutionSegment(SegmentKind(s["kind"]), s["start_time"], s["end_time"],
                                          s["pid"], s["from_pid"], s["to_pid"]) for s in segs)
        # MLFQ: the queue record is not stored; re-running the deterministic schedule
        # restores it (only if it reproduces the stored timeline exactly).
        return with_trace(ScheduleResult(
            algorithm_key=sim["algorithm_key"], algorithm_name=sim["algorithm_name"],
            processes=processes, config=config, segments=segments, process_results=results,
            context_switches=sim["context_switches"],
            metrics=compute_metrics(results, segments, sim["context_switches"])))

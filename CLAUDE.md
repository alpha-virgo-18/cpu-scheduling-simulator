# CLAUDE.md — CPU Scheduling Simulator

Guidance for AI assistants and contributors working in this repository.

## Commands
- Run the app: `run.bat` or `venv\Scripts\python.exe main.py`
- Run tests: `venv\Scripts\python.exe -m pytest` (about 7 minutes)
- GUI tests run headless via `QT_QPA_PLATFORM=offscreen` with the Windows fonts
  (`QT_QPA_FONTDIR`), both set in `tests/conftest.py`. The `app_window` fixture signs in a
  test account; the `dialogs` fixture replaces modal dialogs with recorders.
- Exploratory QA run: `venv\Scripts\python.exe tools\qa_harness.py exports\qa` (~10 min).
- Desktop app + installer: `venv\Scripts\python.exe packaging\build.py` (PyInstaller one-folder build in `build\dist\`, Inno Setup `Setup.exe` in `exports\installer\`). The installed (frozen) app keeps its data in `%LOCALAPPDATA%\CPU Scheduling Simulator` (`main.data_dir`); from source it stays in the project folder. Pages are imported by name, so the spec lists `gui` submodules as hidden imports.

## Architecture rules
- `core/` and `algorithms/` are pure Python: **no Qt imports**. All scheduling logic lives there.
- `auth/` is pure Python (no Qt, no SQL): password/recovery-code hashing (scrypt), session
  tokens, input validation, `AccountError`. The "Remember me" token file is encrypted with
  Windows DPAPI (`auth/secure_store.py`); never write the token in plain text.
- `gui/` never contains scheduling logic; it calls `core.scheduler.run_algorithm()` / `run_all()`.
- `visualization/` draws on plain Matplotlib `Figure`/`Axes` objects so the same drawing code
  serves the Qt widgets and the PDF exporter. Only drawing modules import Matplotlib
  (`visualization/mpl_setup.py`); `chart_theme.py` must stay Matplotlib-free so start-up is fast.
- `database/` is the only package that talks to SQLite (parameterized queries only).
  `store.py` owns connections, the schema (`PRAGMA user_version`, now 3) and migrations (with a
  backup copy before upgrading); `history.py` and `accounts.py` use it. Every database problem
  is a `HistoryError` (= `StorageError`). MLFQ / aging settings of a run are stored in
  `simulations.params_json`; the MLFQ queue record (`ScheduleResult.trace`) is not stored but
  rebuilt on load by re-running the schedule (`core.scheduler.with_trace`).
- GUI pages reach history and accounts solely through `AppState`, which scopes history to the
  signed-in user (`history_entries`, `load_history`, `delete_history`, `clear_history`, ...).
  Guests can simulate but nothing is saved.
- Accounts are local. Never store or log plain passwords, recovery codes or session tokens.
- `reports/exporter.py` handles CSV and PDF export (escape user text in PDF paragraphs).
- Pages are created lazily: `window.pages[key]` builds a page on first access.
- Dialogs are in-app (`gui/dialogs.py`): a `DialogCard` on a dimmed layer inside the window
  (`run_dialog` waits for the answer; `confirm` / `show_error` in `gui.widgets` use it). Never
  use `QMessageBox`, `QInputDialog` or new `QDialog` subclasses — `tests/test_dialogs.py`
  fails if one appears. Only file pickers stay native (`QFileDialog`).
- Windows title bars follow the theme via `gui/window_chrome.py` (per-window DWM setting);
  `main()` sets the process's taskbar identity so the taskbar shows `assets/app.ico`.
- Logo: `tools/make_logo.py build` regenerates `assets/logo.svg`, `logo-small.svg` (16–32 px
  drawing), `logo.png` (PDFs) and `app.ico`. Show it with `LogoMark(size)`.
- Icons are Segoe Fluent Icons glyphs (`gui.theme.Icons`) with Segoe MDL2 Assets as the
  Windows 10 fallback; `tests/test_icons.py` fails if a glyph is missing from either font.
  Create buttons with `button()` (an `AppButton`: its accessible name is the label without
  the glyph); icon-only buttons need a tooltip. Give text fields an accessible name.
- Notices: `state.notify` (done, ✓), `state.hint` (pointer, ⓘ), `state.warn` (problem, ⚠).
- Qt returns enum data stored in a `QComboBox` as its plain string value: convert it back
  (`PriorityOrder(combo.currentData())`) before putting it into a `SchedulerConfig`.
- Styling: one app-wide style sheet (`gui/theme.py`). Do not call `setStyleSheet` on single
  widgets for dynamic colours — set a property and add a rule (see `_slot_rules`). Keep a single
  font family in the `*` rule (fallback lists there make start-up and theme changes 2-3x slower).

## Scheduling conventions (keep consistent — tests depend on them)
- Times are non-negative integers; burst > 0; quantum >= 1; switch cost >= 0.
- Timeline starts at t = 0. Total time = completion time of the last process.
- Tie-breaking: algorithm key, then arrival time, then natural PID order (P2 < P10).
- Preemption only when the challenger is *strictly* better on the primary key.
- Round Robin: processes arriving at the instant a quantum expires are queued **before**
  the preempted process. At most 20,000 time slices per run.
- Context switch = dispatcher loads a process different from the one whose context is
  on the CPU. The first dispatch and dispatches after an idle period are not switches.
- Switch overhead is inserted as a CONTEXT_SWITCH segment; it is never counted as busy time.
- Decision is taken when the switch starts; for preemptive algorithms arrivals during the
  switch are re-checked as soon as it ends.
- MLFQ (`algorithms/mlfq.py`): new processes join the tail of Q0; allotment per level is counted
  across interruptions; using it up moves a process to the tail of the next level (last level:
  round robin, or FCFS when its quantum is 0); a process preempted by a higher level waits at
  the FRONT of its level; the boost (every S units) moves everything below Q0 to the tail of Q0
  (Q1 first). Same instant: arrivals, then the process that ran, then the boost. Every queue
  placement is recorded as a `QueueEvent` for playback.
- Aging (`core/aging.py`, both priority algorithms): effective rank = base rank − ⌊waited / k⌋,
  waited = t − arrival − executed (includes switch time), never better than the most urgent
  priority in the workload; a running process does not age. Strict preemption as usual.
- MLFQ runs are limited like Round Robin (`validate_mlfq_slices`); any run is capped at
  `MAX_SEGMENTS` timeline blocks (`ScheduleTooLargeError`).
- Fairness (`core/metrics.py`): max WT, WT std dev (population), normalized TAT = TAT / BT,
  Jain's index over x = BT / TAT. Starvation flag: WT > threshold (user value, or twice the
  average WT of all runs being compared — one threshold for every run in a comparison).

## Testing
- Every algorithm has hand-calculated tests in `tests/` plus randomized invariant checks
  (`core/invariants.py`) and a cross-check against the tick-by-tick reference schedulers in
  `tests/reference_impl.py` (MLFQ and aging included). Never hardcode expected values that were
  not worked out by hand.
- Every fixed bug gets a regression test (`tests/test_qa_regressions.py`, `tests/test_gui_qa.py`).

<img src="assets/logo.png" width="96" alt="CPU Scheduling Simulator logo">

# CPU Scheduling Simulator

A desktop application for learning and comparing CPU scheduling algorithms.
You enter a set of processes, choose an algorithm, and the simulator shows the
resulting schedule as an interactive Gantt chart, replays it step by step, and
computes the standard performance and fairness metrics. All seven algorithms —
including a multilevel feedback queue — can be compared on the same workload, and
every run can be saved, reopened and exported.

Windows desktop app · Python 3.12+ · PySide6 · Matplotlib · SQLite

**Download:** [cpu-scheduling-simulator-plum.vercel.app](https://cpu-scheduling-simulator-plum.vercel.app)
(Windows 10/11 installer, from the [latest release](https://github.com/alpha-virgo-18/cpu-scheduling-simulator/releases/latest)) ·
Website source: [cpu-scheduling-simulator-website](https://github.com/alpha-virgo-18/cpu-scheduling-simulator-website)

> **This is an educational simulation.** It models scheduling on a single
> simulated CPU. It does not read, control or modify the Windows scheduler or any
> real process. The only real readings in the app are the clearly labelled
> host CPU and memory figures on the Dashboard (via `psutil`).

![Dashboard](assets/screenshots/dark_dashboard.png)

---

## Contents
1. [Problem statement](#problem-statement)
2. [Objectives](#objectives)
3. [Features](#features)
4. [Technologies](#technologies)
5. [Installation](#installation)
6. [Running the application](#running-the-application)
7. [Accounts and privacy](#accounts-and-privacy)
8. [Using the simulator](#using-the-simulator)
9. [Architecture](#architecture)
10. [Algorithms](#algorithms)
11. [Scheduling conventions and tie-breaking](#scheduling-conventions-and-tie-breaking)
12. [Context switching](#context-switching)
13. [Metrics and formulas](#metrics-and-formulas)
14. [Worked example](#worked-example)
15. [Testing](#testing)
16. [Screenshots](#screenshots)
17. [Limitations](#limitations)
18. [Future enhancements](#future-enhancements)

---

## Problem statement
When several processes are ready to run, the operating system must decide which
one gets the CPU next. Different policies (first come first served, shortest job
first, round robin, priority) trade off average waiting time, responsiveness and
fairness differently, and the effect of a policy is hard to see from formulas
alone. Students usually work these schedules out by hand on paper, which is slow
and error-prone for anything beyond four or five processes.

This project provides a tool that computes the schedules correctly, shows them
visually, explains each scheduling decision, and lets the user compare policies
on identical input.

## Objectives
- Implement FCFS, SJF, SRTF, Round Robin, Priority scheduling (non-preemptive and
  preemptive, optionally with aging) and a Multilevel Feedback Queue as separate,
  independently tested modules.
- Compute completion, turnaround, waiting and response time per process, plus CPU
  utilisation, throughput, idle time and context switches.
- Visualise schedules with an interactive Gantt chart and a step-by-step replay that
  shows process states and the ready queue at every moment.
- Model context-switch overhead as an optional, configurable simulation parameter.
- Show starvation and its remedies (aging, MLFQ priority boost) with fairness measures,
  and the Round Robin quantum trade-off with a quantum sweep.
- Compare all algorithms on the same workload without claiming any one is
  universally best.
- Store simulation history in SQLite and export results to CSV and PDF.
- Verify every calculation with hand-worked tests and an independent reference
  implementation.

## Features
| Page | What it does |
|---|---|
| **Dashboard** | Workload and latest-run statistics, recent-runs trend chart, burst-time distribution, recent history, quick actions, live host CPU/RAM (labelled as real, not simulated). |
| **Process Manager** | Add, edit, delete, clear, search and sort processes; inline validation; six built-in sample datasets (including a starvation demo); random generator with preview; CSV import and export. |
| **Scheduling Algorithms** | Choose an algorithm (with description, tie-breaking rule, strengths and weaknesses), set the time quantum and priority direction, enable context-switch overhead and compare results with and without it. Configure the **MLFQ** (2–4 levels, quantum per level, FCFS or round-robin bottom level, priority boost) and **aging**; compare a priority run with and without aging; run a **Round Robin quantum sweep** (average times and context switches for every quantum, with the knee and the 80 % rule marked, one click to apply). |
| **Simulation** | Gantt chart (zoom, pan, hover details, time labels, per-process rows, PNG/SVG/PDF export) and playback: play, pause, resume, reset, step forward/back by time unit or by event, speed 0.5×–16×, scrubber. Shows the running process, ready queue in pick order, completed and not-yet-arrived processes, a state table with progress, and a log of state transitions. MLFQ runs show one queue per level, each process's level and every demotion and boost; priority runs show the current (aged) priority and every aging step. Possibly starving processes are marked ⚠ in the Gantt chart. |
| **Performance Analysis** | Metrics with formulas, fairness and starvation (longest wait, waiting-time spread, normalized turnaround, Jain's fairness index, processes above the starvation threshold), turnaround split into execution and waiting per process, response time per process, CPU time breakdown, per-process table and automatically generated observations. Works for the current run or any saved run. |
| **Algorithm Battle** | Runs all seven algorithms on the same processes and settings; tables for performance and for fairness with the best value per measure marked; small-multiple bar charts; one shared starvation threshold; notes on the trade-offs. |
| **Simulation History** | Saved runs from SQLite: open, delete (with confirmation), clear all, compare up to 8 selected runs side by side. |
| **Sign-in screen** | Sign in, create an account, reset a forgotten password with a recovery code, continue with Google (optional) or as a guest. |
| **Guided tour** | Offered on first use (Start / Not Now / Don't Show Again): thirteen steps that dim the window and highlight the real controls — from loading processes to fairness, MLFQ, aging and the quantum sweep — with Back / Next / Skip, keyboard control and optional “do it for me” actions. Replay it from Settings or About. |
| **Settings** | Account (name, e-mail, change password, sign out), dark/light theme, auto-save to history, default Gantt options, help (tour, user manual), data locations, reset. |
| **About** | Algorithms, OS concepts, conventions, formulas and technology used. |
| **User Manual** | An illustrated PDF ([docs/User_Manual.pdf](docs/User_Manual.pdf)) opened from the sidebar, Settings or About. |
| **Dialogs and notices** | Every question and message opens inside the window in the app's theme (the page behind is dimmed): Esc cancels, Enter presses the highlighted button, Tab stays in the dialog, and for delete / clear / reset / sign out the highlighted button is Cancel. Notices show ✓ (done), ⓘ (hint) or ⚠ (problem). Only file pickers are the standard Windows ones. The Windows title bar turns dark in dark theme. |

Exports: process list, per-process results, metrics (with fairness), timeline and
comparison as CSV; a full PDF report (settings including MLFQ levels and aging, input
table, Gantt chart with starvation flags, metrics with formulas, fairness and starvation,
per-process results, charts and observations).

## Technologies
| Purpose | Library |
|---|---|
| Language | Python 3.12+ (developed on 3.14) |
| GUI | PySide6 (Qt Widgets, Fusion style with a custom stylesheet) |
| Charts | Matplotlib (embedded with the QtAgg backend; Agg for PDF images) |
| Numerics | NumPy (used by Matplotlib) |
| Host readings | psutil (Dashboard only) |
| PDF reports | ReportLab |
| Storage | SQLite through Python's built-in `sqlite3` |
| Google sign-in | google-auth (ID-token verification), requests |
| Tests | pytest |

## Installation
Requirements: Windows 10 or 11 and Python 3.12 or newer. No administrator rights
are needed; everything installs into a virtual environment inside the project folder.

```bat
cd path\to\CPU_Scheduling_Simulator
python -m venv venv
venv\Scripts\python.exe -m pip install --upgrade pip
venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Running the application
Double-click **`run.bat`**, or from a terminal in the project folder:

```bat
run.bat
```
or
```bat
venv\Scripts\python.exe main.py
```
With the virtual environment activated (`venv\Scripts\activate`), `python main.py`
also works.

On start the app shows the **sign-in screen** (or signs you straight in if you chose
“Remember me” last time). The app creates these files next to `main.py`; all are ignored
by Git:

| File | Contents |
|---|---|
| `cpu_scheduler.db` | accounts and every account's simulation history (SQLite) |
| `settings.json` | preferences used on the sign-in screen and by guests |
| `session.json` | the “Remember me” sign-in token (deleted when you sign out) |
| `cpu_scheduler.pre-accounts-<date>.db` | backup written once if an older history database is upgraded |
| `cpu_scheduler.corrupt-<date>.db` | a damaged database you chose to keep aside |
| `config/google_oauth_client.json` | *you* add this to enable Google sign-in (never commit it) |

### Installed desktop app (Setup.exe)
`exports\installer\CPU_Scheduling_Simulator_Setup_<version>.exe` installs the simulator like any
Windows program: no Python needed and no administrator rights. It installs for the current user
in `%LOCALAPPDATA%\Programs\CPU Scheduling Simulator`, with a Start-menu entry, an optional
desktop icon and an uninstaller (Settings → Apps). The installed app keeps its database,
settings, “Remember me” session and log file (`app.log`) in
`%LOCALAPPDATA%\CPU Scheduling Simulator`; uninstalling keeps that folder. Google sign-in uses
the OAuth client shipped with the app (a copy of `config/google_oauth_client.json` placed in the
data folder's `config` subfolder takes priority). Windows may show “Windows protected your PC”
because the installer is not code-signed: choose **More info → Run anyway**.

To build it (PyInstaller in the venv and [Inno Setup 6](https://jrsoftware.org/isinfo.php)):
```bat
venv\Scripts\python.exe -m pip install pyinstaller
venv\Scripts\python.exe packaging\build.py
```
Before building, `pip-audit` (if installed: `venv\Scripts\python.exe -m pip install pip-audit`)
checks every installed library against the public vulnerability database and stops the build
if one is affected; after building, the app's `--self-test` runs. The app folder is written to
`build\dist\`, the installer and its checksum file (`.sha256`) to `exports\installer\`.

**Checking a download.** The installer is not code-signed, so share it from one place only and
publish its SHA-256 checksum with it. Users can compare it in PowerShell:
```powershell
Get-FileHash .\CPU_Scheduling_Simulator_Setup_1.0.0.exe -Algorithm SHA256
```
The `Hash` shown must equal the value in `CPU_Scheduling_Simulator_Setup_1.0.0.exe.sha256`;
if it differs, the file was changed and must not be run. The recipe
is `packaging\cpu_scheduler.spec` (PyInstaller, one folder, no console) and
`packaging\installer.iss` (Inno Setup); the version number is in `packaging\build.py`.

## Accounts and privacy
- **Create an account** with your name, e-mail and a password (at least 8 characters).
  Your simulation history and preferences (theme, quantum, Gantt options, …) belong to your
  account and are private: other accounts on the same computer cannot see them.
- **Accounts are local.** They are stored only in `cpu_scheduler.db` on this computer;
  nothing is sent over the internet.
- **Passwords are never stored.** Only a salted *scrypt* hash is kept; comparisons are
  constant-time. After 5 wrong passwords the account is locked for 5 minutes.
- **Recovery code.** At sign-up you get a one-time code such as `K7Q2M-9XWPA-3HZRT-B6N4C`.
  With it, “Forgot password?” lets you choose a new password (you then receive a new code).
  Without the code a password cannot be recovered.
- **Remember me** keeps you signed in on this computer for 30 days using a random token;
  the database stores only its SHA-256 digest, and the token file (`session.json`) is encrypted
  with Windows DPAPI for your Windows account, so a copied file does not work for another user
  or on another computer. Leave it unticked on shared computers.
- **Continue with Google** (optional) opens Google's sign-in page in your web browser
  (OAuth 2.0 for desktop apps with PKCE; the app never sees your Google password). New Google
  users get an account automatically; if the e-mail already belongs to a local account, its
  password is asked once to link the two. Only the Google account ID, e-mail, name and picture
  URL are stored. It needs a free Google Cloud OAuth client — follow
  [docs/GOOGLE_SIGN_IN_SETUP.md](docs/GOOGLE_SIGN_IN_SETUP.md); until then the button is disabled.
- **Guest mode** gives full access to the simulator, but nothing is saved to history.
- **Sign out** from the sidebar (account box) or Settings → Account. The workspace is cleared;
  saved runs stay in your history. **Clear My History** deletes only your own runs.
- **Upgrading:** runs saved before accounts existed are kept (and backed up). The first time
  someone signs in they are asked whether to import them into their account.

## Using the simulator
New here? Accept the **guided tour** when it is offered, or read the
[User Manual](docs/User_Manual.pdf). In short:

0. **Sign in**, create an account, or continue as a guest.
1. **Process Manager** → load a sample dataset, generate random processes, import
   `assets/sample_processes.csv`, or type processes into the form.
   PIDs must be unique, arrival time ≥ 0, burst time > 0, priority a whole number.
2. **Scheduling Algorithms** → pick an algorithm and its parameters → **Run Simulation**.
3. **Simulation** → inspect the Gantt chart, press **Play** or step through events.
4. **Performance Analysis** → see the metrics and per-process breakdown.
5. **Algorithm Battle** → compare all algorithms on the same workload.
6. Export the run as CSV or PDF from the **Export** menu, or reopen it later from
   **Simulation History**.

CSV import accepts the columns `pid, arrival_time, burst_time` and optionally
`name, priority` (common aliases such as `Process ID`, `AT`, `BT` are recognised).
Every invalid row is reported with its row number.

## Architecture
```
CPU_Scheduling_Simulator/
├── main.py                  # entry point: paths, exception hook, window creation
├── run.bat                  # Windows launcher (uses venv)
├── core/                    # pure Python, no Qt
│   ├── models.py            # Process, ExecutionSegment, SchedulerConfig, ScheduleResult
│   ├── process.py           # validation, sample datasets, random generator, CSV I/O
│   ├── timeline.py          # TimelineBuilder: records segments, idle, context switches
│   ├── scheduler.py         # algorithm registry, run_algorithm(), run_all()
│   ├── metrics.py           # performance and fairness metrics, starvation threshold
│   ├── aging.py             # aging rule shared by the algorithm and the playback
│   ├── sweep.py             # Round Robin quantum sweep, knee, 80 % rule
│   ├── invariants.py        # verify_schedule(): consistency checks on any result
│   ├── simulation.py        # SimulationPlayer: state of the system at any time t
│   └── analysis.py          # generated observations, aging comparison
├── algorithms/              # one module per policy, each with its own selection logic
│   ├── fcfs.py  sjf.py  srtf.py  round_robin.py  priority.py  mlfq.py
├── visualization/           # Matplotlib drawing on plain Figure/Axes objects
│   ├── chart_theme.py  gantt_chart.py  performance_graph.py
├── auth/                    # pure Python: password hashing, tokens, input rules, Google OAuth flow
├── database/                # the only package that talks to SQLite
│   ├── store.py             # connections, schema version, migrations
│   ├── history.py           # simulation history (per account)
│   └── accounts.py          # users, sessions, per-user settings
├── reports/                 # exporter.py (CSV, PDF report), manual.py (user manual), fonts.py
├── gui/                     # PySide6 pages, sign-in screen, tour, in-app dialogs, widgets, theme
├── tests/                   # pytest suite (hand-calculated + reference cross-checks)
├── tools/qa_harness.py      # exploratory GUI QA run (screenshots, timings, findings)
├── tools/make_logo.py       # builds the logo files (SVG, PNG, multi-size app.ico)
├── docs/                    # user manual (+ build script), QA report, setup guides
└── assets/                  # logo, app icon, sample CSV, screenshots
```

Design rules:
- **Scheduling logic lives only in `algorithms/` and `core/`.** The GUI never
  computes a schedule; it calls `core.scheduler.run_algorithm()` or `run_all()`.
- Each algorithm decides *which* process runs next in its own module. The shared
  `TimelineBuilder` only records what the algorithm decided (segments, idle gaps,
  context switches) and builds the uniform `ScheduleResult`.
- Every algorithm returns the same structure: execution segments (process, idle,
  context switch), per-process results, context-switch count and metrics.
- Drawing code takes a Matplotlib `Axes`, so the same function draws the chart in
  the app and in the PDF report.
- `gui/app_state.py` holds the current processes, settings and results and notifies
  pages through Qt signals; pages redraw charts lazily when they become visible.
- SQLite access uses parameterised queries only. Schema (version 3): `users`, `sessions`,
  `app_meta`, `simulations` (with the owner `user_id` and `params_json` for the MLFQ and
  aging settings of the run), `simulation_processes`, `simulation_segments` (foreign keys
  with cascade delete). Upgrading an older database first writes a backup copy next to it.
- Pages are created the first time they are opened, so the sign-in screen appears in about
  a second; Matplotlib and ReportLab load only when a page that uses them is first opened.

## Algorithms
| Algorithm | Type | Selects | Notes |
|---|---|---|---|
| **FCFS** – First Come First Served | Non-preemptive | earliest arrival | Simple and fair in order; short jobs can wait behind a long one (convoy effect). |
| **SJF** – Shortest Job First | Non-preemptive | smallest burst time | Minimises average waiting time among non-preemptive policies when all jobs are available; long jobs can starve. |
| **SRTF** – Shortest Remaining Time First | Preemptive | smallest remaining time | Preempts when a new arrival has *strictly* less remaining time than the running process. Lowest average waiting time, but more switches. |
| **RR** – Round Robin | Preemptive | FIFO, at most one quantum each | Good response time and fairness; performance depends on the quantum. |
| **Priority (NP)** | Non-preemptive | highest priority | Priority direction is configurable (lower number = higher priority by default). |
| **Priority (P)** | Preemptive | highest priority | Preempts when an arrival has *strictly* higher priority. Low-priority jobs can starve unless aging is on. |
| **MLFQ** – Multilevel Feedback Queue | Preemptive | front of the highest non-empty level | 2–4 levels; a process that uses its level's whole quantum moves down one level. Short jobs finish first without knowing burst times; a priority boost prevents starvation. |

**Aging** (option for both priority algorithms): a waiting process's priority improves by
one step for every *k* time units it has waited (waiting = time in the system minus time on
the CPU, including dispatcher overhead). It never passes the most urgent priority in the
workload, and a running process does not age. In the preemptive variant a process that ages
to a *strictly* higher priority than the running one preempts it at that moment.

**MLFQ rules** (`algorithms/mlfq.py`): a new process joins the back of Q0; the allotment of
a level is counted across interruptions; a process preempted by a higher level keeps its
level and unused quantum and waits at the **front** of its level; the priority boost moves
every process below Q0 to the back of Q0 (Q1 first, then Q2, …) with a fresh quantum; at the
same instant arrivals are queued first, then the process that just ran is put back, then
the boost is applied. The last level is FCFS when its quantum is 0, otherwise round robin.

## Scheduling conventions and tie-breaking
These rules make every result deterministic and reproducible:
- Times are non-negative integers; burst time > 0; quantum ≥ 1; switch cost ≥ 0.
- The timeline starts at t = 0. If no process has arrived yet, the CPU is idle.
  Total time = completion time of the last process.
- **Ties** are broken by the algorithm's key, then by **arrival time**, then by
  **natural PID order** (P2 before P10).
- **Preemption** happens only when the challenger is *strictly* better. On a tie
  the running process keeps the CPU.
- **Round Robin**: a process that arrives at the same instant a quantum expires
  joins the ready queue **before** the preempted process. If only one process is
  ready when its quantum expires, it continues without a context switch.
- Waiting means *ready and waiting for the CPU*. There is no I/O and no blocked state;
  the states are **New → Ready → Running → Completed**.
- **Starvation flag:** a process counts as possibly starving when its waiting time is
  above the threshold — a value you set, or automatically twice the average waiting time.
  When several runs are compared (battle, aging comparison), one threshold computed from
  all of them is used for every run.

## Context switching
A **context switch** is counted when the dispatcher loads a process that is
different from the one whose context is currently on the CPU.
- The first dispatch of the simulation is **not** a switch (nothing to save).
- A dispatch after the CPU was idle is **not** a switch (the idle CPU holds no context).
- A process that continues after its quantum expires (nothing else ready) is not a switch.

**Overhead** (optional, Scheduling Algorithms page): when enabled with cost *c*,
each switch inserts a *c*-unit `CONTEXT_SWITCH` segment before the incoming process.
That time is shown in the Gantt chart (cross-hatched) but is **not** useful work:
it is excluded from busy time, so it lowers CPU utilisation and delays later
processes. The scheduling decision is taken when the switch starts; for preemptive
algorithms, arrivals during the switch are re-checked as soon as it ends.

The cost is a parameter of the simulation, not a measurement of a real switch on
this computer.

## Metrics and formulas
For each process (AT = arrival, BT = burst, CT = completion):

| Metric | Formula |
|---|---|
| Turnaround time | TAT = CT − AT |
| Waiting time | WT = TAT − BT |
| Response time | RT = first time on CPU − AT |

For the whole run (n processes):

| Metric | Formula |
|---|---|
| Average WT / TAT / RT | sum over processes ÷ n |
| Total time | completion time of the last process (timeline starts at 0) |
| Busy time | time spent executing processes (sum of bursts) |
| Idle time | time with no process ready |
| Overhead time | context switches × switch cost |
| CPU utilisation | busy time ÷ total time × 100 % |
| Throughput | n ÷ total time (processes per time unit) |

Busy + idle + overhead always equals total time; the test suite checks this for
every run.

## Worked example
The built-in **Classic textbook** dataset:

| PID | Arrival | Burst | Priority |
|---|---|---|---|
| P1 | 0 | 5 | 2 |
| P2 | 1 | 3 | 1 |
| P3 | 2 | 8 | 4 |
| P4 | 3 | 6 | 3 |

**FCFS** runs P1 0–5, P2 5–8, P3 8–16, P4 16–22.
Waiting times: P1 = 0, P2 = 5 − 1 = 4, P3 = 8 − 2 = 6, P4 = 16 − 3 = 13 →
average 23 ÷ 4 = **5.75**. Turnaround: 5, 7, 14, 19 → average **11.25**.
Utilisation 22 ÷ 22 = 100 %, throughput 4 ÷ 22 = 0.182, 3 context switches.

**Round Robin, quantum 2** (ready queue shown after each slice):

| Time | Runs | Ready queue afterwards |
|---|---|---|
| 0–2 | P1 | P2, P3, P1 (P3 arrived at 2, queued before P1) |
| 2–4 | P2 | P3, P1, P4, P2 |
| 4–6 | P3 | P1, P4, P2, P3 |
| 6–8 | P1 | P4, P2, P3, P1 |
| 8–10 | P4 | P2, P3, P1, P4 |
| 10–11 | P2 (done) | P3, P1, P4 |
| 11–13 | P3 | P1, P4, P3 |
| 13–14 | P1 (done) | P4, P3 |
| 14–16 | P4 | P3, P4 |
| 16–18 | P3 | P4, P3 |
| 18–20 | P4 (done) | P3 |
| 20–22 | P3 (done) | — |

Completion: P1 = 14, P2 = 11, P3 = 22, P4 = 20.
Waiting: 9, 7, 12, 11 → average **9.75**. Response: 0, 1, 2, 5 → average **2.00**.
12 dispatches, the first is not a switch → **11 context switches**.

Summary for this dataset (quantum 2, no overhead):

| Algorithm | Avg WT | Avg TAT | Avg RT | Switches |
|---|---|---|---|---|
| FCFS | 5.75 | 11.25 | 5.75 | 3 |
| SJF | 5.25 | 10.75 | 5.25 | 3 |
| SRTF | 5.00 | 10.50 | 4.25 | 4 |
| RR (q = 2) | 9.75 | 15.25 | 2.00 | 11 |
| Priority NP | 5.25 | 10.75 | 5.25 | 3 |
| Priority P | 5.00 | 10.50 | 4.25 | 4 |
| MLFQ (2 / 4 / FCFS) | 9.25 | 14.75 | 1.50 | 8 |

**MLFQ** (Q0 q = 2, Q1 q = 4, Q2 FCFS): P1 0–2, P2 2–4, P3 4–6, P4 6–8 (each uses its Q0
quantum and moves to Q1), P1 8–11, P2 11–12, P3 12–16 (moves to Q2), P4 16–20, P3 20–22.

SRTF has the lowest waiting time here, while MLFQ and Round Robin respond fastest:
which algorithm is "best" depends on the metric that matters. Fairness for FCFS on this
data: longest wait 13 (P4), waiting-time standard deviation √(88.75 ÷ 4) ≈ 4.71, average
normalized turnaround (1 + 7/3 + 14/8 + 19/6) ÷ 4 ≈ 2.06, Jain's index ≈ 0.833.

With a **1-unit context-switch cost**, FCFS becomes P1 0–5, CS 5–6, P2 6–9,
CS 9–10, P3 10–18, CS 18–19, P4 19–25: average waiting rises to 29 ÷ 4 = 7.25,
utilisation drops to 22 ÷ 25 = 88 %.

All of these numbers are asserted in the test suite.

## Testing
```bat
venv\Scripts\python.exe -m pytest
```
The suite (about 400 tests, roughly 7–11 minutes depending on the machine) contains:
- **Hand-calculated tests** for every algorithm: textbook cases, idle gaps,
  simultaneous arrivals, ties, a single process, identical processes, large
  values, preemption edge cases, Round Robin queue order, context-switch overhead;
  MLFQ demotion, preemption at the front of a level, round-robin and FCFS bottom
  levels, priority boost and switch overhead (`tests/test_mlfq.py`); aging in both
  priority variants (`tests/test_aging.py`); fairness measures (`tests/test_fairness.py`);
  the quantum sweep, knee and 80 % rule (`tests/test_sweep.py`).
- **Independent reference implementation** (`tests/reference_impl.py`): a simple
  tick-by-tick scheduler written separately (including MLFQ and aging); randomised
  workloads must produce identical schedules from both implementations.
- **Invariant checks** (`core/invariants.py`) on every result: each process runs
  exactly its burst, never before arrival, segments never overlap, metrics match
  the timeline, busy + idle + overhead = total time.
- **Property tests**: SRTF never has a higher average waiting time than any other
  algorithm on the same workload (without overhead); all work-conserving
  algorithms finish at the same time.
- Validation, CSV import, random generation, playback state at any time,
  SQLite save/load/delete, CSV and PDF export, and GUI tests that drive every
  page headlessly (`QT_QPA_PLATFORM=offscreen`, using the Windows fonts so layout
  checks match the real app).
- **Regression tests** for every bug found in the QA pass
  (`tests/test_qa_regressions.py`, `tests/test_gui_qa.py`; see
  [docs/QA_REPORT.md](docs/QA_REPORT.md)).
- **Guards for the polish work:** no Windows message boxes or pop-up dialog classes in the
  GUI code and keyboard/modal behaviour of the in-app dialogs (`tests/test_dialogs.py`);
  every icon glyph exists in both Windows icon fonts, buttons and fields have names for
  screen readers (`tests/test_icons.py`); logo files and app icon (`tests/test_logo.py`);
  no course wording in the app, reports or manual (`tests/test_branding.py`).

An exploratory QA harness drives the real application through 15 scenarios (empty and
invalid input, 1 / 150 / 500 processes, huge values, long names, resizing, damaged
database, export errors, MLFQ / aging / quantum sweep, …) and saves screenshots and timings:

```bat
venv\Scripts\python.exe tools\qa_harness.py exports\qa
```

## Screenshots
| | |
|---|---|
| ![Sign-in screen](assets/screenshots/dark_signin.png) | ![Guided tour](assets/screenshots/dark_tour.png) |
| Sign-in screen | Guided tour (step 4 of 13) |
| ![Process Manager](assets/screenshots/dark_processes.png) | ![Scheduling Algorithms](assets/screenshots/dark_algorithms.png) |
| Process Manager | Scheduling Algorithms |
| ![Simulation](assets/screenshots/dark_simulation.png) | ![Performance Analysis](assets/screenshots/dark_analysis.png) |
| Simulation and playback | Performance Analysis |
| ![Algorithm Battle](assets/screenshots/dark_battle.png) | ![Simulation History](assets/screenshots/dark_history.png) |
| Algorithm Battle | Simulation History (comparing runs) |
| ![MLFQ playback](assets/screenshots/dark_mlfq.png) | ![Aging comparison](assets/screenshots/dark_aging.png) |
| MLFQ playback: one queue per level | Aging: with / without on the starvation demo |
| ![Quantum sweep](assets/screenshots/dark_sweep.png) | ![Fairness](assets/screenshots/dark_fairness.png) |
| Round Robin quantum sweep (knee, 80 % rule) | Fairness and starvation measures |
| ![Settings](assets/screenshots/dark_settings.png) | ![About](assets/screenshots/dark_about.png) |
| Settings (account, help, data) | About |
| ![Light dashboard](assets/screenshots/light_dashboard.png) | ![Light simulation](assets/screenshots/light_simulation.png) |
| Light theme: Dashboard | Light theme: Simulation |
| ![Confirmation, dark](assets/screenshots/dark_dialog.png) | ![Confirmation, light](assets/screenshots/light_dialog.png) |
| In-app confirmation (Cancel is the default) | The same dialog in the light theme |

## Limitations
- One simulated CPU; no multiprocessor scheduling. MLFQ is the only multilevel policy
  (no fixed multilevel queue).
- Processes are pure CPU bursts: no I/O, blocking or waiting queues, so MLFQ cannot
  reward processes that give up the CPU early for I/O.
- Times are whole time units.
- The starvation flag is a threshold rule (yours, or twice the average wait), not a proof
  that a process would wait forever.
- Up to 500 processes. Round Robin and MLFQ are limited to 20,000 time slices (the app
  suggests larger quanta); per-process Gantt rows are shown for up to 40 processes.

## Future enhancements
- I/O bursts with a Waiting/Blocked state and device queues (would make MLFQ's reward
  for interactive processes visible).
- Burst prediction by exponential averaging for SJF.
- A "why was this process chosen?" panel at each dispatch.
- Multiple CPUs with load balancing.
- Lottery / fair-share scheduling.
- Animated export of the playback (GIF or video).

---
Documentation: [User Manual (PDF)](docs/User_Manual.pdf) ·
[report outline](docs/PROJECT_DOCUMENTATION_OUTLINE.md) · [QA report](docs/QA_REPORT.md) ·
[feature recommendations](docs/FEATURE_RECOMMENDATIONS.md) ·
[Google sign-in setup](docs/GOOGLE_SIGN_IN_SETUP.md).
Rebuild the manual after changing the app: `venv\Scripts\python.exe docs\build_manual.py`.
Development status: [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md).

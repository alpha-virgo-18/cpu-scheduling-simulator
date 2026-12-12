# Project Report Outline: CPU Scheduling Simulator

Suggested structure for the semester project report. Each section lists what to
write and where in this repository to find the material.

---

## Front matter
- Title page: project title, course (Operating Systems), semester, student name(s)
  and roll number(s), instructor, department, university, submission date.
- Declaration / certificate (if your department requires one).
- Acknowledgements (optional).
- Abstract (150–250 words): the problem, what was built, the six algorithms, how
  correctness was verified, one key finding from the comparison.
- Table of contents, list of figures, list of tables.

## 1. Introduction
1.1 Background: why an operating system needs CPU scheduling (multiprogramming,
    CPU utilisation, responsiveness).
1.2 Problem statement (see README, *Problem statement*).
1.3 Objectives (README, *Objectives*).
1.4 Scope and limitations: single CPU, CPU bursts only, integer time, no aging,
    educational simulation only (README, *Limitations*).
1.5 Report organisation.

## 2. Literature review and OS concepts
2.1 Process concept and process states (New, Ready, Running, Waiting, Terminated);
    note that this simulator uses New → Ready → Running → Completed.
2.2 Schedulers and the dispatcher; dispatch latency.
2.3 Preemptive vs non-preemptive scheduling.
2.4 Scheduling criteria: CPU utilisation, throughput, turnaround, waiting and
    response time.
2.5 The algorithms: FCFS, SJF, SRTF, Round Robin, Priority (both variants).
    For each: rule, example, advantages, disadvantages (convoy effect, starvation,
    quantum choice).
2.6 Context switching: what is saved and restored, why it is overhead.
2.7 Existing simulators and tools (briefly compare 2–3; state what this project adds:
    step-by-step replay with ready queue, overhead modelling, side-by-side comparison,
    history, reports).
2.8 References: Silberschatz, Galvin & Gagne, *Operating System Concepts*;
    Tanenbaum & Bos, *Modern Operating Systems*; Stallings, *Operating Systems:
    Internals and Design Principles*.

## 3. Requirements analysis
3.1 Functional requirements: process management, validation, six algorithms,
    configurable quantum / priority direction / switch cost, Gantt chart, playback,
    metrics, comparison, history, CSV/PDF export, themes.
3.2 Non-functional requirements: correctness, deterministic results, responsive UI
    (no blocking), usability, portability (Windows 10/11), maintainability.
3.3 Input validation rules (unique PID, arrival ≥ 0, burst > 0, integer priority).
3.4 Hardware and software requirements (README, *Technologies*, *Installation*).
3.5 Use-case diagram: actor *Student / User*; use cases Manage Processes,
    Configure Algorithm, Run Simulation, Replay Schedule, Analyse Performance,
    Compare Algorithms, Manage History, Export Report.

## 4. System design
4.1 Architecture: layered design (core and algorithms → visualization → GUI;
    database and reports as services). Use the tree and rules in README, *Architecture*.
4.2 Module descriptions: one paragraph per package (`core`, `algorithms`,
    `visualization`, `database`, `reports`, `gui`).
4.3 Data model: `Process`, `SchedulerConfig`, `ExecutionSegment`, `ProcessResult`,
    `ScheduleResult`, `Metrics` (`core/models.py`, `core/metrics.py`). Class diagram.
4.4 Database design: ER diagram of `simulations`, `simulation_processes`,
    `simulation_segments` (`database/history.py`, `SCHEMA`).
4.5 Algorithm design: flowchart or pseudocode per algorithm; the shared
    `TimelineBuilder` and why selection logic stays in each module.
4.6 Scheduling conventions: tie-breaking, strict preemption, Round Robin queue
    order, context-switch definition (README, *Scheduling conventions*, *Context switching*).
4.7 Sequence diagram: *Run Simulation* (GUI → AppState → scheduler → algorithm →
    TimelineBuilder → result → history → pages refresh).
4.8 User-interface design: navigation, page list, dark/light themes.

## 5. Implementation
5.1 Tools and environment: Python, PySide6, Matplotlib, SQLite, ReportLab, pytest,
    VS Code, virtual environment.
5.2 Core engine: event-driven simulation, idle handling, context-switch insertion.
5.3 Each algorithm: short, commented excerpt from `algorithms/*.py`.
5.4 Metrics calculation (`core/metrics.py`).
5.5 Playback engine: state at any time *t* computed from the result
    (`core/simulation.py`), QTimer-driven animation (no blocking sleep).
5.6 Visualization: Gantt chart, analysis charts, colour per process.
5.7 Persistence and export: parameterised SQLite queries, CSV, PDF report.
5.8 Error handling: validation messages, CSV row errors, database errors, global
    exception dialog.

## 6. Testing and verification
6.1 Strategy: hand-calculated unit tests, independent reference implementation,
    invariant checks, property tests, GUI smoke tests (README, *Testing*).
6.2 Test-case table: ID, description, input, expected output (hand-calculated),
    actual output, pass/fail. Draw cases from `tests/test_fcfs.py`, `test_sjf.py`,
    `test_srtf.py`, `test_round_robin.py`, `test_priority.py`, `test_validation.py`.
6.3 Manual worked examples: reproduce the README *Worked example* by hand
    (Gantt chart drawn on paper, WT/TAT/RT table) and show the simulator gives the
    same numbers.
6.4 Edge cases: idle CPU at start, gaps between arrivals, simultaneous arrivals,
    identical processes, single process, very large values, arrivals during a
    context switch.
6.5 Test results: number of tests, all passing, run time
    (`venv\Scripts\python.exe -m pytest`).

## 7. Results and discussion
7.1 Screenshots of each page (`assets/screenshots/`).
7.2 Algorithm comparison on two or three datasets (built-in *Classic textbook*,
    *Convoy effect*, *Mixed workload*): table of metrics from the Algorithm Battle page.
7.3 Effect of the Round Robin quantum: run q = 1, 2, 4, 8 on the same data;
    discuss waiting vs response time vs context switches.
7.4 Effect of context-switch overhead: results with and without overhead
    (Scheduling Algorithms → *Compare With / Without Overhead*).
7.5 Discussion: no algorithm is best on every metric; when each is appropriate;
    starvation in SJF / SRTF / Priority.

## 8. Conclusion and future work
8.1 Summary of what was achieved against each objective.
8.2 Lessons learned.
8.3 Future enhancements (README, *Future enhancements*): MLFQ, I/O bursts, aging,
    multiple CPUs.

## Appendices
- A. User manual: installation, running (`run.bat`), step-by-step usage.
- B. Sample input file (`assets/sample_processes.csv`) and a sample PDF report
  exported from the app.
- C. Selected source code listings.
- D. Full test list.

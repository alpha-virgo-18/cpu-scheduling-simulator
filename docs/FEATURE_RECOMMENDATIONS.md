# Gap Analysis and Feature Recommendations

**Phase B — report.** Status update (2026-12-12): the recommended top 3 — **F1 MLFQ**,
**F2 aging with F3 fairness and starvation metrics**, and **F4 quantum sweep** — are now
implemented and tested (see PROJECT_PROGRESS.md). Everything else below is still a proposal.
Purpose: identify what the simulator does not yet teach about CPU scheduling and
recommend features that would strengthen it as an Operating Systems semester project.

## 1. What the simulator covers today

Six classic single-CPU algorithms (FCFS, SJF, SRTF, Round Robin, Priority non-preemptive
and preemptive), deterministic tie-breaking, context-switch overhead, the
New → Ready → Running → Completed state model, per-process and overall metrics, an
interactive Gantt chart with step-by-step replay, an algorithm comparison, history and
reports.

## 2. Gaps

| # | Gap | OS concept that is missing | Why it matters |
|---|---|---|---|
| G1 | Processes are a single CPU burst | CPU–I/O burst cycle; the **Waiting/Blocked** state; device queues | Real processes alternate CPU and I/O. Without I/O there is no reason for multiprogramming, and "waiting" can only mean waiting for the CPU. |
| G2 | Fixed scheduling classes only | **Multilevel queue** and **multilevel feedback queue (MLFQ)** | MLFQ is how general-purpose systems approximate SJF without knowing burst lengths (Windows, macOS and classic Unix use variants of it). |
| G3 | Starvation is shown but never prevented | **Aging**; priority boost | Students see low-priority processes starve but cannot test the standard remedy. |
| G4 | SJF/SRTF assume burst times are known | **Burst prediction by exponential averaging**: τₙ₊₁ = α·tₙ + (1 − α)·τₙ | Textbooks stress that SJF is optimal but not implementable without prediction. |
| G5 | No proportional-share schedulers | **Lottery / stride** scheduling; Linux **CFS** (virtual runtime, weights) | Fairness-oriented scheduling is how modern Linux schedules ordinary tasks. |
| G6 | One CPU | **Multiprocessor scheduling**: global vs per-CPU queues, load balancing, processor affinity | All current machines are multicore. |
| G7 | No deadlines | **Real-time scheduling**: Rate Monotonic, Earliest Deadline First, schedulability tests | Embedded and multimedia systems care about meeting deadlines, not averages. |
| G8 | Quantum is studied one value at a time | **Quantum trade-off**: response time vs context-switch overhead vs turnaround | The single most discussed Round Robin design decision. |
| G9 | Only averages are reported | **Fairness and starvation metrics**: maximum wait, waiting-time spread, normalised turnaround (TAT / burst), Jain's fairness index | Averages hide the processes that suffer most. |
| G10 | The log says *what* the scheduler did, not *why* | **Dispatcher decision rule** made visible | Examiners commonly ask "why was P3 chosen here?" |

## 3. Candidate features

Effort: **S** ≈ 1–3 days · **M** ≈ 1 week · **L** ≈ 2–3 weeks (including tests and UI).
Priority reflects teaching value per unit of effort for a semester project.

| Feature | OS concept it teaches | What the user would see | Effort | Priority |
|---|---|---|---|---|
| **F1 Multilevel Feedback Queue** | Dynamic priority, demotion on quantum expiry, periodic priority boost (anti-starvation), approximating SJF | Settings for 2–4 queue levels (quantum per level, boost period). A queue panel shows which process is in which level; the log shows "P2 used its full quantum → moved to level 2"; Gantt bars tinted by level. Comparable in the Battle. | L | **High** |
| **F2 Aging for priority scheduling** | Starvation and its standard remedy | "Aging: improve priority by 1 every k time units waiting". The state table shows each process's effective priority rising while it waits; a with/without comparison like the overhead panel. | M | **High** |
| **F3 Fairness and starvation metrics** | Averages vs worst case; fairness | New metrics: maximum waiting time, waiting-time standard deviation, normalised turnaround, Jain's fairness index; processes waiting longer than a threshold are flagged in tables and in the Gantt chart. Added to the Battle. | S | **High** |
| **F4 Quantum sweep analysis** | Round Robin quantum trade-off; RR → FCFS as q grows | A chart of average waiting, response and turnaround time and number of context switches for quantum = 1 … N on the current workload, with the "knee" marked. | S | **High** |
| **F5 I/O bursts and Blocked state** | CPU–I/O burst cycle; five-state process model; device queue; why multiprogramming raises utilisation | Each process gets a burst sequence such as `CPU 5, I/O 3, CPU 2`. Gantt rows for the CPU and the I/O device; states include Waiting (Blocked); utilisation compared with a strictly sequential run. | L | Medium (high value, large change: every algorithm and the playback model are affected) |
| **F6 Burst prediction (exponential averaging)** | Why SJF needs prediction; effect of α | A panel where the user sets α and τ₀ and sees predicted vs actual bursts; "SJF (predicted)" compared with ideal SJF. Strongest when combined with F5 (several bursts per process). | M | Medium |
| **F7 Scheduler decision explanation** | The dispatcher's selection rule | A "Why?" panel at each dispatch: the ready queue with each candidate's key (burst, remaining time, priority, arrival) and the rule that picked the winner. | M | Medium |
| **F8 HRRN (Highest Response Ratio Next)** | Response ratio (W + S) / S; non-preemptive starvation avoidance | A seventh algorithm; the log shows each candidate's response ratio at every decision. | S | Medium |
| **F9 Lottery / stride scheduling** | Proportional share; randomness vs determinism | Tickets per process; a seed for repeatable runs; CPU share per process compared with ticket share. | M | Low |
| **F10 CFS-style fair scheduler** | Virtual runtime, weights from nice values, minimum granularity | vruntime column in the state table; nice values instead of priorities; the chosen task is always the smallest vruntime. | L | Medium |
| **F11 Multiprocessor scheduling** | Global vs per-CPU run queues, load balancing, affinity | 2–4 CPU rows in the Gantt chart; per-CPU utilisation; migrations counted like context switches. | L | Medium |
| **F12 Real-time scheduling (RM, EDF)** | Periodic tasks, deadlines, Liu & Layland bound n(2^(1/n) − 1) | Task set with period and execution time; schedulability test result; deadline misses marked in red on the Gantt chart. | L | Medium |
| **F13 Workload models** | CPU-bound vs I/O-bound mixes; Poisson arrivals | Generator presets (interactive, batch, mixed) and exponential distributions. | S | Low |

## 4. Recommended top 3 for the semester project

1. **F1 Multilevel Feedback Queue.** The most important scheduler missing from the app and
   a favourite exam topic. It reuses the existing Round Robin and priority machinery, adds a
   visually rich queue panel, and lets the Battle show MLFQ landing between Round Robin and
   SRTF without knowing burst lengths.
2. **F2 Aging, together with F3 fairness and starvation metrics.** The app already makes
   starvation visible; this completes the story with the remedy and with numbers that prove
   it worked (maximum wait and fairness index before and after aging). Small to medium
   effort with a clear demonstration for a viva.
3. **F4 Quantum sweep analysis.** Very small effort because it reuses the engine, and it
   answers the classic question "how should the quantum be chosen?" with one chart.

**Stretch goal:** F5 (I/O bursts and the Blocked state) gives the biggest jump in realism.
It changes the process model, every algorithm, the playback engine and the tests, so it is
best attempted only after the top 3.

All recommended features fit the current architecture: new algorithms go in `algorithms/`
as separate modules, analysis in `core/`, drawing in `visualization/`, and each needs
hand-calculated tests plus the reference cross-check and invariant checks.

**Status:** F1–F4 are built. The remaining features (F5 onwards) have not been implemented.

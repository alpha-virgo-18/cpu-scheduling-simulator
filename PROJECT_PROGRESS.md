# PROJECT_PROGRESS.md

Living status file. Update after every phase.

## Original build (phases 1–10) — complete
| Phase | Description | Status |
|---|---|---|
| 1 | Environment setup & structure | ✅ venv (Python 3.14.5), deps verified, .gitignore, CLAUDE.md |
| 2 | Core models & algorithms | ✅ FCFS, SJF, SRTF, RR, Priority NP/P in separate modules |
| 3 | Unit tests & validation | ✅ hand-calculated tests + tick-based reference cross-check |
| 4 | Main window & navigation | ✅ sidebar, 9 pages, dark/light theme |
| 5 | Process management | ✅ form validation, edit/delete/search/sort, samples, random, CSV |
| 6 | Gantt chart & visualization | ✅ zoom/pan/hover/export/labels, process rows, idle & CS shown |
| 7 | Interactive playback | ✅ QTimer playback, step ±, event stepping, speed, scrubber |
| 8 | Performance analysis & battle | ✅ metrics, charts, best-value highlighting, observations |
| 9 | SQLite history & export | ✅ normalised schema, open/delete/compare, CSV + PDF |
| 10 | Integration, docs, final QA | ✅ run.bat, README, report outline, screenshots, sample CSV, QA |

## Enhancement phases (A–G)
| Phase | Description | Status |
|---|---|---|
| A | QA and bug fixing | ✅ 17 bugs found and fixed, each with a regression test — see `docs/QA_REPORT.md` |
| B | Gap analysis & OS feature recommendations | ✅ `docs/FEATURE_RECOMMENDATIONS.md`; the user chose the top 3 → built in phase I |
| C | Local user accounts (sign in / sign up / guest, per-user history) | ✅ scrypt hashes, lockout, recovery code, remember me, per-user history & settings, schema v2 migration with backup, legacy-run import |
| D | Google sign-in (OAuth 2.0 installed-app flow) | ✅ implemented and tested with mocked Google; **real sign-in needs the user's OAuth client file** (`docs/GOOGLE_SIGN_IN_SETUP.md`) |
| E | First-time guided tutorial | ✅ welcome prompt (Start / Not Now / Don't Show Again, per person), 10-step overlay tour, replay from Settings and About |
| F | User manual PDF + in-app button | ✅ `docs/User_Manual.pdf` (18 pages, built by `docs/build_manual.py` from live screenshots); buttons in sidebar, Settings, About |
| G | Final QA, screenshots, docs | ✅ full test suite, QA harness, real launch, README screenshots, docs updated |

## Polish phases (H1–H5)
| Phase | Description | Status |
|---|---|---|
| H1 | Remove course / "OS project" wording | ✅ sidebar subtitle "Process Scheduling Simulator", sign-in subtitle, "About" page, PDF report, manual, README; `tests/test_branding.py` guards UI, report and manual (manual PDF rebuilt in H5) |
| H2 | In-app themed dialogs instead of Windows message boxes; dark title bar | ✅ `gui/dialogs.py` (dimmed layer + card, Esc/Enter/Tab trap, Cancel default for destructive actions, scrolls when short); recovery code, change password, import-old-runs, tour prompt and random generator converted; start-up/crash messages in a themed window of their own; dark title bar via `gui/window_chrome.py` (verified with Windows' own read-back); `tests/test_dialogs.py` |
| H3 | New logo + app/taskbar icon (3 concepts, user chose A) | ✅ `tools/make_logo.py build` → `assets/logo.svg`, `logo-small.svg` (16–32 px drawing), `logo.png`, `app.ico` (10 sizes, each drawn separately); logo in sidebar, sign-in, About, window/taskbar icon (own taskbar identity), PDF report header and manual cover; `tests/test_logo.py` |
| H4 | Icon audit (consistent icons, Windows 10 fallback, tooltips) | ✅ icons on the 9 buttons that had none, section icons (Settings, Host System, Observations, Interpretation), leading icons in sign-in fields and process search, empty-state for the Gantt chart, ✓/ⓘ/⚠ notices (`notify`/`hint`/`warn`); screen-reader names for every button (`AppButton`) and text field; every glyph verified in Segoe Fluent Icons and Segoe MDL2 Assets; `tests/test_icons.py` |
| H5 | Final checks, screenshots, manual rebuild, docs | ✅ 321 tests pass; QA harness 91/0; real launch (own taskbar button with the chip icon, dark title bar confirmed by Windows); 125 % / 150 % scaling at 960 × 560 checked; README screenshots regenerated (+ dialog in both themes); manual rebuilt (19 pages, logo on the cover, "Messages and confirmations" section); README, QA_REPORT §9, CLAUDE.md updated |

## Feature phase I — top 3 recommendations (2026-12-12)
| Feature | What was built | Status |
|---|---|---|
| I1 Multilevel Feedback Queue | `algorithms/mlfq.py`: 2–4 levels, quantum per level (last level FCFS or round robin), allotment counted across interruptions, preempted process waits at the front of its level, optional priority boost; queue record (`QueueEvent`) for playback; size limit like RR. Algorithms page card (levels, quanta, boost); Simulation page shows one queue row per level, a Level column, demotion/boost log lines and the level in the Gantt hover; in the Battle, history (schema v3 `params_json`, queue record rebuilt on load), PDF/CSV | ✅ |
| I2 Aging + fairness and starvation measures | `core/aging.py` (+1 priority per k units waited, capped at the workload's top priority, running process does not age) in both priority algorithms; aged priorities and aging steps in playback; with/without aging comparison (table + per-process chart). Metrics: max WT, WT std dev, normalized TAT (avg/max), Jain's index; starvation threshold (own value or 2 × average, one shared threshold per comparison); ⚠ flags in Gantt, Analysis table, Simulation results, Battle fairness table/chart, PDF; "Starvation demo" sample | ✅ |
| I3 Round Robin quantum sweep | `core/sweep.py`: RR for q = 1 … longest burst (≤ 40 log-spaced values for large ranges, skipping quanta over the slice limit), knee of the context-switch curve, 80 % rule of thumb; Algorithms page card with two aligned charts (times / switches), table, "Use q = …" buttons, stale notice | ✅ |
| Guided tour | 13 steps (was 10): new steps “Fairness and starvation” (Analysis), “MLFQ, aging and starvation” and “Choose the time quantum” (with “Run the sweep for me”); the algorithm, parameter, Gantt and playback steps mention MLFQ, aging and ⚠ flags | ✅ |
| Docs | README (features, algorithms, rules, worked example, 4 new screenshots + 5 refreshed), user manual (new sections, 5 new screenshots, rebuilt), CLAUDE.md conventions, FEATURE_RECOMMENDATIONS status, QA_REPORT §10; project report `docs/Project_Report.docx` | ✅ |

Hand-traced examples (all asserted in tests): MLFQ on the classic sample (Q0 2 / Q1 4 / FCFS) →
WT 6, 8, 12, 11; preemption at the front of Q1; boost rescuing a long job (WT 8 → 4); arrival
during a switch; aging NP (k = 2, 3, 4) and P (k = 3) incl. aging during a switch; starvation
demo: Priority P P1 WT 14 → 8 with aging k = 2, MLFQ P1 WT 14 without boost; fairness of FCFS
(max 13, σ = √22.1875, Jain 94864/113912). Randomised cross-checks against new tick-by-tick
reference schedulers: 1,500 MLFQ workloads, 2,400 aging workloads.

## Desktop app and release (2026-12-12)
| Item | What was built | Status |
|---|---|---|
| Demo video | `tools/video/` records the real app off-screen with a neural voice, captions, chapters → `exports/video/CPU_Scheduling_Simulator_Demo.mp4` (7:58, 1080p30) | ✅ |
| Windows installer | `packaging/` (PyInstaller one-folder build, Inno Setup per-user `Setup.exe`, `--self-test` of every build); installed app keeps its data in `%LOCALAPPDATA%` | ✅ |
| Google sign-in for everyone | the public OAuth client (Google project “In production”) is shipped with the app | ✅ |
| Security | "Remember me" token encrypted with Windows DPAPI; `pip-audit` before each build; SHA-256 checksum next to the installer | ✅ |

## Test results (latest: 2026-12-12, after the desktop app)
- **414 passed** (`venv\Scripts\python.exe -m pytest`, 7–11 min); 396 after phase I, 321 before it. GUI
  tests use the Windows fonts on the offscreen platform, so layout checks match the real app.
- QA harness (`tools\qa_harness.py`): 113 checks across 15 scenarios (new: MLFQ / aging /
  quantum sweep end to end, 960 × 560 layout), all passing.
- Quantum sweep worst cases: bursts of 10,000,000 → 0.5 s (40 quanta); 500 processes → 0.3 s.
- Real launch (phase H5): window opened and responded; taskbar shows the app's own button
  with the chip icon; dark title bar confirmed by Windows.

## Fixed during development
- Quantum validation limit too strict for very large bursts (raised to MAX_TIME_VALUE).
- Chip rows showed stale chips (deleteLater without event loop) → widgets hidden/detached first.
- Tables sorted descending by default / lexicographic PIDs → unsorted start + natural sort.
- Native Windows 11 style drew extra selection markers → Fusion style + full QSS.
- Charts redrawn on hidden pages for every signal → lazy rendering on show.
- Process-state progress bars misaligned in table cells → painted ProgressDelegate.
- CPU-breakdown legend clipped in half-width card → one-column legend beside the bar.
- Light grey line at chart edges at 150 % display scaling → canvas background = chart surface.
- Selected radio button drew as a square → round indicator with centre dot.
- Phase A (QA-01 … QA-17): Round Robin slice limit, Gantt/Analysis/Battle performance,
  PDF markup escaping, PID characters, Excel CSV formats, database failures while running,
  damaged database at startup, Save without database, Reset Settings, chip wrapping,
  minimum window size and responsive layouts, table headers, notice duration, long paths.
  Details in `docs/QA_REPORT.md`.
- Phase C: start-up 9 s → 1.2 s (lazy pages, Matplotlib loaded on demand, single font
  family in the catch-all style rule); per-widget style sheets replaced by shared rules;
  a deferred grid update could fire after its widget was deleted (QA-18, now owned timers).
- Phase E: tour bubble overflowed the window near the right edge (placed with its natural
  width instead of its fixed width) — caught by the tour tests.
- Phase F: PDF report formulas (Σ − →) printed as boxes with Helvetica (QA-19) → DejaVu Sans
  embedded; manual contents list never settled (bookmark keys changed between passes).
- Phase H2 (caught by the new tests before release): a stand-alone dialog window had no
  owner and could be garbage-collected while open (now kept in a registry until closed);
  the Tab focus walk stopped early because Python wrapper ids are reused (now a step limit).
- Phase I: two older bugs surfaced — QA-20 (changing any setting on the Scheduling Algorithms
  page failed while saving: Qt returns enum combo data as a string) and QA-21 (queue chips
  never showed their colour inside cards: a style rule with an ID selector outranked them).
  Caught in my own new code by tests before release: the MLFQ slice estimate counted no
  slice for an FCFS bottom level. While extending the tour: a step that opens a page for the
  first time could leave the bottom of its highlighted widget off-screen (the page grew after
  the tour had scrolled) → the tour scrolls again once the layout has settled (regression
  test `test_each_highlighted_widget_is_scrolled_fully_into_view`).

## Known bugs
- None open. Remaining risks are listed in `docs/QA_REPORT.md` §6.

## Known limitations (by design, documented in README)
- Single simulated CPU; CPU bursts only (no I/O / blocked state, so MLFQ cannot reward
  processes that give up the CPU early); integer time.
- Up to 500 processes; Round Robin and MLFQ limited to 20,000 time slices; any run capped at
  41,000 timeline blocks; per-process Gantt rows up to 40 processes.

## Waiting for the user
- Nothing required. Optional: more features from `docs/FEATURE_RECOMMENDATIONS.md`
  (F5 onwards; F5 I/O bursts would be the biggest step in realism).
- ~~Choose features (Phase B)~~ — top 3 chosen and built (phase I).
- ~~Real Google sign-in~~ — confirmed working by the user on 2026-12-12.

## Not done / optional
- Git repository not initialised (no commits were requested).
- The three logo drafts were deleted at the user's request (2026-12-12);
  `tools\make_logo.py preview` can recreate them in `assets/logo_concepts/` if needed.

## How to resume
1. `venv\Scripts\python.exe -m pytest` must be green.
2. Continue with the first phase not marked ✅ above.

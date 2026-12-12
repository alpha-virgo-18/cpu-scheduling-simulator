# QA Report — CPU Scheduling Simulator

**Phase A: quality assurance and bug fixing** · 2026-12-11 (updated after the polish phases H1–H5, section 9, and the feature phase I, section 10, on 2026-12-12)
Environment: Windows 11 Pro, Python 3.14.5, PySide6 6.12.1, Matplotlib 3.11.2, display at 150 % scaling.

## 1. Summary

| | |
|---|---|
| Features checked | 15 areas, 113 automated QA checks in the harness + full pytest suite |
| Bugs found | **22** (6 high, 10 medium, 6 low) — 17 in Phase A, 2 while building Phases C and F, 3 older ones found during phase I |
| Bugs fixed | **22** — every fix has a regression test |
| Test suite | **414 tests, all passing** (156 before Phase A, 269 after Phase G, 321 after H1–H5, 396 after phase I (section 10); the rest cover the desktop app, section 11) |
| Open bugs | none known; remaining risks in section 6 |

The most serious problems were performance with large workloads (the app froze for
seconds to minutes), crashes when the history database was damaged or deleted while
the app was running, a PDF export crash on special characters, and a minimum window
size that did not fit common 1366 × 768 laptop screens.

## 2. How the QA was done

1. **Automated GUI harness** — [`tools/qa_harness.py`](../tools/qa_harness.py) starts the real
   application (native Windows platform, real fonts, windows kept off-screen) and drives
   every page through 15 scenarios: empty input, invalid input, 1 process, 150 and 500
   processes, huge values, very long names, resizing, theme switching during playback,
   deleting an open run, corrupt / missing / deleted database, export errors, a full walk
   through all pages in both themes, settings, and MLFQ / aging / quantum sweep end to end. Dialogs are replaced by recorders;
   exceptions escaping Qt slots are captured as failures; timings and screenshots are saved.
2. **Unit and GUI tests** — `venv\Scripts\python.exe -m pytest` (hand-calculated algorithm
   tests, independent reference implementation, invariants, database, exports, GUI).
3. **Visual review** — full-page screenshots of every page in dark and light themes at
   1440 × 900, 1180 × 740 and 960 × 560 were inspected for clipping, overlap and layout.
4. **Profiling** — `cProfile` on the slow paths to find causes before fixing them.
5. **Real launch** — `run.bat` started the app with the project's virtual environment.

## 3. Test matrix

| Area | What was checked | Result |
|---|---|---|
| Navigation | all 9 pages open; sidebar buttons and theme toggle respond to real clicks | Pass |
| Empty input | Run / Battle / Compare / Export / Delete / Edit / Open with nothing → readable message, no crash (12 cases) | Pass |
| Process form | 12 invalid inputs (empty, too long, commas, `abc`, −1, 2.5, 0, too large, long name, missing arrival) rejected with the right message; whitespace trimmed; duplicates (also while editing) rejected | Pass (after QA-05) |
| CSV import | empty, header-only, semicolon, UTF-8 BOM, Windows-1252, binary, bad rows (row numbers reported), duplicates, 501 rows, missing file | Pass (after QA-06) |
| 1 process | all 6 algorithms (total 7, idle 3, 0 switches), playback to the end, battle, all 4 exports | Pass |
| 150 / 500 processes | run all algorithms, Simulation, Analysis, Battle, Dashboard, PDF; timings below; no horizontal overflow | Pass (after QA-02, 03, 12, 16) |
| Huge values | 10,000,000-unit bursts for 5 algorithms < 2 s; Round Robin quantum 1 refused with advice; scrubbing to t = 15,000,000; PDF | Pass (after QA-01) |
| Long / special names | 20-character PIDs, 40-character names, `&` and `<` in names: pages, Gantt, tables, PDF | Pass (after QA-04, 05) |
| Resizing | no page needs horizontal scrolling at 1180 × 740 or 960 × 560; minimum size fits 1366 × 768 | Pass (after QA-13, 14) |
| Theme during playback | playback continues, cursor stays visible, no errors; playback pauses when leaving the page | Pass |
| Deleting an open run | Simulation page offers "Save to History" again; Analysis list updates; re-saving works | Pass |
| Database problems | corrupt at start (decline / back up), deleted while running, corrupted while running, damaged row | Pass (after QA-07, 09, 10) |
| Export errors | missing folder, folder instead of file, read-only file, unsupported chart format → readable error | Pass |
| Settings | auto-save on/off, Gantt defaults persist across restart, Reset, Delete All History, corrupt settings.json, long paths | Pass (after QA-11, QA-17) |

## 4. Bugs found and fixed

Severity: **High** = crash, freeze or data/usability blocker · **Medium** = wrong or confusing
behaviour with a workaround · **Low** = cosmetic or minor.

| ID | Sev. | Problem | Steps to reproduce | Fix | Regression test |
|---|---|---|---|---|---|
| QA-01 | High | Round Robin with a small quantum and long bursts creates millions of time slices; the app froze or ran out of memory. | 2 processes with burst 10,000,000, RR, quantum 1, Run. | Limit of 20,000 time slices with a message that names the smallest workable quantum (`core/process.py`). | `test_rr_refuses_workloads_with_too_many_time_slices` |
| QA-02 | High | Gantt chart drew one patch and up to two text labels per segment: 1,000 segments ≈ 5 s, 2,000 ≈ 30 s, 10,000 > 4 min. With 150 processes the Simulation page took 7.4 s to open and every playback step 0.94 s (chart 4,600 px tall). | Random 150 processes, RR q=3, open Simulation, press Next. | Bars drawn as collections; labels created only where they fit at the current zoom; per-process rows up to 40 processes; playback updates only the cursor (blitting); hatching skipped above 300 idle/switch blocks; state table updated in one repaint with a fixed column width. | `test_gantt_artist_count_does_not_grow_with_segments`, `test_many_switch_blocks_are_drawn_without_hatching`, `test_gantt_process_rows_limited_for_large_workloads`, `test_playback_cursor_follows_time` |
| QA-03 | Medium | Analysis page took 6.7 s with 150 processes: every chart rendered twice and each bar was a separate patch with its own label. | 150 processes, run, open Performance Analysis. | Chart redraw requests merged into one render; bars as one collection; PID labels thinned to ≤ 40. | `test_process_chart_thins_pid_labels_and_uses_collections`, `test_chart_redraw_requests_are_merged` |
| QA-04 | High | PDF export crashed with an unhandled error when a PID or name contained `<` or `&`. | Process `Q&A<b>`, run, Export → PDF report. | User text escaped in PDF paragraphs. | `test_pdf_export_escapes_markup_in_user_text` |
| QA-05 | Medium | PIDs could contain `<` / `>`; Qt interpreted them as formatting (`<b>X</b>` showed as a bold “X” in chips). | Add PID `<b>X</b>`. | PIDs may not contain angle brackets; chips always show plain text. | `test_pid_rejects_angle_brackets`, `test_chip_row_caps_long_queues` |
| QA-06 | Medium | CSV files saved by Excel were rejected: semicolon-separated (regional settings) and Windows-1252 encoded files (“not a UTF-8 file”). | Save a CSV with `;` or with “Café” in ANSI, Import CSV. | Delimiter detected from the header (`,` `;` tab); UTF-8 then Windows-1252 decoding; binary files rejected with a clear message. | `test_csv_with_semicolons`, `test_csv_in_windows_1252_encoding`, `test_csv_quoted_field_with_comma`, `test_binary_file_is_rejected_as_csv` |
| QA-07 | High | If `cpu_scheduler.db` was deleted or damaged while the app was running, the Dashboard, Analysis, History and Settings pages raised unhandled `sqlite3` errors (error dialogs, pages stopped updating). | Run a simulation, delete or overwrite the database file, open the Dashboard. | All SQLite errors become readable `HistoryError`s; tables are re-created if the file disappears; pages read history only through `AppState` methods that report problems once. | `test_database_deleted_while_running_is_recreated`, `test_database_corrupted_while_running_raises_history_error`, `test_damaged_row_raises_history_error`, `test_database_removed_while_running`, `test_database_corrupted_while_running`, `test_deleting_the_open_run_allows_saving_it_again` |
| QA-08 | Low | Observations broke waiting-time ties by text order (“P10” before “P2”), unlike the rest of the app. | Processes P10, P9, P2 that never wait. | Natural PID order. | `test_observation_ties_follow_natural_pid_order` |
| QA-09 | Medium | “Save to History” did nothing (no message) when the database was unavailable. | Start with a damaged database, run, press Save. | Button disabled with an explanatory tooltip; saving raises a readable error. | `test_corrupt_database_at_startup_declined` |
| QA-10 | Medium | A damaged database at startup silently disabled history for good; the notice vanished before the window appeared; there was no way to recover. | Replace `cpu_scheduler.db` with any other file, start the app. | The app asks whether to keep the damaged file as a backup (`cpu_scheduler.corrupt-<date>.db`) and start a new history; the file is never deleted; the notice is shown once the window is visible. | `test_corrupt_database_is_detected`, `test_corrupt_database_backup_keeps_the_original`, `test_corrupt_database_at_startup_backed_up` |
| QA-11 | Low | “Reset Settings” reset the saved values but the Algorithms page kept showing the old quantum until restart. | Set quantum 7, Settings → Reset. | Defaults are applied immediately. | `test_reset_settings_applies_immediately` |
| QA-12 | Medium | Queue chips did not wrap; with many processes the Simulation page became wider than the window. | 150 processes, open Simulation, step to the middle. | Chips wrap onto new lines; at most 24 are shown plus “+N more” (tooltip lists the rest). | `test_chip_row_caps_long_queues` |
| QA-13 | High | The minimum window size (1180 × 740) was taller than the usable area of 1366 × 768 laptops, and even at that size four pages needed horizontal scrolling (Dashboard tiles were cut off). | Resize the window to its minimum. | Minimum 960 × 560; tile/card grids reflow their columns; page-header buttons and playback controls wrap; the sidebar scrolls on short screens. | `test_pages_fit_the_minimum_window` |
| QA-14 | Low | Narrow windows cut table headers short (“Turnarou…”, “emainin”). | Process Manager at 960 px wide. | Columns never shrink below their header; the table scrolls sideways instead; spare width is shared out. | `test_table_columns_never_cut_header_text` |
| QA-15 | Low | Notifications disappeared after 2.6 s regardless of length. | Any long notice (e.g. database backup message). | Display time grows with the text length. | `test_long_notices_stay_up_longer` |
| QA-16 | Medium | Algorithm Battle took 9.5 s for 150 processes: process-ID sort keys were re-parsed in every comparison (61,000 times). | 150 processes, Run Battle. | Sort keys cached. | `test_natural_sort_keys_are_cached` |
| QA-17 | Low | A long project path (no spaces to wrap at) made the Settings page wider than the window. | Put the project in a deeply nested folder; Settings at 960 px. | Paths shown in read-only, scrollable, copyable fields. | `test_settings_page_fits_with_a_long_project_path` |
| QA-18 | Medium | A tile grid scheduled a layout update with a timer that could fire after the grid was deleted (an error each time a window closed). Found by the harness during Phase C. | Open a window, resize it so the dashboard tiles reflow, close it. | Deferred updates use timers owned by the widget, so they die with it (same fix as the chart redraw timer). | `test_responsive_grid_survives_deletion_after_reflow` |
| QA-19 | Medium | The PDF report's formula column (Σ, −, →) used the built-in Helvetica font, which cannot draw those characters, so they printed as boxes. Found while building the user manual. | Export any run as a PDF report and look at the metrics table. | PDFs embed DejaVu Sans (bundled with Matplotlib, free licence). | `test_pdf_report_embeds_a_unicode_font` |
| QA-20 | High | Changing any setting on the Scheduling Algorithms page (time quantum, priority order, overhead) failed while saving it: Qt hands the priority-order combo box's data back as a plain string, and saving called `.value` on it. No test had changed a widget on that page. Found while testing the new MLFQ/aging controls. | Open Scheduling Algorithms, change the time quantum. | The value is converted back to `PriorityOrder` before it is stored; rule added to CLAUDE.md. | `test_algorithm_page_widgets_update_the_settings` |
| QA-21 | Medium | Queue chips on the Simulation page never showed their colour: the rule “labels inside cards are transparent” uses an ID selector and outranked the chip colour rules, so only the ink was drawn — dark ink on the yellow slot (P4) was almost invisible in the dark theme. Found while reviewing the new MLFQ screenshots (the old screenshots show it too). | Run FCFS on the classic sample, open Simulation, step to t = 6, look at P4 in the ready queue. | Chip rules also name the card (`QFrame#Card QLabel[role="chip"][slot=…]`). | `test_queue_chips_show_their_colour_inside_cards` (fails without the fix) |
| QA-22 | Low | A tour step that opens a page for the first time could leave the bottom of its highlighted widget below the window: the tour scrolled before the new page had finished laying out. Found while adding the MLFQ/aging tour step. | Start the tour and jump straight to “MLFQ, aging and starvation”. | The tour scrolls the widget into view again once the layout has settled. | `test_each_highlighted_widget_is_scrolled_fully_into_view` (fails without the fix) |

A regression introduced while fixing QA-03 (a deferred chart render could run after its
widget had been deleted) was caught by the harness in the same session and fixed by
giving each chart its own timer.

## 5. Performance (before → after)

Measured by the harness on the test machine (times include page updates and rendering).

| Workload / action | Before | After |
|---|---|---|
| Gantt chart, 1,000 segments (draw) | ≈ 5 s | 0.6 s |
| Gantt chart, 10,000 segments (draw) | > 4 min | 1.2 s |
| 150 processes — open Simulation page | 7.4 s | 1.1 s |
| 150 processes — one playback step | 940 ms | 70 ms |
| 150 processes — open Performance Analysis | 6.7 s | 2.0 s |
| 150 processes — run Algorithm Battle | 9.5 s | 0.1 s |
| 500 processes — open Simulation page | 6.8 s | 1.3 s |
| 500 processes — one playback step | 610 ms | 90 ms |

## 6. Remaining risks and limitations

- **Battle chart drawing** takes about 1.5–2 s (six small Matplotlib charts with automatic
  layout, plus four for fairness), independent of the workload size. A fixed-margin layout was tried and rejected
  because it overlapped at some window sizes.
- **Large workloads**: per-process Gantt rows are shown only up to 40 processes, idle /
  context-switch blocks lose their hatching above 300 blocks, and Round Robin is limited to
  20,000 time slices (MLFQ too; any run is capped at 41,000 timeline blocks). Colours repeat
  after 8 processes; identity is carried by labels and
  rows.
- **PDF fonts**: reports embed DejaVu Sans (Latin, Greek, Cyrillic and the formula symbols).
  Scripts it does not cover, such as Urdu or Chinese names, appear as boxes; the export
  does not fail.
- **Test duration**: GUI tests now use the real Windows fonts so layout checks match what
  users see; the full suite takes about 7 minutes.
- **Theme switching** takes about 2–3 s once all pages have been opened (Qt restyles every
  widget); a busy cursor is shown. Start-up was cut from about 9 s to about 1 s.
- **Platform coverage**: tested on Windows 11 with Python 3.14 only.

- **Pinning to the taskbar**: the app runs as `python.exe` with its own taskbar identity, so
  its running button shows the app icon. Pinning that running button would pin Python
  itself; to pin the app, pin a shortcut to `run.bat` instead.

## 7. Manual checks recommended

Automated driving cannot replace a person at the screen. Please try:
- mouse-wheel zoom, drag-to-pan and hover tooltips on the Gantt chart;
- the real file dialogs (Import / Export) and opening the exported PDF;
- the app on a laptop screen at 125 % and 150 % scaling, and in the light theme;
- a long playback at 16× speed with a large workload;
- the in-app dialogs with the keyboard (Tab, Enter, Esc) and with a screen reader
  (Narrator: Win + Ctrl + Enter) if accessibility matters for your audience.

## 8. Re-running the QA

```bat
venv\Scripts\python.exe -m pytest
venv\Scripts\python.exe tools\qa_harness.py                       & rem all scenarios (~10 min)
venv\Scripts\python.exe tools\qa_harness.py exports\qa resize,corrupt  & rem selected scenarios
```

## 9. Polish phases H1–H5 · 2026-12-12

| Check | How | Result |
|---|---|---|
| No course / "OS project" wording | `tests/test_branding.py`: every string of every page, the sign-in screen and the tour; every paragraph of a PDF report and of the manual | Pass |
| No Windows message boxes or pop-up dialogs | `tests/test_dialogs.py` scans the GUI code for `QMessageBox`, `QInputDialog`, `QErrorMessage` and `QDialog` subclasses (only the stand-alone start-up/crash window may be one) | Pass |
| In-app dialog behaviour | dimmed layer covers the whole window; Esc = cancel, Enter = focused or default button; Tab stays inside; Cancel is the default for delete / clear / reset / sign out; closing the window answers Cancel; recovery code cannot be skipped; fits and scrolls at 960 × 560; follows resizes; both themes (pixel check of the card colour) | Pass |
| Dark title bar | Windows' own read-back of the window setting: 1 → 0 → 1 when switching dark → light → dark; real launch in dark theme: 1 | Pass |
| Logo and app icon | `assets/app.ico` holds 10 sizes (16–256 px), the 16–32 px frames use the simplified drawing; logo in sidebar, sign-in, About, PDF report header and manual cover; real launch: the taskbar shows the app's own button with the chip icon (not Python's) and the window has its large and small icons | Pass |
| Icons | all 66 glyphs used by the GUI exist in Segoe Fluent Icons (Windows 11) **and** Segoe MDL2 Assets (Windows 10); every button and text field has a screen-reader name; every icon-only button has a tooltip | Pass |
| Display scaling | sign-in, recovery-code dialog, Dashboard, Process Manager, Settings, About and the random-generator dialog at 960 × 560 with 125 % and 150 % scaling: no clipped buttons, dialogs inside the window | Pass |
| Regression | full suite 321 passed; QA harness 91 pass / 0 fail; 500-process timings unchanged (Analysis page 3.1 s, rerun twice) | Pass |

Problems caught by the new tests before release: a stand-alone dialog window could be
garbage-collected while still open (now kept referenced until it closes), and Tab could
leave a dialog because the focus walk stopped early (Python wrapper ids are reused; now
bounded by a step count).

## 10. Feature phase I (MLFQ, aging and fairness, quantum sweep) · 2026-12-12

| Check | How | Result |
|---|---|---|
| MLFQ schedules | 13 hand-traced tests (classic sample, preemption at the front of a level, round-robin and FCFS bottom levels, boost lifting a starving job, boost order vs arrivals, switch overhead, an arrival during a switch, slice estimate and limit); 1,500 random workloads identical to an independent tick-by-tick MLFQ; invariants with random levels, quanta, boost and overhead | Pass |
| Aging | 12 hand-traced tests (non-preemptive k = 2, 3, 4; preemptive k = 3 with and without overhead; cap at the top priority; mirrored priority order; aging steps for the log; starvation demo P1 14 → 8); 2,400 random workloads identical to the tick-by-tick reference | Pass |
| Fairness measures | FCFS on the classic sample by hand (max WT 13, σ = √22.1875, avg TAT/BT 2.0625, Jain 94864/113912); Jain's index extremes; threshold and flags | Pass |
| Quantum sweep | knee on hand-made data, 80 % rule, every point equal to a single Round Robin run, q = longest burst equals FCFS, slice-limit skipping; worst case (bursts of 10,000,000) 0.5 s, 500 processes 0.3 s | Pass |
| Playback | level queues, levels, aged priorities, demotion / boost / aging log lines (aging listed before the preemption it causes), switch-time display | Pass |
| History | MLFQ and aging runs reopen with their settings and queue record; damaged settings fall back to defaults; a version 2 database is backed up (`cpu_scheduler.pre-v3-<date>.db`) before the upgrade | Pass |
| GUI | MLFQ/aging/threshold controls, aging comparison, sweep, Level/Priority columns, ⚠ flags in Gantt, Analysis and Battle, reset, Battle labels "with aging"; 960 × 560 without horizontal overflow (harness) | Pass |
| Guided tour | 13 steps including fairness, MLFQ/aging and the quantum sweep (“Run the sweep for me”); every step fits a 960 × 560 window; a step that opens a page for the first time now scrolls its widget fully into view (it could be cut off at the bottom; test fails without the fix) | Pass |
| QA harness | 15 scenarios, **113 pass / 0 fail**; stderr only the expected database/settings log lines | Pass |
| Regression | full suite 396 passed (414 after section 11) | Pass |

Two older bugs surfaced while testing the new controls and screenshots (QA-20, QA-21 in
section 4): saving any setting changed on the Scheduling Algorithms page failed, and the
queue chips inside cards never showed their colour. A bug in the new code — the MLFQ slice
estimate counted no slice for an FCFS bottom level — was caught by its hand-calculated test
before release.

Honest notes for the demonstration: aging lowers the longest wait but can raise the average
and lower Jain's index (the urgent processes wait a little longer); with the automatic
threshold (twice the average wait) a run where almost nobody waits can flag several
processes with modest waits. Both are explained in the app and in the manual.

## 11. Desktop app, installer and security hardening · 2026-12-12
| Area | What was checked | Result |
|---|---|---|
| Data location | installed app keeps database, settings, session and log in `%LOCALAPPDATA%\CPU Scheduling Simulator`; from source everything stays in the project folder (7 tests, `tests/test_packaging.py`) | Pass |
| Google sign-in in the installed app | client shipped with the app is used unless the data folder has its own copy (tests above) | Pass |
| "Remember me" token | encrypted with Windows DPAPI: round trip, no plain token in `session.json`, a changed file or blob is rejected, damaged files give no token, the old plain format is read once and re-saved encrypted (11 tests, `tests/test_secure_store.py`) | Pass |
| Built app (`--self-test`) | the packaged `.exe` opens off-screen with temporary data: Google client readable, token encryption, all 7 algorithms, battle, all 9 pages, PDF + CSV export | Pass |
| Normal start of the built app | starts and keeps running; creates its data folder, database and log file | Pass |
| Dependencies | `pip-audit` over the venv: no known vulnerabilities (re-run before every build) | Pass |
| Installer | Inno Setup per-user installer with SHA-256 checksum file; not code-signed (Windows shows “unknown publisher”) | Built (install on a clean PC to be tried by the user) |
| Regression | full suite **414 passed**, 0 failed | Pass |


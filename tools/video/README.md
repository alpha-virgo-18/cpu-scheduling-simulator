# Demo video tools

These scripts record the narrated demo video of the CPU Scheduling Simulator straight from
the running application: real clicks, real results, burned-in captions, and a neural voice.
Nothing in the application itself is changed.

## Output (`exports/video/`)

| File | What it is |
|---|---|
| `CPU_Scheduling_Simulator_Demo.mp4` | the video: 1920×1080, 30 fps, H.264 + AAC, captions burned in |
| `CPU_Scheduling_Simulator_Demo.srt` / `.vtt` | the same captions as separate subtitle files |
| `chapters.txt` | chapter time stamps (YouTube format) |
| `thumbnail.png` | 1280×720 thumbnail |
| `storyboard.md`, `narration_script.md` | the plan and the script, generated from `script_data.py` |
| `QA_REPORT.md`, `qa/sheet_*.png` | quality checks and a frame every 10 s |
| `cache/` | voice clips, scene segments, logs (safe to delete; rebuilt when needed) |

## Setup (once)

```
venv\Scripts\python.exe -m pip install -r tools\video\requirements-video.txt
```

`edge-tts` sends only the narration sentences to Microsoft's speech service. The clips are
cached in `exports/video/cache/voice/`, so later renders work offline unless a sentence
changes.

## Commands

```
venv\Scripts\python.exe tools\video\render.py               every scene, then assemble
venv\Scripts\python.exe tools\video\render.py --scene 9     re-render scene 9, then assemble
venv\Scripts\python.exe tools\video\render.py --from 9      re-render scenes 9–15, then assemble
venv\Scripts\python.exe tools\video\render.py --assemble    only join the existing segments
venv\Scripts\python.exe tools\video\render.py --dry-run     run every scene without drawing
venv\Scripts\python.exe tools\video\qa.py                   QA report, frame sheets, thumbnail
venv\Scripts\python.exe tools\video\make_docs.py            storyboard.md + narration_script.md
```

A full render takes about 15–20 minutes. Rendering a single scene replays the earlier scenes
in *fast* mode (the same clicks without drawing), so the app is in exactly the state the
full run would have reached.

## Files

| File | Role |
|---|---|
| `script_data.py` | single source of truth: scenes, on-screen actions, narration, fact list |
| `captions.py` | caption layout (≤ 2 lines × 42 characters), `.srt` / `.vtt` writers |
| `voice.py` | narration with edge-tts (voice `en-US-AndrewMultilingualNeural`, +10 % rate), cache, word timings |
| `engine.py` | recorder: off-screen app grabs, camera zoom, cursor, highlights, captions, cards |
| `graphics.py` | motion graphics drawn in code (title, problem, architecture, verification, conclusion) |
| `scenes.py` | what happens on screen in each scene, synchronised with the narration |
| `render.py` | runs the app, renders scene segments, joins them, normalises loudness |
| `qa.py` | measurements and checks for the finished file, thumbnail |
| `make_docs.py` | writes the storyboard and the narration script |

## How it works

- **The real app, off-screen.** `render.py` starts the application with a temporary
  database and settings folder (deleted afterwards) and a throw-away account
  (Demo Student, demo@example.com). The window is never shown on the desktop
  (`WA_DontShowOnScreen`); each frame is a grab of the 1440×810 window at 1.5× scale
  (2160×1215 pixels), scaled to 1080p. On a monitor that is not at 150 %, the script
  restarts itself with a `QT_SCALE_FACTOR` that gives the same result.
- **Synchronised with the voice.** Each sentence is synthesised separately, so its start
  time is known exactly; the service's word boundaries time the captions and on-screen cues
  (`d.at(k)`, `d.at_word(k, "word")`).
- **Numbers are checked while recording.** Every number the narration speaks is read from
  the running app (`expect()` in `scenes.py`); a mismatch stops the render. `qa.py`
  recomputes them again with `core/` alone.
- **What is drawn instead of captured.** Qt shows tooltips, drop-down lists and menus as
  separate windows, which a window grab cannot capture. The recorder draws them in the app's
  style: the Gantt tooltip uses the app's own hover text (`lookup_segment`). The native
  save-file dialog of the export is replaced by a temporary path; the PDF itself is written by
  the app's exporter. In-app dialogs (`DialogCard`) are real; the scene script clicks their
  buttons. Short notices (toasts) are hidden: they run on wall-clock timers and would sit
  under the captions.
- **Encoding.** Frames are piped to the ffmpeg bundled with `imageio-ffmpeg` (libx264,
  CRF 18, yuv420p, BT.709). Each scene is a separate segment with a WAV of exactly the same
  length; the final step joins them, normalises the narration to −16 LUFS (two-pass
  `loudnorm`, true peak ≤ −1.5 dBTP) and encodes AAC 192 kb/s.

"""Quality checks for the finished video, plus the thumbnail.

    venv\\Scripts\\python.exe tools\\video\\qa.py

Writes exports/video/QA_REPORT.md, exports/video/thumbnail.png and contact sheets of a frame
every 10 s (exports/video/qa/). Checks: container/codec/duration/size, audio vs video
length, loudness, caption rules and sync (measured on the final audio), the narration
numbers recomputed with core/ (no GUI), the numbers the scene scripts read from the app,
and spelling (Microsoft Word's dictionary through COM, if Word is installed).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]

from render import CACHE, FINAL, OUT, SCENE_COUNT, ffmpeg, measure_loudness, probe, segment_path  # noqa: E402

QA_DIR = OUT / "qa"
SAMPLE_EVERY = 10  # seconds
SYNC_LIMIT = 0.150
# Technical words and names Word's dictionary does not know (checked by hand).
KNOWN_WORDS = {"PySide6", "PySide", "Mr", "Matplotlib", "SQLite", "Huzaifa", "Ayub", "Nasir", "Jain's", "Jain",
               "FCFS", "SJF", "SRTF", "MLFQ", "RR", "Q0", "Q1", "Q2", "P1", "P2", "P3", "P4",
               "P5", "PDF", "CSV", "GUI", "I/O", "preemptive", "non-preemptive", "pytest",
               "run_algorithm", "gui", "core", "algorithms", "visualization", "database",
               "SchedulerConfig"}


# --------------------------------------------------------------------------- measurements

def decode_audio(path: Path):
    import numpy as np
    from voice import FFMPEG
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-map", "0:a:0", "-f", "s16le",
                          "-ac", "1", "-ar", "48000", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def video_frames(path: Path) -> int:
    log = ffmpeg("-i", str(path), "-map", "0:v:0", "-c", "copy", "-f", "null", "-", capture=True)
    return int(re.findall(r"frame=\s*(\d+)", log)[-1])


def scene_metas() -> list[dict]:
    return [json.loads(segment_path(i).with_suffix(".json").read_text(encoding="utf-8"))
            for i in range(SCENE_COUNT)]


def caption_checks(metas, audio) -> dict:
    """Caption rules, text = narration, and measured sync of every sentence start."""
    import numpy as np

    from script_data import SCENES
    from voice import SAMPLE_RATE
    window = SAMPLE_RATE // 100  # 10 ms
    usable = len(audio) // window * window
    rms = np.sqrt((audio[:usable].reshape(-1, window) ** 2).mean(axis=1))
    threshold = 10 ** (-38 / 20)  # −38 dBFS: speech, not codec noise
    problems, offsets, sentences, total, offset = [], [], 0, 0, 0.0
    from engine import FPS
    for meta, scene in zip(metas, SCENES):
        caps = meta["captions"]
        total += len(caps)
        for c in caps:
            duration = c["end"] - c["start"]
            if len(c["lines"]) > 2 or any(len(line) > 42 for line in c["lines"]):
                problems.append(f"scene {meta['scene']}: caption too long {c['lines']}")
            if not 1.0 <= duration <= 6.0 + 1e-6:
                problems.append(f"scene {meta['scene']}: caption lasts {duration:.2f} s")
        for a, b in zip(caps, caps[1:]):
            if b["start"] < a["end"] - 1e-6:
                problems.append(f"scene {meta['scene']}: captions overlap at {b['start']:.2f}")
        spoken = " ".join(scene["narration"])
        shown = " ".join(" ".join(c["lines"]) for c in caps)
        if spoken.split() != shown.split():
            problems.append(f"scene {meta['scene']}: caption text differs from the narration")
        for start in meta["sentence_starts"]:
            sentences += 1
            first = next(c for c in caps if abs(c["start"] - start) < 1e-6)
            t0 = offset + first["start"]
            lo, hi = int((t0 - 0.4) * 100), int((t0 + 0.6) * 100)
            loud = np.nonzero(rms[lo:hi] > threshold)[0]
            onset = (lo + loud[0]) / 100 if loud.size else None
            if onset is None:
                problems.append(f"no speech found near {t0:.2f} s")
            else:
                offsets.append(onset - t0)
        offset += meta["frames"] / FPS
    worst = max(offsets, key=abs) if offsets else None
    if worst is not None and abs(worst) > SYNC_LIMIT:
        problems.append(f"caption/speech offset {worst * 1000:.0f} ms exceeds ±150 ms")
    return {"captions": total, "sentences": sentences, "problems": problems,
            "mean_ms": 1000 * sum(offsets) / len(offsets), "worst_ms": 1000 * worst,
            "max_abs_ms": 1000 * max(abs(o) for o in offsets)}


def recompute_numbers() -> list[dict]:
    """Every number the narration speaks, recomputed straight from core/ (no GUI)."""
    from dataclasses import replace

    from core.models import SchedulerConfig
    from core.process import sample_processes
    from core.scheduler import run_algorithm, run_all
    from core.sweep import quantum_sweep
    classic = sample_processes("Classic textbook (4 processes)")
    starve = sample_processes("Starvation demo (8 processes)")
    base = SchedulerConfig(time_quantum=2)
    battle = run_all(classic, base)
    rr = battle["rr"]

    def wait(result, pid):
        return next(r.waiting_time for r in result.process_results if r.pid == pid)

    mlfq = run_algorithm("mlfq", starve, base)
    boosted = run_algorithm("mlfq", starve, replace(base, mlfq_boost=5))
    prio = run_algorithm("priority_p", starve, base)
    aged = run_algorithm("priority_p", starve, replace(base, aging_interval=2))
    sweep = quantum_sweep(classic, base)
    overhead = run_algorithm("rr", classic, replace(base, context_switch_enabled=True,
                                                    context_switch_cost=1))
    rows = [
        ("6", "RR q=2 average waiting time", f"{rr.metrics.avg_waiting_time:.2f}", "9.75"),
        ("6", "RR q=2 context switches", rr.metrics.context_switches, 11),
        ("8", "lowest average waiting (SRTF)", f"{battle['srtf'].metrics.avg_waiting_time:.2f}",
         "5.00"),
        ("8", "SRTF is the lowest",
         min(battle, key=lambda k: battle[k].metrics.avg_waiting_time), "srtf"),
        ("8", "MLFQ average response", f"{battle['mlfq'].metrics.avg_response_time:.2f}", "1.50"),
        ("8", "MLFQ is the fastest to respond",
         min(battle, key=lambda k: battle[k].metrics.avg_response_time), "mlfq"),
        ("8", "RR Jain's index", f"{rr.metrics.jain_fairness:.3f}", "0.990"),
        ("8", "RR is the fairest", max(battle, key=lambda k: battle[k].metrics.jain_fairness),
         "rr"),
        ("8", "FCFS longest wait (P4)", wait(battle["fcfs"], "P4"), 13),
        ("9", "MLFQ: P1 waiting, no boost", wait(mlfq, "P1"), 14),
        ("9", "MLFQ: P1 waiting, boost every 5", wait(boosted, "P1"), 10),
        ("10", "Priority (P): P1 waiting", wait(prio, "P1"), 14),
        ("10", "with aging k=2: P1 waiting", wait(aged, "P1"), 8),
        ("10", "average waiting without aging", f"{prio.metrics.avg_waiting_time:.2f}", "1.75"),
        ("10", "average waiting with aging (exact)", aged.metrics.avg_waiting_time, 3.125),
        ("10", "Jain's index without → with aging",
         f"{prio.metrics.jain_fairness:.3f} → {aged.metrics.jain_fairness:.3f}", "0.940 → 0.778"),
        ("11", "sweep quanta", f"{sweep.points[0].quantum}–{sweep.points[-1].quantum}", "1–8"),
        ("11", "switches q=1 → q=8",
         f"{sweep.points[0].context_switches} → {sweep.points[-1].context_switches}", "20 → 3"),
        ("11", "knee / 80 % rule", f"{sweep.knee} / {sweep.rule_of_thumb}", "3 / 8"),
        ("12", "RR total time without → with switch cost 1",
         f"{rr.total_time} → {overhead.total_time}", "22 → 33"),
        ("12", "CPU utilization with switch cost 1", f"{overhead.metrics.cpu_utilization:.2f}",
         "66.67"),
    ]
    return [{"scene": s, "check": c, "core": str(v), "narration": str(e), "ok": str(v) == str(e)}
            for s, c, v, e in rows]


def spelling() -> dict:
    """Unique words of the narration and on-screen texts, checked with Word's dictionary."""
    from script_data import SCENES, TITLE
    texts = [t for s in SCENES for t in s["narration"]] + list(TITLE.values())
    source = (HERE / "graphics.py").read_text(encoding="utf-8")
    texts += re.findall(r'"([A-Z][^"{}\n]{3,})"', source)
    words = sorted({w.strip("'-") for t in texts for w in re.findall(r"[A-Za-z][A-Za-z'/-]*", t)})
    words = [w for w in words if w and w not in KNOWN_WORDS]
    listing = CACHE / "spell_words.txt"
    listing.write_text("\n".join(words), encoding="utf-8")
    script = (
        "$ErrorActionPreference = 'Stop'\n"
        "$word = New-Object -ComObject Word.Application\n"
        "try {\n"
        f"  Get-Content -Encoding UTF8 '{listing}' | ForEach-Object {{\n"
        "    if (-not $word.CheckSpelling($_)) { $_ } }\n"
        "} finally { $word.Quit() }\n")
    done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    if done.returncode != 0:
        return {"checked": len(words), "flagged": None, "error": done.stderr.strip()[-400:]}
    return {"checked": len(words), "flagged": [w for w in done.stdout.split() if w]}


# --------------------------------------------------------------------------- pictures

def sample_frames(duration: float) -> list[Path]:
    QA_DIR.mkdir(parents=True, exist_ok=True)
    for old in QA_DIR.glob("frame_*.jpg"):
        old.unlink()
    ffmpeg("-i", str(FINAL), "-vf", f"fps=1/{SAMPLE_EVERY},scale=480:-1", "-q:v", "3",
           str(QA_DIR / "frame_%03d.jpg"))
    return sorted(QA_DIR.glob("frame_*.jpg"))


def contact_sheets(frames: list[Path]) -> list[Path]:
    """4 × 4 frames per sheet, each labelled with its time stamp."""
    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QColor, QImage, QPainter

    from engine import font
    for old in QA_DIR.glob("sheet_*.png"):
        old.unlink()
    sheets = []
    for n in range(0, len(frames), 16):
        group = frames[n:n + 16]
        sheet = QImage(4 * 490 + 10, ((len(group) + 3) // 4) * 285 + 10, QImage.Format_RGB32)
        sheet.fill(QColor("#20242c"))
        p = QPainter(sheet)
        p.setRenderHint(QPainter.Antialiasing)
        for i, path in enumerate(group):
            x, y = 10 + (i % 4) * 490, 10 + (i // 4) * 285
            p.drawImage(QRectF(x, y, 480, 270), QImage(str(path)))
            index = n + i
            stamp = index * SAMPLE_EVERY  # fps filter: frame k is taken at k × 10 s
            label = f"{stamp // 60}:{stamp % 60:02d}"
            p.fillRect(QRectF(x, y, 70, 30), QColor(0, 0, 0, 170))
            p.setFont(font(18))
            p.setPen(QColor("#ffffff"))
            p.drawText(QPointF(x + 8, y + 22), label)
        p.end()
        path = QA_DIR / f"sheet_{n // 16 + 1}.png"
        sheet.save(str(path))
        sheets.append(path)
    return sheets


def thumbnail(metas) -> Path:
    """1280×720: the app's Gantt chart from scene 6 beside the title."""
    from PySide6.QtCore import QPointF, QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QLinearGradient, QPainter, QPainterPath, QPen

    from engine import ACCENT, INK, MUTED, draw_logo, font
    from engine import FPS
    start6 = sum(m["frames"] for m in metas[:6]) / FPS
    moment = start6 + metas[6]["sentence_starts"][1] - 0.12  # Gantt shown, no highlight yet
    shot = CACHE / "thumb_source.png"
    ffmpeg("-ss", f"{moment:.3f}", "-i", str(FINAL), "-frames:v", "1", str(shot))
    source = QImage(str(shot))
    image = QImage(1280, 720, QImage.Format_RGB32)
    image.fill(QColor("#ffffff"))
    p = QPainter(image)
    p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform
                     | QPainter.TextAntialiasing)
    crop = QRectF(345, 205, 980, 500)  # Gantt chart (first time units), below the cursor
    target = QRectF(590, 150, 780, 780 * crop.height() / crop.width())
    for i, a in enumerate((34, 20, 10)):
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(20, 33, 61, a))
        p.drawRoundedRect(target.adjusted(-2 * i - 2, -2 * i + 4, 2 * i + 2, 2 * i + 12), 16, 16)
    clip = QPainterPath()
    clip.addRoundedRect(target, 14, 14)
    p.save()
    p.setClipPath(clip)
    p.drawImage(target, source, crop)
    p.restore()
    p.setPen(QPen(QColor("#d5dce6"), 2))
    p.setBrush(Qt.NoBrush)
    p.drawRoundedRect(target, 14, 14)
    fade = QLinearGradient(QPointF(560, 0), QPointF(700, 0))
    fade.setColorAt(0, QColor(255, 255, 255, 255))
    fade.setColorAt(1, QColor(255, 255, 255, 0))
    p.fillRect(QRectF(0, 0, 700, 720), fade)
    draw_logo(p, QRectF(64, 86, 96, 96))
    p.setPen(INK)
    p.setFont(font(60, QFont.Bold))
    p.drawText(QPointF(60, 290), "CPU Scheduling")
    p.drawText(QPointF(60, 368), "Simulator")
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRoundedRect(QRectF(64, 398, 130, 9), 4.5, 4.5)
    p.setPen(MUTED)
    p.setFont(font(28, QFont.DemiBold))
    p.drawText(QPointF(62, 466), "7 algorithms · Gantt playback")
    p.drawText(QPointF(62, 506), "fairness · MLFQ · aging")
    tag = QRectF(62, 568, 360, 58)
    p.setPen(Qt.NoPen)
    p.setBrush(ACCENT)
    p.drawRoundedRect(tag, 29, 29)
    p.setPen(QColor("#ffffff"))
    p.setFont(font(25, QFont.DemiBold))
    p.drawText(tag, Qt.AlignCenter, "Full demo · 1080p")
    p.end()
    path = OUT / "thumbnail.png"
    image.save(str(path))
    return path


# --------------------------------------------------------------------------- report

def main() -> None:
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])  # noqa: F841 (fonts, painting)
    from engine import FPS
    info = probe(FINAL)
    metas = scene_metas()
    frames_expected = sum(m["frames"] for m in metas)
    frames = video_frames(FINAL)
    audio = decode_audio(FINAL)
    audio_seconds = len(audio) / 48000
    loud = measure_loudness(FINAL)
    caps = caption_checks(metas, audio)
    numbers = recompute_numbers()
    app_checks = [f for m in metas for f in m["facts"]]
    notes = [f"scene {m['scene']}: {n}" for m in metas for n in m["notes"]]
    spell = spelling()
    sampled = sample_frames(info["duration"])
    sheets = contact_sheets(sampled)
    thumb = thumbnail(metas)
    from PySide6.QtGui import QImage
    thumb_size = QImage(str(thumb)).size()

    ok_av = frames == frames_expected and abs(audio_seconds - frames / FPS) < 0.05
    ok_loud = abs(float(loud["input_i"]) + 16) <= 0.5 and float(loud["input_tp"]) <= -1.0
    ok_numbers = all(r["ok"] for r in numbers) and all(f["ok"] for f in app_checks)
    ok_caps = not caps["problems"]
    lines = [
        "# Demo video — QA report", "",
        f"File: `exports/video/{FINAL.name}`", "",
        "## Summary", "",
        "| Check | Result |", "|---|---|",
        f"| Duration | {int(info['duration'] // 60)}:{info['duration'] % 60:05.2f} "
        f"({info['duration']:.2f} s) |",
        f"| Size | {info['bytes'] / 1e6:.1f} MB |",
    ]
    lines += [f"| {s.split(':')[0]} stream | {s.split(': ', 1)[1]} |" for s in info["streams"]]
    lines += [
        f"| Video frames | {frames} (expected {frames_expected} = sum of the scene segments) "
        f"{'✅' if frames == frames_expected else '❌'} |",
        f"| Audio length vs video | {audio_seconds:.3f} s vs {frames / FPS:.3f} s "
        f"(difference {abs(audio_seconds - frames / FPS) * 1000:.0f} ms) "
        f"{'✅' if ok_av else '❌'} |",
        f"| Loudness | {loud['input_i']} LUFS integrated, true peak {loud['input_tp']} dBTP "
        f"(target −16 LUFS, no clipping) {'✅' if ok_loud else '❌'} |",
        f"| Captions | {caps['captions']} captions, {caps['sentences']} sentences; ≤ 2 lines × 42 "
        f"characters, 1–6 s each, text identical to the narration "
        f"{'✅' if ok_caps else '❌'} |",
        f"| Caption sync (measured) | sentence captions vs speech onset in the final audio: "
        f"mean {caps['mean_ms']:+.0f} ms, worst {caps['worst_ms']:+.0f} ms (limit ±150 ms) "
        f"{'✅' if caps['max_abs_ms'] <= 150 else '❌'} |",
        f"| Numbers (core/) | {sum(r['ok'] for r in numbers)} / {len(numbers)} narration numbers "
        f"recomputed {'✅' if all(r['ok'] for r in numbers) else '❌'} |",
        f"| Numbers (app) | {sum(f['ok'] for f in app_checks)} / {len(app_checks)} values read "
        f"from the running app during the recording "
        f"{'✅' if all(f['ok'] for f in app_checks) else '❌'} |",
        f"| Spelling | {spell['checked']} distinct words checked with Microsoft Word's dictionary; "
        + (f"flagged: {', '.join(spell['flagged']) or 'none'}" if spell["flagged"] is not None
           else f"not run ({spell.get('error')})") + " |",
        f"| Frames sampled | {len(sampled)} (one every {SAMPLE_EVERY} s), contact sheets "
        f"{', '.join(f'`qa/{p.name}`' for p in sheets)} |",
        f"| Thumbnail | `thumbnail.png` {thumb_size.width()}×{thumb_size.height()} |",
        "", "## Verification figures in scene 14", "",
        "Re-checked before rendering: full test suite (`pytest`) 396 passed, 0 failed; QA "
        "harness (`tools/qa_harness.py`) 15 scenarios, PASS 113 / FAIL 0; cross-check workloads "
        "6 algorithms × 2 priority orders × 300 + 1,500 (MLFQ) + 2 × 2 × 600 (aging) = 7,500; "
        "defects QA-01 … QA-22 in docs/QA_REPORT.md = 22.", "",
        "## Narration numbers recomputed with core/", "",
        "| Scene | Check | core/ | Narration | |", "|---|---|---|---|---|"]
    lines += [f"| {r['scene']} | {r['check']} | {r['core']} | {r['narration']} | "
              f"{'✅' if r['ok'] else '❌'} |" for r in numbers]
    lines += ["", "Spoken values match what the app shows: the aging table shows the average "
              "wait with aging to two decimals (3.12; exact 3.125), and the overhead table shows "
              "66.67 %, so the narration uses those values.", "",
              "## Values read from the running app during the recording", "",
              "| Check | App shows | Expected | |", "|---|---|---|---|"]
    lines += [f"| {f['check']} | {f['app']} | {f['expected']} | {'✅' if f['ok'] else '❌'} |"
              for f in app_checks]
    lines += ["", "## Timing notes from the recording", ""]
    lines += [f"- {n}" for n in notes] or ["- none (every action happened on its narration cue)"]
    if caps["problems"]:
        lines += ["", "## Caption problems", ""] + [f"- {x}" for x in caps["problems"]]
    lines += ["", "## Privacy and honesty", "",
              "- Recorded with a temporary database and settings folder (deleted afterwards) and "
              "the throw-away account Demo Student / demo@example.com; its password is typed as "
              "dots and its recovery code is never displayed.",
              "- The real history, accounts, settings and the Google OAuth client file are not "
              "read: the Google client path points into the temporary folder, so the app shows "
              "“Google sign-in is not set up on this computer”. No Google sign-in is shown.",
              "- “Educational simulation · does not control the Windows scheduler” appears on "
              "the title card, every chapter card, the app's sidebar, scene 12 and the "
              "conclusion; the narration says it in scenes 12 and 15.",
              "- Drawn by the recorder instead of captured (Qt shows them as separate windows): "
              "the Gantt tooltip (text from the app's own hover function), the sample drop-down "
              "list and the Export menu. The save-file dialog of the export is replaced by a "
              "temporary path; the PDF is written by the app's own exporter."]
    (OUT / "QA_REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:22]))


if __name__ == "__main__":
    main()

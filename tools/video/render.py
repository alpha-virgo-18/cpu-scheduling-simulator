"""Render the demo video from the live application.

    venv\\Scripts\\python.exe tools\\video\\render.py               every scene, then assemble + QA
    venv\\Scripts\\python.exe tools\\video\\render.py --scene 9     re-render scene 9 (or 6,11,13) + assemble
    venv\\Scripts\\python.exe tools\\video\\render.py --from 9      re-render scenes 9–15 (+ assemble)
    venv\\Scripts\\python.exe tools\\video\\render.py --assemble    only join existing scene segments
    venv\\Scripts\\python.exe tools\\video\\render.py --test        checkpoint clip (scene 6, 5 sentences)

Earlier scenes are replayed in *fast* mode (same actions, nothing drawn), so a scene
rendered on its own starts from exactly the state the full run would give it.
A temporary database and a throw-away demo account are used; nothing of the real
installation (history, accounts, settings, Google client file) is read or shown.
Outputs go to exports/video/.
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "exports" / "video"
CACHE = OUT / "cache"
SEGMENTS = CACHE / "segments"
FINAL = OUT / "CPU_Scheduling_Simulator_Demo.mp4"
TARGET_DPR = 1.5  # 1440×810 window → 2160×1215 pixels, scaled to 1920×1080
LOUDNESS = "I=-16:TP=-1.5:LRA=11"
SCENE_COUNT = 16
sys.path[:0] = [str(HERE), str(ROOT)]


# --------------------------------------------------------------------------- app

def start_qt():
    """QApplication rendering at exactly 1.5× (re-launches with QT_SCALE_FACTOR if needed)."""
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    dpr = app.primaryScreen().devicePixelRatio()
    if abs(dpr - TARGET_DPR) > 0.01:
        if os.environ.get("VIDEO_SCALE_SET"):
            raise SystemExit(f"Could not set a 1.5× scale (screen reports {dpr}).")
        env = dict(os.environ, QT_SCALE_FACTOR=f"{TARGET_DPR / dpr:.6f}", VIDEO_SCALE_SET="1")
        raise SystemExit(subprocess.call([sys.executable, *sys.argv], env=env))
    return app


class _SaveDialog:
    """Stands in for the native save-file dialog of the Export menu (a separate OS window
    that cannot be filmed): the app's own export code writes to a temporary path."""
    path = ""

    @staticmethod
    def getSaveFileName(*_args, **_kwargs):  # noqa: N802 (Qt naming)
        return _SaveDialog.path, ""


class Session:
    """The real app with a temporary data folder (database, settings) and no pop-ups that
    would show secrets: the recovery code of the demo account is never displayed."""

    def __init__(self, app):
        from PySide6.QtCore import Qt

        import gui.account_dialogs as account_dialogs
        import gui.export_actions as export_actions
        import gui.tutorial as tutorial
        from engine import WINDOW_SIZE
        CACHE.mkdir(parents=True, exist_ok=True)
        self.app = app
        self.facts: list[dict] = []
        self._tmp = tempfile.TemporaryDirectory(dir=CACHE, prefix="session_",
                                                ignore_cleanup_errors=True)
        folder = Path(self._tmp.name)
        (folder / "settings.json").write_text(json.dumps({"theme": "light"}), encoding="utf-8")
        account_dialogs.show_recovery_code = lambda *a, **k: None
        account_dialogs.ask_import_legacy = lambda *a, **k: "later"
        tutorial.ask_take_tour = lambda *a, **k: "later"
        self.export_path = folder / "rr_report.pdf"
        _SaveDialog.path = str(self.export_path)
        export_actions.QFileDialog = _SaveDialog
        from main import create_app_window
        self.state, self.window = create_app_window(folder / "video.db", folder / "settings.json")
        self.window.setAttribute(Qt.WA_DontShowOnScreen)
        self.window.resize(*WINDOW_SIZE)
        self.window.show()
        for _ in range(5):
            app.processEvents()
        size = self.window.size()
        if (size.width(), size.height()) != WINDOW_SIZE:
            raise SystemExit(f"App window is {size.width()}×{size.height()}, expected {WINDOW_SIZE}")

    def install_dialogs(self, d) -> None:
        """In-app dialogs normally wait in a local event loop; here the scene script answers
        them (visibly, by clicking a button of the card) while frames keep being drawn."""
        import gui.dialogs as dialogs
        import gui.process_page as process_page

        def run_dialog(parent, card):
            host = dialogs.open_dialog(parent, card)
            d.process()
            d.touch(0.6)
            if not d.dialog_plans:
                raise RuntimeError(f"Unexpected dialog during the recording: {card.title!r}")
            d.dialog_plans.pop(0)(card)
            if not card.is_finished:
                raise RuntimeError(f"Dialog {card.title!r} was not answered")
            d.process()
            d.touch(0.6)
            del host
            return card.result
        dialogs.run_dialog = run_dialog
        process_page.run_dialog = run_dialog

    def terminal_lines(self) -> list[str]:
        """Real output of the MLFQ and aging test files (cached for re-renders)."""
        cache = CACHE / "terminal.txt"
        if not cache.exists():
            command = [sys.executable, "-m", "pytest", "tests/test_mlfq.py", "tests/test_aging.py",
                       "-o", "addopts=", "-v", "-p", "no:cacheprovider", "--no-header",
                       "--color=no"]
            done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace",
                                  env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
            if done.returncode != 0:
                raise RuntimeError(f"tests failed:\n{done.stdout[-3000:]}")
            lines = [line.rstrip() for line in done.stdout.splitlines() if line.strip()]
            lines = [re.sub(r"\s+\[\s*\d+%\]$", "", line) for line in lines]
            lines = [line for line in lines if not set(line) <= set("=-_ ") or "passed" in line]
            header = "$ python -m pytest tests/test_mlfq.py tests/test_aging.py -v"
            cache.write_text("\n".join([header] + lines), encoding="utf-8")
        return cache.read_text(encoding="utf-8").splitlines()

    def close(self) -> None:
        self.window.close()
        self.app.processEvents()
        del self.state, self.window
        gc.collect()
        self._tmp.cleanup()


# --------------------------------------------------------------------------- ffmpeg helpers

def ffmpeg(*args: str, capture: bool = False) -> str:
    from voice import FFMPEG
    done = subprocess.run([FFMPEG, "-hide_banner", "-y", *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if done.returncode != 0:
        raise RuntimeError(f"ffmpeg {' '.join(args[:6])} … failed:\n{done.stderr[-2000:]}")
    return done.stderr if capture else ""


def measure_loudness(path: Path) -> dict:
    log = ffmpeg("-i", str(path), "-af", f"loudnorm={LOUDNESS}:print_format=json",
                 "-f", "null", "-", capture=True)
    return json.loads(log[log.rindex("{"):log.rindex("}") + 1])


def normalise(wav_in: Path, wav_out: Path) -> dict:
    """Two-pass EBU R128 normalisation to −16 LUFS (linear gain, true peak ≤ −1.5 dBTP)."""
    m = measure_loudness(wav_in)
    filt = (f"loudnorm={LOUDNESS}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:"
            f"measured_LRA={m['input_lra']}:measured_thresh={m['input_thresh']}:"
            f"offset={m['target_offset']}:linear=true:print_format=json")
    ffmpeg("-i", str(wav_in), "-af", filt, "-ar", "48000", "-c:a", "pcm_s16le", str(wav_out))
    return measure_loudness(wav_out)


def mux(video: Path, wav: Path, out: Path) -> None:
    ffmpeg("-i", str(video), "-i", str(wav), "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart",
           str(out))


def probe(path: Path) -> dict:
    """Duration, size and stream codecs (parsed from ffmpeg's own report)."""
    log = ffmpeg("-i", str(path), "-f", "null", "-", capture=True)
    duration = re.search(r"Duration: (\d+):(\d+):([\d.]+)", log)
    seconds = int(duration[1]) * 3600 + int(duration[2]) * 60 + float(duration[3])
    streams = re.findall(r"Stream #0:\d+.*?: (Video|Audio): ([^\n]+)", log)
    seen, unique = set(), []
    for kind, desc in streams:  # input streams first; skip the null-muxer copies
        if kind not in seen and "wrapped_avframe" not in desc and "pcm_s16le" not in desc:
            unique.append(f"{kind}: {desc.strip()}")
            seen.add(kind)
    return {"duration": seconds, "bytes": path.stat().st_size, "streams": unique}


# --------------------------------------------------------------------------- scenes

def chapter_number(scene_id: int) -> int | None:
    from script_data import SCENES
    chapters = [s["id"] for s in SCENES if s["chapter"]]
    return chapters.index(scene_id) + 1 if scene_id in chapters else None


def segment_path(scene_id: int) -> Path:
    return SEGMENTS / f"scene_{scene_id:02d}.mp4"


def render_scene(d, session, scene_id: int, *, max_sentence: int | None = None,
                 path: Path | None = None) -> dict:
    """Render one scene: video-only segment + its WAV (exactly as long) + timing JSON."""
    import numpy as np

    import voice
    from engine import FPS, FrameWriter, StopScene
    from scenes import SCRIPTS
    from script_data import CHAPTER_CARD_SECONDS, SCENES
    scene = SCENES[scene_id]
    sentences = scene["narration"]
    if max_sentence is not None:
        sentences = sentences[:max_sentence + 1]
    lead = CHAPTER_CARD_SECONDS if scene["chapter"] else 0.0
    audio = voice.build_scene(sentences, OUT, lead=lead)
    path = path or segment_path(scene_id)
    started = time.perf_counter()
    facts_before = len(session.facts)
    d.notes = []
    d.render = True
    d.begin_scene(FrameWriter(voice.FFMPEG, path), audio, max_sentence)
    number = chapter_number(scene_id)
    if number is not None:
        d.chapter_card(number, scene["chapter"], lead)
        d.lower_third(f"CHAPTER {number}", scene["chapter"], start=lead + 0.35)
    try:
        SCRIPTS[scene_id](d, session)
    except StopScene:
        pass
    frames = d.end_scene(audio.duration)
    samples_per_frame = voice.SAMPLE_RATE // FPS
    samples = audio.samples[:frames * samples_per_frame]
    samples = np.concatenate([samples, np.zeros(frames * samples_per_frame - len(samples),
                                                dtype=np.int16)])
    voice.write_wav(path.with_suffix(".wav"), samples)
    meta = {"scene": scene_id, "frames": frames, "seconds": frames / FPS,
            "narration_seconds": audio.duration, "sentence_starts": audio.sentence_starts,
            "sentence_ends": audio.sentence_ends,
            "words": audio.word_times,
            "captions": [{"start": c.start, "end": c.end, "lines": c.lines} for c in audio.captions],
            "facts": session.facts[facts_before:],
            "notes": d.notes, "render_seconds": round(time.perf_counter() - started, 1)}
    path.with_suffix(".json").write_text(json.dumps(meta, indent=1, ensure_ascii=False),
                                         encoding="utf-8")
    print(f"scene {scene_id:2d}: {frames / FPS:6.2f} s, rendered in {meta['render_seconds']} s"
          + (f"  notes: {d.notes}" if d.notes else ""), flush=True)
    return meta


def run_fast(d, session, scene_id: int) -> None:
    """Run a scene's actions without drawing (brings the app to the next scene's state)."""
    from engine import StopScene
    from scenes import SCRIPTS
    d.render = False
    d.begin_scene(None, None)
    try:
        SCRIPTS[scene_id](d, session)
    except StopScene:
        pass
    d.dialog_plans.clear()
    d.render = True


# --------------------------------------------------------------------------- assembly

CHAPTER_TITLES = {0: "Introduction", 1: "The problem", 2: "Architecture"}


def assemble() -> dict:
    """Join the scene segments, normalise the narration, mux, write captions and chapters."""
    import numpy as np

    from captions import write_srt, write_vtt
    from engine import FPS
    from script_data import SCENES
    from voice import SAMPLE_RATE, Caption
    metas = []
    for scene_id in range(SCENE_COUNT):
        path = segment_path(scene_id)
        if not (path.exists() and path.with_suffix(".wav").exists()):
            raise SystemExit(f"Scene {scene_id} has not been rendered yet ({path}).")
        metas.append(json.loads(path.with_suffix(".json").read_text(encoding="utf-8")))
    work = CACHE / "assembly"
    work.mkdir(parents=True, exist_ok=True)
    listing = work / "segments.txt"
    listing.write_text("".join(f"file '{segment_path(i).as_posix()}'\n"
                               for i in range(SCENE_COUNT)), encoding="utf-8")
    video = work / "video.mp4"
    ffmpeg("-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(video))
    import wave
    pieces = []
    for scene_id in range(SCENE_COUNT):
        with wave.open(str(segment_path(scene_id).with_suffix(".wav"))) as wav:
            pieces.append(np.frombuffer(wav.readframes(wav.getnframes()), dtype=np.int16))
    from voice import write_wav
    raw = work / "narration.wav"
    write_wav(raw, np.concatenate(pieces))
    loud = normalise(raw, work / "narration_norm.wav")
    mux(video, work / "narration_norm.wav", FINAL)

    captions, chapters, offset = [], [], 0.0
    for meta, scene in zip(metas, SCENES):
        title = scene["chapter"] or CHAPTER_TITLES[scene["id"]]
        chapters.append((offset, title))
        captions += [Caption(offset + c["start"], offset + c["end"], c["lines"])
                     for c in meta["captions"]]
        offset += meta["frames"] / FPS
    write_srt(captions, FINAL.with_suffix(".srt"))
    write_vtt(captions, FINAL.with_suffix(".vtt"))
    (OUT / "chapters.txt").write_text(
        "".join(f"{int(t // 60)}:{int(t % 60):02d} {title}\n" for t, title in chapters),
        encoding="utf-8")
    total_frames = sum(m["frames"] for m in metas)
    summary = {"frames": total_frames, "seconds": total_frames / FPS,
               "audio_samples": int(sum(len(p) for p in pieces)),
               "audio_seconds": sum(len(p) for p in pieces) / SAMPLE_RATE,
               "loudness": loud, "chapters": chapters}
    (work / "assembly.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False),
                                        encoding="utf-8")
    print(f"assembled {FINAL.name}: {summary['seconds']:.2f} s, "
          f"{loud['input_i']} LUFS, true peak {loud['input_tp']} dBTP", flush=True)
    return summary


# --------------------------------------------------------------------------- commands

def make_test_clip(d, session) -> None:
    from captions import write_srt, write_vtt
    from scenes import prepare_scene_6
    from voice import Caption
    prepare_scene_6(d, session)
    path = CACHE / "test" / "scene_06_test.mp4"
    meta = render_scene(d, session, 6, max_sentence=4, path=path)
    loud = normalise(path.with_suffix(".wav"), path.with_name("audio_norm.wav"))
    out = OUT / "test_scene6.mp4"
    mux(path, path.with_name("audio_norm.wav"), out)
    caps = [Caption(c["start"], c["end"], c["lines"]) for c in meta["captions"]]
    write_srt(caps, out.with_suffix(".srt"))
    write_vtt(caps, out.with_suffix(".vtt"))
    info = probe(out)
    print(json.dumps({"clip": str(out), "frames": meta["frames"], "render_s": meta["render_seconds"],
                      "loudness_I": loud["input_i"], "true_peak": loud["input_tp"],
                      "notes": meta["notes"], **info}, indent=1, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--test", action="store_true", help="checkpoint clip of scene 6")
    parser.add_argument("--scene", help="render only these scenes, e.g. 9 or 6,11,13")
    parser.add_argument("--from", dest="start", type=int, help="render this scene and the rest")
    parser.add_argument("--assemble", action="store_true", help="only join existing segments")
    parser.add_argument("--dry-run", action="store_true",
                        help="run every scene in fast mode (checks numbers, draws nothing)")
    parser.add_argument("--no-assemble", action="store_true")
    args = parser.parse_args()
    if args.assemble:
        assemble()
        return
    app = start_qt()
    from engine import Director
    from gui.theme import palette
    session = Session(app)
    d = Director(app, session.window, palette("light"))
    session.install_dialogs(d)
    started = time.perf_counter()
    try:
        if args.test:
            make_test_clip(d, session)
            return
        if args.dry_run:
            for scene_id in range(SCENE_COUNT):
                run_fast(d, session, scene_id)
                print(f"scene {scene_id:2d} ok", flush=True)
            bad = [f for f in session.facts if not f["ok"]]
            print(json.dumps(session.facts, indent=1, ensure_ascii=False))
            print(f"{len(session.facts)} checks, {len(bad)} failed")
            return
        if args.scene is not None:
            todo = sorted({int(x) for x in args.scene.split(",")})
        else:
            todo = list(range(args.start or 0, SCENE_COUNT))
        for scene_id in range(max(todo) + 1):  # scenes in between replay in fast mode
            if scene_id in todo:
                render_scene(d, session, scene_id)
            else:
                run_fast(d, session, scene_id)
    finally:
        session.close()
    print(f"rendering took {(time.perf_counter() - started) / 60:.1f} min", flush=True)
    if not args.no_assemble:
        assemble()


if __name__ == "__main__":
    main()

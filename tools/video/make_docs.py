"""Write exports/video/storyboard.md and narration_script.md from script_data.py.

    venv\\Scripts\\python.exe tools\\video\\make_docs.py
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from captions import caption_chunks  # noqa: E402
from script_data import (CHAPTER_CARD_SECONDS, FACT_CHECK, PAD_SECONDS, SCENES, TITLE,  # noqa: E402
                         WORDS_PER_MINUTE)

OUT = HERE.parents[1] / "exports" / "video"


def words(scene) -> int:
    return sum(len(s.split()) for s in scene["narration"])


def estimate(scene) -> float:
    speech = words(scene) / WORDS_PER_MINUTE * 60
    return speech + PAD_SECONDS + (CHAPTER_CARD_SECONDS if scene["chapter"] else 0)


def mmss(seconds: float) -> str:
    return f"{int(seconds // 60)}:{int(round(seconds % 60)):02d}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    total_words = sum(words(s) for s in SCENES)
    total = sum(estimate(s) for s in SCENES)

    sb = ["# Storyboard — CPU Scheduling Simulator demo video", "",
          f"**{TITLE['project']}** — {TITLE['subtitle']}  ",
          f"{TITLE['student']}  ", f"{TITLE['course']}", "",
          f"Format: 1920×1080, 30 fps, light app theme. Narration {total_words} words; "
          f"estimated length **{mmss(total)}** at {WORDS_PER_MINUTE} words per minute "
          f"(chapter cards {CHAPTER_CARD_SECONDS} s, {PAD_SECONDS} s pause after each scene). "
          "Exact timings come from the recorded voice at checkpoint 2.", "",
          "| # | Scene | Words | Est. | Starts at |", "|---|---|---|---|---|"]
    clock = 0.0
    for s in SCENES:
        sb.append(f"| {s['id']} | {s['title']} | {words(s)} | {mmss(estimate(s))} | {mmss(clock)} |")
        clock += estimate(s)
    sb += ["", "---", ""]
    for s in SCENES:
        sb += [f"## Scene {s['id']} — {s['title']}  ({mmss(estimate(s))})", "",
               f"**Goal:** {s['goal']}", ""]
        if s["chapter"]:
            sb += [f"**Chapter card ({CHAPTER_CARD_SECONDS} s):** “{s['chapter']}”", ""]
        sb += ["**On-screen actions**", ""] + [f"- {a}" for a in s["actions"]] + [""]
        sb += ["**Overlays**", ""] + [f"- {o}" for o in s["overlays"]] + [""]
        sb += ["**Narration and captions**", ""]
        for sentence in s["narration"]:
            sb.append(f"> {sentence}")
            for chunk in caption_chunks(sentence):
                sb.append(f">  ▸ caption: `{' / '.join(chunk)}`")
            sb.append(">")
        sb += [""]
    sb += ["## Fact check (values read from the simulator)", "", "| Statement | Value |", "|---|---|"]
    sb += [f"| {k} | {v} |" for k, v in FACT_CHECK]
    (OUT / "storyboard.md").write_text("\n".join(sb) + "\n", encoding="utf-8")

    ns = ["# Narration script", "",
          f"{total_words} words · estimated {mmss(total)} · neutral third person", ""]
    for s in SCENES:
        ns += [f"## {s['id']}. {s['title']} ({words(s)} words, ~{mmss(estimate(s))})", "",
               " ".join(s["narration"]), ""]
    (OUT / "narration_script.md").write_text("\n".join(ns) + "\n", encoding="utf-8")
    print(f"{total_words} words, estimated {mmss(total)}")
    for s in SCENES:
        long_caps = [c for sentence in s["narration"] for c in caption_chunks(sentence)
                     if len(c) > 2 or any(len(line) > 42 for line in c)]
        assert not long_caps, (s["id"], long_caps)


if __name__ == "__main__":
    main()

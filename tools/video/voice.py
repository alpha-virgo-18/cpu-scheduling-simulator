"""Narration: Microsoft neural voice (edge-tts) → per-scene audio + exact timings.

Each sentence is synthesised once and cached (exports/video/cache/voice/); only the text
of the narration is sent to Microsoft's speech service. The clips are decoded with the
bundled ffmpeg, trimmed of leading/trailing silence and joined with fixed pauses, so every
sentence start is known exactly. Word boundaries from the service time the captions.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

import imageio_ffmpeg
import numpy as np

from captions import caption_chunks

VOICE = "en-US-AndrewMultilingualNeural"
RATE = "+10%"  # ≈ 146 words per minute (default speed measured at 133)
SAMPLE_RATE = 48_000
LEAD_IN = 0.35  # silence before the first sentence of a scene (after any chapter card)
SENTENCE_GAP = 0.38
TAIL = 0.70  # breathing room at the end of a scene
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()


@dataclass
class Caption:
    start: float
    end: float
    lines: list[str]


@dataclass
class SceneAudio:
    samples: np.ndarray  # int16 mono
    duration: float
    sentence_starts: list[float] = field(default_factory=list)
    sentence_ends: list[float] = field(default_factory=list)
    captions: list[Caption] = field(default_factory=list)
    word_times: list[list[tuple[float, str]]] = field(default_factory=list)


def _cache_dir(root: Path) -> Path:
    path = root / "cache" / "voice"
    path.mkdir(parents=True, exist_ok=True)
    return path


async def _synthesise(text: str) -> tuple[bytes, list[tuple[float, float, str]]]:
    import edge_tts
    communicate = edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary")
    audio, words = bytearray(), []
    async for chunk in communicate.stream():
        if chunk["type"] == "audio":
            audio += chunk["data"]
        elif chunk["type"] == "WordBoundary":
            words.append((chunk["offset"] / 1e7, chunk["duration"] / 1e7, chunk["text"]))
    return bytes(audio), words


def _synthesise_with_retry(text: str, attempts: int = 25) -> tuple[bytes, list]:
    """The service (or the network) sometimes fails; wait and try again (2, 4, 8, 15, 15 … s,
    about six minutes in all) before giving up."""
    import time
    for attempt in range(attempts):
        try:
            audio, words = asyncio.run(_synthesise(text))
            if audio and words:
                return audio, words
            problem: Exception = RuntimeError("no audio or word timings returned")
        except Exception as error:  # network / service errors
            problem = error
        if attempt == attempts - 1:
            raise RuntimeError(f"Speech synthesis failed for {text!r}: {problem}") from problem
        time.sleep(min(2 ** (attempt + 1), 15))
    raise AssertionError("unreachable")


def _cached(text: str, root: Path) -> tuple[Path, Path]:
    key = hashlib.sha1(f"{VOICE}|{RATE}|{text}".encode()).hexdigest()[:16]
    return _cache_dir(root) / f"{key}.mp3", _cache_dir(root) / f"{key}.json"


def prefetch(root: Path, workers: int = 3) -> int:
    """Synthesise every narration sentence that is not cached yet (a few at a time)."""
    from concurrent.futures import ThreadPoolExecutor, as_completed

    from script_data import SCENES
    todo = [t for s in SCENES for t in s["narration"] if not all(p.exists() for p in _cached(t, root))]
    print(f"{len(todo)} sentences to synthesise", flush=True)

    def fetch(text: str) -> str:
        mp3, meta = _cached(text, root)
        audio, words = _synthesise_with_retry(text)
        mp3.write_bytes(audio)
        meta.write_text(json.dumps({"text": text, "words": words}), encoding="utf-8")
        return text

    with ThreadPoolExecutor(workers) as pool:
        for done, future in enumerate(as_completed([pool.submit(fetch, t) for t in todo]), 1):
            print(f"{done}/{len(todo)}  {future.result()[:60]}", flush=True)
    return len(todo)


def sentence_clip(text: str, root: Path) -> tuple[np.ndarray, list[tuple[float, float, str]]]:
    """Decoded, trimmed audio of one sentence and its word timings (relative to the clip)."""
    mp3, meta = _cached(text, root)
    if not (mp3.exists() and meta.exists()):
        audio, words = _synthesise_with_retry(text)
        mp3.write_bytes(audio)
        meta.write_text(json.dumps({"text": text, "words": words}), encoding="utf-8")
    words = [tuple(w) for w in json.loads(meta.read_text(encoding="utf-8"))["words"]]
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(mp3), "-f", "s16le", "-ac", "1",
                          "-ar", str(SAMPLE_RATE), "-"], capture_output=True, check=True).stdout
    pcm = np.frombuffer(raw, dtype=np.int16)
    loud = np.nonzero(np.abs(pcm) > 400)[0]
    margin = int(0.04 * SAMPLE_RATE)
    start = max(int(loud[0]) - margin, 0) if loud.size else 0
    end = min(int(loud[-1]) + margin, len(pcm)) if loud.size else len(pcm)
    shift = start / SAMPLE_RATE
    words = [(max(o - shift, 0.0), d, w) for o, d, w in words]
    return pcm[start:end].copy(), words


def _word_char_positions(sentence: str, words: list[tuple[float, float, str]]) -> list[int]:
    """Character position of each spoken word in the sentence (sequential search)."""
    positions, cursor, lower = [], 0, sentence.lower()
    for _o, _d, word in words:
        index = lower.find(word.lower(), cursor)
        if index < 0:
            index = cursor
        positions.append(index)
        cursor = index + len(word)
    return positions


def build_scene(sentences: list[str], root: Path, lead: float = 0.0) -> SceneAudio:
    """Join the sentences of a scene. ``lead`` = silence before narration (chapter card)."""
    pieces = [np.zeros(int((lead + LEAD_IN) * SAMPLE_RATE), dtype=np.int16)]
    clock = lead + LEAD_IN
    scene = SceneAudio(samples=np.zeros(0, np.int16), duration=0.0)
    pending: list[tuple[float, float, str, list[tuple[float, float, str]]]] = []
    for i, sentence in enumerate(sentences):
        pcm, words = sentence_clip(sentence, root)
        length = len(pcm) / SAMPLE_RATE
        scene.sentence_starts.append(clock)
        scene.sentence_ends.append(clock + length)
        scene.word_times.append([(clock + o, w) for o, _d, w in words])
        pending.append((clock, clock + length, sentence, words))
        pieces.append(pcm)
        clock += length
        if i < len(sentences) - 1:
            pieces.append(np.zeros(int(SENTENCE_GAP * SAMPLE_RATE), dtype=np.int16))
            clock += SENTENCE_GAP
    pieces.append(np.zeros(int(TAIL * SAMPLE_RATE), dtype=np.int16))
    clock += TAIL
    scene.samples = np.concatenate(pieces)
    scene.duration = len(scene.samples) / SAMPLE_RATE
    # Captions: each chunk starts with its first spoken word.
    for index, (start, end, sentence, words) in enumerate(pending):
        positions = _word_char_positions(sentence, words)
        chunks = caption_chunks(sentence)
        chunk_starts, char = [], 0
        for chunk in chunks:
            first = " ".join(chunk).split()[0]
            at = sentence.find(first, char)
            char = at + 1
            word_index = next((k for k, p in enumerate(positions) if p >= at), len(words) - 1)
            chunk_starts.append(start + words[word_index][0] if words else start)
        chunk_starts[0] = start
        next_start = pending[index + 1][0] if index + 1 < len(pending) else clock - TAIL * 0.4
        for k, chunk in enumerate(chunks):
            c_start = chunk_starts[k]
            c_end = chunk_starts[k + 1] if k + 1 < len(chunks) else min(end + 0.6, next_start)
            scene.captions.append(Caption(c_start, min(max(c_end, c_start + 1.0), c_start + 6.0),
                                          chunk))
    return scene


def write_wav(path: Path, samples: np.ndarray) -> None:
    import wave
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(SAMPLE_RATE)
        out.writeframes(samples.tobytes())


if __name__ == "__main__":
    # python tools/video/voice.py  →  fetch every narration clip that is not cached yet
    prefetch(Path(__file__).resolve().parents[2] / "exports" / "video")

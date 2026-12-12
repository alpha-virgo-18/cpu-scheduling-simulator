"""Caption layout shared by the storyboard and the renderer: ≤ 2 lines × 42 characters."""
from __future__ import annotations

MAX_CHARS = 42
MAX_LINES = 2


def wrap_words(words: list[str], width: int = MAX_CHARS) -> list[str]:
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def caption_chunks(sentence: str) -> list[list[str]]:
    """Split one sentence into captions of at most two balanced lines.

    Long sentences are cut at a comma, colon or semicolon when one is near the middle, so
    captions break at natural pauses; otherwise at a word boundary.
    """
    words = sentence.split()
    lines = wrap_words(words)
    if len(lines) <= MAX_LINES:
        return [balance(lines)]
    # Fewest captions that fit; among those, prefer breaks after punctuation and captions of
    # similar length (no one-word leftovers such as "University.").
    n = len(words)
    total = len(sentence)
    best: list[tuple[float, int] | None] = [None] * (n + 1)
    best[0] = (0.0, -1)
    for end in range(1, n + 1):
        for start in range(end - 1, -1, -1):
            piece = words[start:end]
            if len(wrap_words(piece)) > MAX_LINES:
                break
            if best[start] is None:
                continue
            length = len(" ".join(piece))
            cost = best[start][0] + 1000.0
            if end < n and words[end - 1][-1] not in ",:;.":
                cost += 60.0
            cost += max(0, 30 - length) * 8.0  # short captions are hard to follow
            cost += abs(length - min(total / 2, 2 * MAX_CHARS)) * 0.5
            if best[end] is None or cost < best[end][0]:
                best[end] = (cost, start)
    cuts, end = [], n
    while end > 0:
        start = best[end][1]
        cuts.append((start, end))
        end = start
    return [balance(wrap_words(words[a:b])) for a, b in reversed(cuts)]


def balance(lines: list[str]) -> list[str]:
    """Re-split two lines so they are about equally long (easier to read)."""
    if len(lines) != 2:
        return lines
    words = " ".join(lines).split()
    best = lines
    best_diff = abs(len(lines[0]) - len(lines[1]))
    for cut in range(1, len(words)):
        a, b = " ".join(words[:cut]), " ".join(words[cut:])
        if len(a) <= MAX_CHARS and len(b) <= MAX_CHARS and abs(len(a) - len(b)) < best_diff:
            best, best_diff = [a, b], abs(len(a) - len(b))
    return best


# --------------------------------------------------------------------------- subtitle files

def _stamp(seconds: float, sep: str) -> str:
    ms = max(0, round(seconds * 1000))
    h, rest = divmod(ms, 3_600_000)
    m, rest = divmod(rest, 60_000)
    s, ms = divmod(rest, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def write_srt(captions, path) -> None:
    """``captions``: objects with ``start``, ``end`` (seconds) and ``lines``."""
    blocks = [f"{i}\n{_stamp(c.start, ',')} --> {_stamp(c.end, ',')}\n" + "\n".join(c.lines)
              for i, c in enumerate(captions, 1)]
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        out.write("\n\n".join(blocks) + "\n")


def write_vtt(captions, path) -> None:
    blocks = [f"{_stamp(c.start, '.')} --> {_stamp(c.end, '.')}\n" + "\n".join(c.lines)
              for c in captions]
    with open(path, "w", encoding="utf-8", newline="\n") as out:
        out.write("WEBVTT\n\n" + "\n\n".join(blocks) + "\n")

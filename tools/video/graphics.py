"""Motion graphics drawn in code (no stock footage): title, problem, architecture,
verification and conclusion. Each class paints one scene at scene time ``t``; beats are
tied to the narration's sentence and word timings so pictures appear as they are named.
"""
from __future__ import annotations

import random

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPainter, QPainterPath, QPen

from engine import (ACCENT, H, INK, MUTED, PROCESS_COLOURS, W, draw_logo, ease_in_out, ease_out,
                    font)

BORDER = QColor("#e1e5eb")
SOFT = QColor("#f3f6fa")
DANGER = QColor("#c62f30")
SUCCESS = QColor("#006c10")
HAND = "Segoe Print"
MONO = "Cascadia Mono"


# --------------------------------------------------------------------------- helpers

class Beats:
    """Narration timings of one scene: sentence starts and spoken-word times."""

    def __init__(self, audio):
        self.audio = audio
        self.missing: list[str] = []

    def s(self, k: int) -> float:
        return self.audio.sentence_starts[k]

    def end(self, k: int) -> float:
        return self.audio.sentence_ends[k]

    def word(self, k: int, word: str, nth: int = 1) -> float:
        seen, target = 0, word.lower()
        for time, spoken in self.audio.word_times[k]:
            token = spoken.strip(".,;:!?").lower()
            if token == target or token.startswith(target):
                seen += 1
                if seen == nth:
                    return time
        self.missing.append(f"{k}:{word}")
        return self.s(k) + 0.3

    @property
    def duration(self) -> float:
        return self.audio.duration


def appear(t: float, on: float, dur: float = 0.45) -> float:
    return ease_out((t - on) / dur)


def visible(t: float, on: float, off: float | None = None, fin: float = 0.45,
            fout: float = 0.35) -> float:
    a = appear(t, on, fin)
    if off is not None:
        a = min(a, 1 - ease_in_out((t - off) / fout))
    return max(0.0, a)


def text(p: QPainter, x: float, y: float, s: str, size: float, weight=QFont.Normal,
         colour: QColor = INK, align: str = "left", family: str = "Segoe UI",
         spacing: float = 0.0) -> float:
    """Draw ``s`` with its baseline at y; returns the advance width."""
    f = font(size, weight, family)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    p.setFont(f)
    p.setPen(colour)
    width = QFontMetricsF(f).horizontalAdvance(s)
    if align == "center":
        x -= width / 2
    elif align == "right":
        x -= width
    p.drawText(QPointF(x, y), s)
    return width


def box(p: QPainter, r: QRectF, fill: QColor = QColor("#ffffff"), border: QColor = BORDER,
        radius: float = 16, shadow: bool = True, border_width: float = 1.5) -> None:
    if shadow:
        for i, a in enumerate((16, 10, 5)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(20, 33, 61, a))
            p.drawRoundedRect(r.adjusted(-i - 1, -i + 3, i + 1, i + 7), radius + i, radius + i)
    p.setBrush(fill)
    p.setPen(QPen(border, border_width) if border is not None else Qt.NoPen)
    p.drawRoundedRect(r, radius, radius)


def chip(p: QPainter, r: QRectF, label: str, colour: str | QColor, size: float = 30) -> None:
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(colour))
    p.drawRoundedRect(r, r.height() / 2.6, r.height() / 2.6)
    f = font(size, QFont.DemiBold)
    p.setFont(f)
    p.setPen(QColor("#ffffff"))
    p.drawText(r, Qt.AlignCenter, label)


def pill(p: QPainter, centre: QPointF, label: str, size: float = 30, fill: QColor = ACCENT,
         ink: QColor = QColor("#ffffff"), pad: float = 26) -> QRectF:
    f = font(size, QFont.DemiBold)
    m = QFontMetricsF(f)
    w, h = m.horizontalAdvance(label) + 2 * pad, m.height() + 18
    r = QRectF(centre.x() - w / 2, centre.y() - h / 2, w, h)
    p.setPen(Qt.NoPen)
    p.setBrush(fill)
    p.drawRoundedRect(r, h / 2, h / 2)
    p.setFont(f)
    p.setPen(ink)
    p.drawText(r, Qt.AlignCenter, label)
    return r


def highlight(p: QPainter, r: QRectF, alpha: float, pad: float = 10) -> None:
    if alpha <= 0:
        return
    r = r.adjusted(-pad, -pad, pad, pad)
    glow = QColor(ACCENT)
    glow.setAlphaF(0.22 * alpha)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(glow, 9))
    p.drawRoundedRect(r, 18, 18)
    line = QColor(ACCENT)
    line.setAlphaF(alpha)
    p.setPen(QPen(line, 3))
    p.drawRoundedRect(r, 18, 18)


def lerp(a: QRectF, b: QRectF, k: float) -> QRectF:
    return QRectF(a.x() + (b.x() - a.x()) * k, a.y() + (b.y() - a.y()) * k,
                  a.width() + (b.width() - a.width()) * k, a.height() + (b.height() - a.height()) * k)


def moving_highlight(p: QPainter, t: float, stops: list[tuple[float, QRectF]],
                     until: float | None = None) -> None:
    """One highlight box that glides from target to target at the given times."""
    stops = [s for s in stops if s[1] is not None]
    if not stops or t < stops[0][0]:
        return
    alpha = appear(t, stops[0][0], 0.3)
    if until is not None:
        alpha = min(alpha, 1 - ease_out((t - until) / 0.3))
    current = stops[0][1]
    for t1, r1 in stops[1:]:
        if t < t1:
            break
        k = ease_in_out((t - t1) / 0.45)
        current = r1 if k >= 1 else lerp(current, r1, k)
    highlight(p, current, alpha)


def scene_fade(p: QPainter, t: float, beats: Beats, fade_in: bool = True) -> None:
    """Fade the whole picture in from white at the start and out to white at the end."""
    out_start = beats.duration - 0.45
    a = 0.0
    if fade_in and t < 0.3:
        a = 1 - t / 0.3
    if t > out_start:
        a = max(a, ease_in_out((t - out_start) / 0.45))
    if a > 0:
        p.fillRect(QRectF(0, 0, W, H), QColor(255, 255, 255, round(255 * a)))


def disclaimer(p: QPainter, alpha: float = 1.0, y: float = 64) -> None:
    p.save()
    p.setOpacity(alpha)
    text(p, W / 2, y, "Educational simulation · does not control the Windows scheduler", 22,
         colour=MUTED, align="center")
    p.restore()


# --------------------------------------------------------------------------- scene 0

class TitleCard:
    def __init__(self, beats: Beats, title: dict):
        self.b, self.info = beats, title

    def paint(self, p: QPainter, t: float) -> None:
        b = self.b
        k = appear(t, 0.05, 0.8)
        size = 170 * (0.92 + 0.08 * k)
        p.save()
        p.setOpacity(k)
        draw_logo(p, QRectF(W / 2 - size / 2, 150 + (170 - size) / 2, size, size))
        p.restore()
        a = appear(t, b.s(0) - 0.15, 0.5)
        p.save()
        p.setOpacity(a)
        text(p, W / 2, 452 + (1 - a) * 18, self.info["project"], 86, QFont.DemiBold,
             align="center")
        p.restore()
        bar = 150 * appear(t, b.s(0) + 0.1, 0.6)
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRoundedRect(QRectF(W / 2 - bar / 2, 486, bar, 8), 4, 4)
        for (value, size_, weight, colour, y, on) in (
                (self.info["subtitle"], 36, QFont.Normal, MUTED, 566, b.s(1)),
                (self.info["student"], 36, QFont.DemiBold, INK, 662, b.s(2)),
                (self.info["course"], 28, QFont.Normal, MUTED, 712, b.s(2) + 0.6)):
            a = appear(t, on - 0.1, 0.5)
            p.save()
            p.setOpacity(a)
            text(p, W / 2, y + (1 - a) * 14, value, size_, weight, colour, align="center")
            p.restore()
        disclaimer(p, appear(t, 0.4, 0.6))
        scene_fade(p, t, b, fade_in=False)


# --------------------------------------------------------------------------- scene 1

class Problem:
    def __init__(self, beats: Beats):
        self.b = beats
        rng = random.Random(7)
        self.jitter = [rng.uniform(-3, 3) for _ in range(200)]

    def paint(self, p: QPainter, t: float) -> None:
        b = self.b
        part_a_off = b.s(2) - 0.15
        if t < part_a_off + 0.5:
            self._queue(p, t, part_a_off)
        if t >= b.s(2) - 0.1:
            self._sketch(p, t)
        if t >= b.s(4) - 0.2:
            self._promise(p, t)
        scene_fade(p, t, b)

    def _queue(self, p: QPainter, t: float, off: float) -> None:
        b = self.b
        alpha = visible(t, 0.0, off, fin=0.3)
        p.save()
        p.setOpacity(alpha)
        a = appear(t, b.s(0) + 0.9)
        p.save()
        p.setOpacity(p.opacity() * a)
        text(p, W / 2, 210, "Which process runs next?", 54, QFont.DemiBold, align="center")
        p.restore()
        tray = QRectF(300, 350, 820, 130)
        box(p, tray, SOFT, BORDER, 22, shadow=False)
        text(p, tray.x() + 8, tray.y() - 18, "READY QUEUE", 22, QFont.DemiBold, MUTED, spacing=3)
        for i in range(4):
            on = b.s(0) + 0.15 + i * 0.28
            k = appear(t, on, 0.55)
            x = tray.right() - 40 - (i + 1) * 190 + 20
            x = x - (1 - k) * 420
            p.save()
            p.setOpacity(p.opacity() * k)
            chip(p, QRectF(x, tray.y() + 30, 160, 70), f"P{4 - i}", PROCESS_COLOURS[3 - i], 32)
            p.restore()
        cpu = QRectF(1300, 300, 300, 230)
        box(p, cpu, QColor("#ffffff"), INK, 26, border_width=4)
        for side in range(4):  # chip pins
            for j in range(5):
                p.setPen(QPen(INK, 6, Qt.SolidLine, Qt.RoundCap))
                if side == 0:
                    x = cpu.x() + 50 + j * 50
                    p.drawLine(QPointF(x, cpu.y() - 6), QPointF(x, cpu.y() - 26))
                elif side == 1:
                    x = cpu.x() + 50 + j * 50
                    p.drawLine(QPointF(x, cpu.bottom() + 6), QPointF(x, cpu.bottom() + 26))
        text(p, cpu.center().x(), cpu.center().y() + 26, "CPU", 72, QFont.Bold, INK, "center")
        a = appear(t, b.s(0) + 1.2)
        p.save()
        p.setOpacity(p.opacity() * a)
        p.setPen(QPen(ACCENT, 6, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(QPointF(1140, 415), QPointF(1268, 415))
        p.setBrush(ACCENT)
        p.setPen(Qt.NoPen)
        head = QPainterPath()
        head.moveTo(1284, 415)
        head.lineTo(1262, 401)
        head.lineTo(1262, 429)
        head.closeSubpath()
        p.drawPath(head)
        pill(p, QPointF(1205, 360), "?", 34)
        p.restore()
        for i, (word, label) in enumerate((("wait", "Waiting time"), ("respond", "Response time"),
                                          ("fairly", "Fairness"))):
            on = b.word(1, word) - 0.1
            k = appear(t, on, 0.5)
            p.save()
            p.setOpacity(p.opacity() * k)
            pill(p, QPointF(560 + i * 400, 660 + (1 - k) * 30), label, 32, QColor("#e9f1fc"),
                 QColor("#1b64be"))
            p.restore()
        p.restore()

    def _sketch(self, p: QPainter, t: float) -> None:
        b = self.b
        start = b.s(2) + 0.1
        off = b.s(4) - 0.3
        alpha = visible(t, start - 0.2, off, fin=0.3)
        if alpha <= 0:
            return
        p.save()
        p.setOpacity(alpha)
        paper = QRectF(330, 150, 1260, 560)
        box(p, paper, QColor("#fffdf6"), QColor("#e8e2cf"), 14)
        pencil = QColor("#3b3b3b")
        rows = [("P1", [(0, 5), (12, 3)]), ("P2", [(5, 3)]), ("P3", [(8, 4), (15, 6)]),
                ("P4", [(21, 6)])]
        unit = 38
        x0, y0 = paper.x() + 170, paper.y() + 90
        draw_k = ease_in_out((t - start) / 2.6)
        p.setPen(QPen(pencil, 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        j = iter(self.jitter)
        # time axis
        axis_y = y0 + 4 * 90 + 10
        p.drawLine(QPointF(x0, axis_y), QPointF(x0 + 27 * unit * draw_k, axis_y + next(j) * 0.3))
        for tick in range(0, 28, 3):
            if tick / 27 <= draw_k:
                text(p, x0 + tick * unit - 8, axis_y + 40, str(tick), 22, family=HAND,
                     colour=pencil)
        for r, (name, blocks) in enumerate(rows):
            y = y0 + r * 90
            if draw_k > r * 0.15:
                text(p, paper.x() + 70, y + 46, name, 30, family=HAND, colour=pencil)
            for start_u, length in blocks:
                progress = (draw_k * 27 - start_u) / length
                if progress <= 0:
                    continue
                progress = min(progress, 1)
                bx = x0 + start_u * unit
                w = length * unit * progress
                path = QPainterPath()
                path.moveTo(bx + next(j), y + 10 + next(j))
                path.lineTo(bx + w + next(j), y + 10 + next(j))
                path.lineTo(bx + w + next(j), y + 62 + next(j))
                path.lineTo(bx + next(j), y + 62 + next(j))
                path.closeSubpath()
                p.drawPath(path)
                for h in range(int(w // 14)):  # pencil hatching
                    hx = bx + 8 + h * 14
                    p.drawLine(QPointF(hx, y + 56), QPointF(hx + 10, y + 16))
        for i, (word, label) in enumerate((("slow", "slow"), ("error", "error-prone"),
                                          ("hard", "hard to compare"))):
            on = b.word(3, word) - 0.05
            k = appear(t, on, 0.35)
            if k <= 0:
                continue
            p.save()
            centre = QPointF(paper.x() + 300 + i * 360, paper.y() + 250 + (i % 2) * 120)
            p.translate(centre)
            p.rotate(-6 + i * 5)
            p.scale(0.7 + 0.3 * k, 0.7 + 0.3 * k)
            p.setOpacity(p.opacity() * k)
            pill(p, QPointF(0, 0), f"✗  {label}", 34, DANGER)
            p.restore()
        p.restore()

    def _promise(self, p: QPainter, t: float) -> None:
        b = self.b
        a = appear(t, b.s(4), 0.6)
        p.save()
        p.setOpacity(a)
        draw_logo(p, QRectF(W / 2 - 75, 190, 150, 150))
        text(p, W / 2, 440, "CPU Scheduling Simulator", 60, QFont.DemiBold, align="center")
        p.restore()
        for i, word in enumerate(("visible", "measurable", "verifiable")):
            k = appear(t, b.word(4, word) - 0.08, 0.4)
            p.save()
            p.setOpacity(k)
            pill(p, QPointF(560 + i * 400, 580 + (1 - k) * 24), word, 36)
            p.restore()


# --------------------------------------------------------------------------- scene 2

class Architecture:
    def __init__(self, beats: Beats):
        self.b = beats
        self.gui = QRectF(360, 150, 1200, 120)
        self.core = QRectF(360, 360, 760, 170)
        self.vis = QRectF(1160, 360, 400, 170)
        self.db = QRectF(360, 610, 1200, 110)
        self.api = QRectF(560, 300, 300, 46)

    def _layer(self, p: QPainter, r: QRectF, title: str, sub: str, alpha: float,
               fill: QColor = QColor("#ffffff")) -> None:
        if alpha <= 0:
            return
        p.save()
        p.setOpacity(alpha)
        r = r.translated(0, (1 - alpha) * 20)
        box(p, r, fill, BORDER, 18)
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRoundedRect(QRectF(r.x(), r.y() + 18, 7, r.height() - 36), 3, 3)
        text(p, r.x() + 34, r.y() + 52, title, 36, QFont.DemiBold)
        text(p, r.x() + 34, r.y() + 92, sub, 25, colour=MUTED)
        p.restore()

    def paint(self, p: QPainter, t: float) -> None:
        b = self.b
        on_gui = b.word(0, "PySide6") - 0.2
        on_core = b.s(1)
        on_api = b.s(3)
        on_vis = b.s(4)
        on_db = b.word(4, "database") - 0.2
        for i, (word, label) in enumerate((("PySide6", "PySide6"), ("Matplotlib", "Matplotlib"),
                                          ("SQLite", "SQLite"))):
            k = appear(t, b.word(0, word) - 0.1, 0.4)
            p.save()
            p.setOpacity(k)
            pill(p, QPointF(W / 2 - 330 + i * 330, 82), label, 26, QColor("#e9f1fc"),
                 QColor("#1b64be"))
            p.restore()
        self._layer(p, self.gui, "gui/  ·  user interface (PySide6)",
                    "pages, playback, dialogs: shows results, never computes them",
                    appear(t, on_gui))
        self._layer(p, self.core, "core/  +  algorithms/",
                    "pure Python: seven algorithms, metrics, validation", appear(t, on_core))
        k = appear(t, b.word(1, "no", 1) - 0.1, 0.4)
        if k > 0:
            p.save()
            p.setOpacity(k)
            pill(p, QPointF(self.core.x() + 230, self.core.bottom() - 34),
                 "no user-interface code", 22, QColor("#fdecec"), DANGER, pad=18)
            p.restore()
        k = appear(t, b.s(2), 0.4)
        if k > 0:
            p.save()
            p.setOpacity(k)
            pill(p, QPointF(self.gui.right() - 250, self.gui.bottom() - 2),
                 "✗  never computes a schedule", 22, QColor("#fdecec"), DANGER, pad=18)
            p.restore()
        k = appear(t, on_api, 0.5)
        if k > 0:
            p.save()
            p.setOpacity(k)
            p.setPen(QPen(ACCENT, 5, Qt.SolidLine, Qt.RoundCap))
            x = self.api.center().x()
            p.drawLine(QPointF(x, self.gui.bottom() + 4), QPointF(x, self.api.y() - 4))
            box(p, self.api, QColor("#257de0"), None, 23, shadow=False)
            f = font(25, QFont.DemiBold, MONO)
            p.setFont(f)
            p.setPen(QColor("#ffffff"))
            p.drawText(self.api, Qt.AlignCenter, "run_algorithm()")
            p.restore()
        k = appear(t, b.word(3, "identical") - 0.1, 0.4)
        if k > 0:
            p.save()
            p.setOpacity(k)
            text(p, self.api.right() + 24, self.api.center().y() + 9,
                 "same processes + same settings for every algorithm", 23, colour=MUTED)
            p.restore()
        self._layer(p, self.vis, "visualization/", "Matplotlib drawing code", appear(t, on_vis))
        for i, (word, label) in enumerate((("app", "charts in the app"), ("PDF", "PDF reports"))):
            k = appear(t, b.word(4, word) - 0.1, 0.4)
            if k > 0:
                p.save()
                p.setOpacity(k)
                pill(p, QPointF(self.vis.x() + 110 + i * 200, self.vis.bottom() + 36), label, 21,
                     QColor("#e9f1fc"), QColor("#1b64be"), pad=14)
                p.restore()
        self._layer(p, self.db, "database/  →  SQLite",
                    "the only layer that talks to SQLite: history and accounts", appear(t, on_db))
        stops = [(on_gui, self.gui), (on_core, self.core), (b.s(2), self.gui),
                 (on_api, self.api.adjusted(-6, -6, 6, 6)), (on_vis, self.vis), (on_db, self.db)]
        moving_highlight(p, t, stops, until=b.duration - 0.6)
        scene_fade(p, t, b)


# --------------------------------------------------------------------------- scene 14

class Verification:
    def __init__(self, beats: Beats, terminal: list[str], facts: dict):
        self.b, self.lines, self.facts = beats, terminal, facts

    def paint(self, p: QPainter, t: float) -> None:
        b = self.b
        start = 1.5  # after the chapter card
        cards = [("tests", self.facts["tests"], "automated tests pass", b.s(3)),
                 ("workloads", self.facts["workloads"], "random workloads cross-checked", b.s(2)),
                 ("qa", self.facts["qa"], f"QA checks in {self.facts['scenarios']} scenarios",
                  b.s(4)),
                 ("defects", self.facts["defects"], "defects fixed, each with a test", b.s(5))]
        for i, (_key, value, caption, on) in enumerate(cards):
            r = QRectF(150 + i * 410, 110, 380, 190)
            a = appear(t, start + 0.15 * i, 0.5)
            p.save()
            p.setOpacity(a)
            box(p, r, QColor("#ffffff"), BORDER, 18)
            k = ease_out((t - on) / 1.0)
            shown = self._count(value, k) if t >= on else "—"
            text(p, r.x() + 30, r.y() + 98, shown, 64, QFont.DemiBold,
                 ACCENT if t >= on else MUTED)
            text(p, r.x() + 30, r.y() + 148, caption, 24, colour=MUTED)
            p.restore()
            if t >= on:
                highlight(p, r, visible(t, on, on + 2.6), pad=6)
        self._terminal(p, t)

    @staticmethod
    def _count(value: str, k: float) -> str:
        if "/" in value:
            left, right = value.split("/")
            return f"{round(int(left) * k)} / {right.strip()}"
        number = int(value.replace(",", ""))
        shown = round(number * k)
        return f"{shown:,}" if "," in value else str(shown)

    def _terminal(self, p: QPainter, t: float) -> None:
        b = self.b
        on = b.s(1) - 0.1
        a = appear(t, on, 0.5)
        if a <= 0:
            return
        r = QRectF(150, 350, 1620, 440)
        p.save()
        p.setOpacity(a)
        box(p, r, QColor("#0f1726"), None, 16)
        for i, c in enumerate(("#ff5f57", "#febc2e", "#28c840")):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(r.x() + 30 + i * 26, r.y() + 28), 8, 8)
        text(p, r.x() + 120, r.y() + 36, self.lines[0], 21, colour=QColor("#9aa7bd"), family=MONO)
        body = self.lines[1:]
        typing_end = b.end(2)
        k = ease_in_out((t - on - 0.3) / max(typing_end - on - 0.3, 1.0))
        count = round(len(body) * k)
        visible_lines = body[max(0, count - 13):count]
        f = font(21, QFont.Normal, MONO)
        p.setFont(f)
        y = r.y() + 88
        for line in visible_lines:
            colour = QColor("#e6edf7")
            if line.rstrip().endswith("PASSED") or " passed" in line:
                colour = QColor("#5fd38d")
            if "failed" in line or "FAILED" in line or "error" in line.lower():
                colour = QColor("#ff7b72")
            p.setPen(colour)
            p.drawText(QPointF(r.x() + 34, y), line[:118])
            y += 26
        p.restore()


# --------------------------------------------------------------------------- scene 15

class Conclusion:
    def __init__(self, beats: Beats, title: dict):
        self.b, self.info = beats, title

    def paint(self, p: QPainter, t: float) -> None:
        b = self.b
        part1_off = b.s(2) - 0.2
        if t < part1_off + 0.5:
            self._lessons(p, t, part1_off)
        part2_off = b.s(4) - 0.2
        if b.s(2) - 0.3 <= t < part2_off + 0.5:
            self._future(p, t, part2_off)
        if t >= b.s(4) - 0.3:
            self._end_card(p, t)
        if t > b.duration - 0.8:
            p.fillRect(QRectF(0, 0, W, H),
                       QColor(255, 255, 255, round(255 * ease_in_out((t - b.duration + 0.8) / 0.8))))

    def _lessons(self, p: QPainter, t: float, off: float) -> None:
        b = self.b
        p.save()
        p.setOpacity(visible(t, 1.5, off, fin=0.3))
        k = appear(t, b.s(0) - 0.2, 0.5)
        p.save()
        p.setOpacity(p.opacity() * k)
        text(p, W / 2, 92, "IN SUMMARY", 24, QFont.DemiBold, ACCENT, "center", spacing=4)
        text(p, W / 2, 152 + (1 - k) * 16, "Scheduling theory that students can…", 46,
             QFont.DemiBold, align="center")
        p.restore()
        for i, word in enumerate(("see", "replay", "measure")):
            k = appear(t, b.word(0, word) - 0.1, 0.4)
            p.save()
            p.setOpacity(p.opacity() * k)
            pill(p, QPointF(560 + i * 400, 246 + (1 - k) * 20), f"{word.capitalize()} it", 40)
            p.restore()
        goals = [("efficiency", "Efficiency", QPointF(W / 2, 400)),
                 ("responsiveness", "Responsiveness", QPointF(W / 2 - 330, 620)),
                 ("fairness", "Fairness", QPointF(W / 2 + 330, 620))]
        times = [b.word(1, w) - 0.1 for w, _l, _c in goals]
        k_lines = appear(t, times[2] + 0.2, 0.5)
        if k_lines > 0:
            p.save()
            p.setOpacity(p.opacity() * k_lines)
            p.setPen(QPen(QColor("#b8c4d6"), 3, Qt.DashLine))
            for a_, c_ in ((0, 1), (1, 2), (2, 0)):
                p.drawLine(goals[a_][2], goals[c_][2])
            pill(p, QPointF(W / 2, 560), "competing goals", 24, QColor("#ffffff"), MUTED, pad=16)
            p.restore()
        for (word, label, c), on in zip(goals, times):
            k = appear(t, on, 0.4)
            p.save()
            p.setOpacity(p.opacity() * k)
            pill(p, c, label, 34, QColor("#e9f1fc"), QColor("#1b64be"))
            p.restore()
        k = appear(t, b.word(1, "depends") - 0.2, 0.5)
        p.save()
        p.setOpacity(p.opacity() * k)
        text(p, W / 2, 760, "The right algorithm depends on what the system needs.", 34,
             QFont.DemiBold, align="center")
        p.restore()
        p.restore()

    def _future(self, p: QPainter, t: float, off: float) -> None:
        b = self.b
        p.save()
        p.setOpacity(visible(t, b.s(2) - 0.2, off, fin=0.35))
        left, right = QRectF(240, 150, 680, 360), QRectF(1000, 150, 680, 360)
        box(p, left, QColor("#ffffff"), BORDER, 18)
        box(p, right, QColor("#ffffff"), BORDER, 18)
        text(p, left.x() + 40, left.y() + 70, "Limitations", 40, QFont.DemiBold)
        text(p, right.x() + 40, right.y() + 70, "Future work", 40, QFont.DemiBold, ACCENT)
        items_l = [("single", "One CPU only"), ("without", "No input / output phases")]
        items_r = [("add", "I/O bursts"), ("multiple", "Multiple processors"),
                   ("prediction", "Burst-time prediction")]
        for col, items, x in ((0, items_l, left.x() + 40), (1, items_r, right.x() + 40)):
            for i, (word, label) in enumerate(items):
                k = appear(t, b.word(2, word) - 0.1, 0.4)
                p.save()
                p.setOpacity(p.opacity() * k)
                mark = "–" if col == 0 else "+"
                text(p, x + (1 - k) * 20, left.y() + 150 + i * 70, f"{mark}  {label}", 32)
                p.restore()
        k = appear(t, b.s(3) - 0.1, 0.5)
        if k > 0:
            p.save()
            p.setOpacity(p.opacity() * k)
            banner = QRectF(240, 580, 1440, 130)
            box(p, banner, QColor("#fff7e6"), QColor("#f2c879"), 18)
            text(p, W / 2, banner.y() + 60, "Educational simulation", 36, QFont.DemiBold,
                 QColor("#8a5a00"), "center")
            text(p, W / 2, banner.y() + 104, "It does not control the real Windows scheduler.",
                 30, colour=QColor("#8a5a00"), align="center")
            p.restore()
        p.restore()

    def _end_card(self, p: QPainter, t: float) -> None:
        b = self.b
        a = appear(t, b.s(4) - 0.3, 0.6)
        p.save()
        p.setOpacity(a)
        draw_logo(p, QRectF(W / 2 - 80, 120, 160, 160))
        text(p, W / 2, 380, self.info["project"], 72, QFont.DemiBold, align="center")
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRoundedRect(QRectF(W / 2 - 75, 410, 150, 8), 4, 4)
        text(p, W / 2, 500, self.info["student"], 36, QFont.DemiBold, align="center")
        text(p, W / 2, 552, self.info["course"], 28, colour=MUTED, align="center")
        k = appear(t, b.s(4) + 0.2, 0.5)
        p.setOpacity(a * k)
        text(p, W / 2, 680, "Thank you for watching", 44, QFont.DemiBold, ACCENT, "center")
        p.restore()
        disclaimer(p, a, y=790)

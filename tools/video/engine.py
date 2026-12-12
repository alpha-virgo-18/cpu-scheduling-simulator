"""Recording engine for the demo video.

The real application runs in this process with its window kept off the desktop
(``WA_DontShowOnScreen``). Every output frame is composed from a grab of that window:

* a camera (zoom/pan, at most 1.6×) over the 1440×810 window,
* a vector cursor that glides with ease-in-out and leaves a ripple when it clicks,
* highlight boxes (rounded, 3 px accent) that follow the widgets they mark,
* the app's own hover text drawn as its tooltip (Qt tooltips are separate windows),
* chapter cards, lower-thirds and burned-in captions.

Frames go straight to ffmpeg (libx264). The scene scripts in ``scenes.py`` are written as
a sequence of actions; ``d.at(k)`` waits until sentence k of the narration starts, so the
picture follows the voice. In *fast* mode nothing is drawn: the same script only brings
the app into the state a later scene starts from.
"""
from __future__ import annotations

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen,
                           QPixmap, QPolygonF)
from PySide6.QtWidgets import QAbstractButton, QApplication, QScrollArea, QWidget

W, H, FPS = 1920, 1080, 30
WINDOW_SIZE = (1440, 810)  # logical size of the app window (16:9, like the output)
ACCENT = QColor("#257de0")
INK = QColor("#14213d")
MUTED = QColor("#5b6478")
MAX_ZOOM = 1.6
UI_FONT = "Segoe UI"
# The app's light-theme process colours (visualization/chart_theme.py, CATEGORICAL_LIGHT).
PROCESS_COLOURS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2",
                   "#ec4647"]


class StopScene(Exception):
    """Raised by ``at()`` when a shortened (test) scene reaches its last sentence."""


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def ease_in_out(p: float) -> float:
    p = clamp(p, 0.0, 1.0)
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_out(p: float) -> float:
    p = clamp(p, 0.0, 1.0)
    return 1 - (1 - p) ** 3


def font(px: float, weight: QFont.Weight = QFont.Normal, family: str = UI_FONT) -> QFont:
    f = QFont(family)
    f.setPixelSize(max(1, round(px)))
    f.setWeight(weight)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def lerp_rect(a: QRectF, b: QRectF, p: float) -> QRectF:
    return QRectF(a.x() + (b.x() - a.x()) * p, a.y() + (b.y() - a.y()) * p,
                  a.width() + (b.width() - a.width()) * p,
                  a.height() + (b.height() - a.height()) * p)


# --------------------------------------------------------------------------- output

class FrameWriter:
    """Pipes BGRA frames to ffmpeg → H.264 (yuv420p, BT.709), video only."""

    def __init__(self, ffmpeg: str, path: Path, crf: int = 18, preset: str = "medium"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.log = self.path.with_suffix(".ffmpeg.log")
        self._log = open(self.log, "wb")
        self.frames = 0
        self.proc = subprocess.Popen(
            [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra",
             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
             "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                    "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
             "-c:v", "libx264", "-preset", preset, "-crf", str(crf), "-profile:v", "high",
             "-g", str(FPS * 2), "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", "-color_range", "tv", "-movflags", "+faststart",
             str(self.path)],
            stdin=subprocess.PIPE, stderr=self._log)

    def write(self, image: QImage) -> None:
        self.proc.stdin.write(image.constBits())
        self.frames += 1

    def close(self) -> None:
        self.proc.stdin.close()
        code = self.proc.wait()
        self._log.close()
        if code != 0:
            raise RuntimeError(f"ffmpeg failed ({code}); see {self.log}")
        self.log.unlink(missing_ok=True)


# --------------------------------------------------------------------------- overlay state

@dataclass
class Highlight:
    target: object
    t_on: float
    pad: float = 6.0
    clip: QWidget | None = None
    t_off: float | None = None
    prev: QRectF | None = None  # where the box was before move_highlight()
    t_move: float = -1.0


@dataclass
class Tween:
    t0: float
    duration: float
    apply: Callable[[float], None]
    easing: Callable[[float], float] = ease_in_out

    def step(self, t: float) -> bool:
        p = 1.0 if self.duration <= 0 else (t - self.t0) / self.duration
        self.apply(self.easing(clamp(p, 0.0, 1.0)))
        return p >= 1.0


@dataclass
class Card:
    kind: str  # "chapter" | "lower"
    overline: str
    title: str
    t_on: float
    t_off: float


@dataclass
class Popup:
    """A drop-down list or menu drawn like the app's own (Qt shows popups as separate
    windows, which a window grab cannot capture)."""
    items: list[str]
    rect: QRectF  # window coordinates
    current: int
    t_on: float
    t_off: float | None = None
    item_height: float = 30.0

    def item_rect(self, index: int) -> QRectF:
        return QRectF(self.rect.x() + 4, self.rect.y() + 4 + index * self.item_height,
                      self.rect.width() - 8, self.item_height)


@dataclass
class Picture:
    image: QImage
    rect: QRectF  # output coordinates
    t_on: float
    t_off: float | None = None
    caption: str = ""


class Director:
    """Runs a scene script against the live app and writes the frames."""

    def __init__(self, app: QApplication, window: QWidget, palette, *, render: bool = True):
        self.app, self.window, self.palette = app, window, palette
        self.render = render
        self.writer: FrameWriter | None = None
        self.audio = None
        self.max_sentence: int | None = None
        self.frame = 0
        self.cam = QRectF(0, 0, *WINDOW_SIZE)
        self.cursor = QPointF(1180, 690)
        self.cursor_visible = True
        self.highlights: list[Highlight] = []
        self.tweens: list[Tween] = []
        self.ripples: list[tuple[QPointF, float]] = []
        self.pressed_until = -1.0
        self.tip: tuple[str, float, float | None] | None = None  # text, t_on, t_off
        self.cards: list[Card] = []
        self.popups: list[Popup] = []
        self.pictures: list[Picture] = []
        self.dialog_plans: list[Callable[[object], None]] = []  # answers for in-app dialogs
        self.painter_scene: Callable[[QPainter, float], None] | None = None  # full-frame graphics
        self.notes: list[str] = []
        self._pix: QPixmap | None = None
        self._base: QImage | None = None
        self._base_key = None
        self._dirty_until = 0.0
        self._hovered: QWidget | None = None
        self._caption_font = font(38, QFont.DemiBold)
        self._tip_font = QFont(UI_FONT)
        self._tip_font.setPointSizeF(10)

    # ------------------------------------------------------------------ scene control
    @property
    def t(self) -> float:
        return self.frame / FPS

    def begin_scene(self, writer: FrameWriter | None, audio, max_sentence: int | None = None) -> None:
        self.writer, self.audio, self.max_sentence = writer, audio, max_sentence
        self.frame = 0
        self.highlights.clear()
        self.cards.clear()
        self.popups.clear()
        self.pictures.clear()
        self.ripples.clear()
        self.tip = None
        self._dirty_until = 0.5
        self._pix = None

    def end_scene(self, minimum: float) -> int:
        """Hold until ``minimum`` seconds (the narration's length); return the frame count."""
        self.until(minimum)
        if self.render and self.t > minimum + 1 / FPS:
            self.notes.append(f"picture ran {self.t - minimum:.2f} s past the narration")
        frames = self.frame
        if self.writer is not None:
            self.writer.close()
        self.writer = None
        return frames

    def until(self, t: float) -> None:
        """Advance (rendering frames) to scene time ``t``."""
        if not self.render:
            self.frame = max(self.frame, math.ceil(t * FPS - 1e-6))
            self._finish_tweens()
            return
        while self.frame < math.ceil(t * FPS - 1e-6):
            self._render_frame()

    def wait(self, seconds: float) -> None:
        self.until(self.t + seconds)

    def at(self, sentence: int, offset: float = 0.0) -> None:
        """Wait until narration sentence ``sentence`` starts (+ offset seconds)."""
        if self.max_sentence is not None and sentence > self.max_sentence:
            raise StopScene
        if not self.render or self.audio is None:
            self.process()
            return
        starts = self.audio.sentence_starts
        # at(len(sentences)) = once the last sentence has been spoken
        target = (starts[sentence] if sentence < len(starts) else self.audio.sentence_ends[-1]) \
            + offset
        if self.t > target + 0.3:
            self.notes.append(f"cue for sentence {sentence} (+{offset:.2f}s) was "
                              f"{self.t - target:.2f} s late")
        self.until(target)

    def at_word(self, sentence: int, word: str, offset: float = 0.0, nth: int = 1) -> None:
        """Wait until ``word`` (its ``nth`` occurrence) is spoken in ``sentence``."""
        if self.max_sentence is not None and sentence > self.max_sentence:
            raise StopScene
        if not self.render or self.audio is None:
            self.process()
            return
        seen = 0
        for time, spoken in self.audio.word_times[sentence]:
            if spoken.strip(".,;:!?").lower() == word.lower():
                seen += 1
                if seen == nth:
                    self.until(time + offset)
                    return
        raise KeyError(f"word {word!r} not spoken in sentence {sentence}")

    def narration_over(self, margin: float = 0.0) -> bool:
        """True in a shortened scene once its (last) narration has ended."""
        return (self.render and self.max_sentence is not None and self.audio is not None
                and self.t >= self.audio.duration - margin)

    def process(self) -> None:
        for _ in range(3):
            self.app.processEvents()

    def touch(self, seconds: float = 0.35) -> None:
        """The app changed: grab it again for the next ``seconds``."""
        self._dirty_until = max(self._dirty_until, self.t + seconds)

    # ------------------------------------------------------------------ geometry
    def rect_of(self, target) -> QRectF:
        """Window (logical) rectangle of a widget, a QRectF or a callable returning one."""
        if isinstance(target, QWidget):
            top_left = target.mapTo(self.window, QPoint(0, 0))
            return QRectF(top_left.x(), top_left.y(), target.width(), target.height())
        if callable(target):
            return QRectF(target())
        return QRectF(target)

    def visible_clip(self, widget: QWidget | None) -> QRectF:
        """Part of the window in which ``widget`` can be seen (inside its scroll areas)."""
        clip = QRectF(0, 0, *WINDOW_SIZE)
        node = widget.parentWidget() if widget is not None else None
        while node is not None and node is not self.window:
            if isinstance(node, QScrollArea):
                clip = clip.intersected(self.rect_of(node.viewport()))
            node = node.parentWidget()
        return clip

    def point_of(self, target, anchor: tuple[float, float] = (0.5, 0.5)) -> QPointF:
        if isinstance(target, QPointF):
            return QPointF(target)
        r = self.rect_of(target)
        return QPointF(r.x() + r.width() * anchor[0], r.y() + r.height() * anchor[1])

    def to_out(self, p: QPointF) -> QPointF:
        s = W / self.cam.width()
        return QPointF((p.x() - self.cam.x()) * s, (p.y() - self.cam.y()) * s)

    def rect_to_out(self, r: QRectF) -> QRectF:
        a = self.to_out(r.topLeft())
        s = W / self.cam.width()
        return QRectF(a.x(), a.y(), r.width() * s, r.height() * s)

    # ------------------------------------------------------------------ actions
    def _tween(self, duration: float, apply: Callable[[float], None], block: bool,
               easing: Callable[[float], float] = ease_in_out) -> None:
        tween = Tween(self.t, duration, apply, easing)
        if not self.render:
            tween.apply(1.0)
            return
        self.tweens.append(tween)
        if block:
            self.until(self.t + duration)

    def _finish_tweens(self) -> None:
        for tween in self.tweens:
            tween.apply(1.0)
        self.tweens.clear()

    def move(self, target, anchor: tuple[float, float] = (0.5, 0.5),
             duration: float | None = None, block: bool = True) -> None:
        """Glide the cursor to ``target`` (300–700 ms, ease-in-out, slight arc)."""
        self.process()
        end = self.point_of(target, anchor)
        start = QPointF(self.cursor)
        dx, dy = end.x() - start.x(), end.y() - start.y()
        distance = math.hypot(dx, dy) * W / self.cam.width()
        if distance < 1:
            return
        if duration is None:
            duration = clamp(0.30 + distance / 2600, 0.30, 0.70)
        bend = 0.10 * (1 if dx >= 0 else -1)
        ctrl = QPointF(start.x() + dx / 2 - dy * bend, start.y() + dy / 2 + dx * bend)

        def apply(p: float) -> None:
            q = 1 - p
            self.cursor = QPointF(q * q * start.x() + 2 * q * p * ctrl.x() + p * p * end.x(),
                                  q * q * start.y() + 2 * q * p * ctrl.y() + p * p * end.y())
        self._tween(duration, apply, block)

    def click(self, target, action: Callable[[], object] | None = None,
              anchor: tuple[float, float] = (0.5, 0.5), move: bool = True) -> object:
        """Move to ``target`` and click it: ripple, pressed look, then the real action."""
        if move:
            self.move(target, anchor)
        widget = target if isinstance(target, QWidget) else None
        self.ripples.append((QPointF(self.cursor), self.t))
        self.pressed_until = self.t + 0.14
        if isinstance(widget, QAbstractButton) and self.render:
            widget.setDown(True)
            self.touch()
            self.wait(0.12)
            widget.setDown(False)
        result = action() if action is not None else self._activate(widget)
        self.process()
        self.touch(0.5)
        self.wait(0.12)
        return result

    def _activate(self, widget: QWidget | None) -> object:
        if widget is None:
            raise ValueError("click() on a non-widget target needs an action")
        if not widget.isEnabled():
            raise RuntimeError(f"cannot click a disabled widget: {widget!r}")
        if isinstance(widget, QAbstractButton):
            return widget.click()
        if hasattr(widget, "clicked"):
            return widget.clicked.emit()
        from PySide6.QtTest import QTest
        return QTest.mouseClick(widget, Qt.LeftButton)

    def type_text(self, field, text: str, cps: float = 16.0) -> None:
        """Type into a QLineEdit character by character."""
        field.setFocus()
        field.clear()
        for ch in text:
            field.insert(ch)
            self.touch(0.1)
            self.wait(1 / cps)
        self.process()

    def scroll_to(self, widget: QWidget, where: str = "top", margin: int = 16,
                  duration: float | None = None, block: bool = True) -> None:
        """Smoothly scroll the page that contains ``widget``."""
        self.process()
        area = self.page_scroll(widget)
        if area is None:
            return
        bar, content = area.verticalScrollBar(), area.widget()
        y = widget.mapTo(content, QPoint(0, 0)).y()
        view = area.viewport().height()
        value = {"top": y - margin, "center": y + widget.height() / 2 - view / 2,
                 "bottom": y + widget.height() + margin - view}[where]
        self.scroll_value(area, value, duration, block)

    def scroll_value(self, area: QScrollArea, value: float, duration: float | None = None,
                     block: bool = True) -> None:
        bar = area.verticalScrollBar()
        value = int(clamp(round(value), bar.minimum(), bar.maximum()))
        start = bar.value()
        if value == start:
            return
        if duration is None:
            duration = clamp(0.45 + abs(value - start) / 1400, 0.45, 1.0)

        def apply(p: float) -> None:
            bar.setValue(round(start + (value - start) * p))
            self.touch(0.15)
        self._tween(duration, apply, block)

    def page_scroll(self, widget: QWidget) -> QScrollArea | None:
        """The outermost scroll area around ``widget`` (the page's own)."""
        found, node = None, widget.parentWidget()
        while node is not None and node is not self.window:
            if isinstance(node, QScrollArea):
                found = node
            node = node.parentWidget()
        return found

    def zoom(self, target, factor: float = 1.4, duration: float = 0.7, block: bool = True,
             anchor: tuple[float, float] = (0.5, 0.5)) -> None:
        """Camera zoom (≤ 1.6×) centred on ``target``."""
        factor = clamp(factor, 1.0, MAX_ZOOM)
        width, height = WINDOW_SIZE[0] / factor, WINDOW_SIZE[1] / factor
        centre = self.point_of(target, anchor)
        x = clamp(centre.x() - width / 2, 0, WINDOW_SIZE[0] - width)
        y = clamp(centre.y() - height / 2, 0, WINDOW_SIZE[1] - height)
        self._camera_to(QRectF(x, y, width, height), duration, block)

    def unzoom(self, duration: float = 0.6, block: bool = True) -> None:
        self._camera_to(QRectF(0, 0, *WINDOW_SIZE), duration, block)

    def _camera_to(self, rect: QRectF, duration: float, block: bool) -> None:
        start = QRectF(self.cam)

        def apply(p: float) -> None:
            self.cam = lerp_rect(start, rect, p)
        self._tween(duration, apply, block)

    def highlight(self, target, pad: float = 6.0, clip: QWidget | None = None) -> Highlight:
        if clip is None and isinstance(target, QWidget):
            clip = target
        item = Highlight(target, self.t, pad, clip)
        self.highlights.append(item)
        return item

    def move_highlight(self, item: Highlight, target, clip: QWidget | None = None,
                       pad: float | None = None) -> Highlight:
        """Glide an existing highlight box to a new target."""
        item.prev = self._highlight_rect(item)
        item.target = target
        item.clip = clip if clip is not None else (target if isinstance(target, QWidget) else None)
        if pad is not None:
            item.pad = pad
        item.t_move = self.t
        return item

    def set_spin(self, spin, value: int) -> None:
        """Click a spin box and enter a value (shown like typing a number)."""
        self.click(spin, action=lambda: spin.lineEdit().selectAll())
        self.wait(0.15)
        spin.setValue(value)
        self.process()
        self.touch(0.4)
        self.wait(0.25)

    def unhighlight(self, item: Highlight | None = None) -> None:
        for h in ([item] if item is not None else self.highlights):
            if h.t_off is None:
                h.t_off = self.t

    def tooltip(self, text: str) -> None:
        self.tip = (text, self.t, None)

    def hide_tooltip(self) -> None:
        if self.tip is not None and self.tip[2] is None:
            self.tip = (self.tip[0], self.tip[1], self.t)

    def popup(self, anchor, items: list[str], current: int = -1,
              width: float | None = None) -> Popup:
        """Open a drawn drop-down list / menu under ``anchor``."""
        r = self.rect_of(anchor)
        height = 30.0 * len(items) + 8
        w = width or r.width()
        x = min(r.x(), WINDOW_SIZE[0] - w - 8)
        item = Popup(list(items), QRectF(x, r.bottom() + 3, w, height), current, self.t)
        self.popups.append(item)
        return item

    def close_popup(self, item: Popup) -> None:
        if item.t_off is None:
            item.t_off = self.t

    def choose_from(self, anchor, items: list[str], index: int, current: int = -1,
                    width: float | None = None, action: Callable[[], object] | None = None) -> None:
        """Click ``anchor``, show the list, glide to item ``index`` and click it."""
        self.click(anchor, action=lambda: None)
        menu = self.popup(anchor, items, current, width)
        self.wait(0.35)
        self.click(lambda: menu.item_rect(index), action=lambda: None)
        self.close_popup(menu)
        if action is not None:
            action()
        self.process()
        self.touch(0.5)
        self.wait(0.1)

    def show_picture(self, image: QImage, rect: QRectF, caption: str = "") -> Picture:
        item = Picture(image, QRectF(rect), self.t, caption=caption)
        self.pictures.append(item)
        return item

    def hide_picture(self, item: Picture) -> None:
        if item.t_off is None:
            item.t_off = self.t

    def chapter_card(self, number: int, title: str, duration: float) -> None:
        self.cards.append(Card("chapter", f"CHAPTER {number}", title, self.t, self.t + duration))

    def lower_third(self, overline: str, title: str, start: float, hold: float = 3.6) -> None:
        self.cards.append(Card("lower", overline, title, start, start + hold))

    # ------------------------------------------------------------------ frames
    def _render_frame(self) -> None:
        t = self.t
        self.tweens = [tw for tw in self.tweens if not tw.step(t)]
        self.app.processEvents()
        if self.painter_scene is None:
            self._update_hover()
            if self._pix is None or t <= self._dirty_until:
                self._grab()
        image = self._compose(t)
        if self.writer is not None:
            self.writer.write(image)
        self.frame += 1

    def _grab(self) -> None:
        toast = getattr(self.window, "toast", None)
        if toast is not None and toast.isVisible():
            toast.hide()  # app notices are timed in wall-clock time; keep them out of frames
        pix = self.window.grab()
        self._pix = pix
        self._base = None

    def _update_hover(self) -> None:
        """Give the widget under the virtual cursor its hover look."""
        if not self.cursor_visible:
            return
        widget = self.window.childAt(self.cursor.toPoint())
        while widget is not None and not (isinstance(widget, QAbstractButton)
                                          or widget.objectName() == "SelectableCard"):
            widget = widget.parentWidget()
        if widget is self._hovered:
            return
        for w, on in ((self._hovered, False), (widget, True)):
            if w is not None:
                try:
                    w.setAttribute(Qt.WA_UnderMouse, on)
                    w.update()
                except RuntimeError:  # widget already deleted
                    pass
        self._hovered = widget
        self.touch(0.1)

    def _compose(self, t: float) -> QImage:
        if self.painter_scene is not None:
            image = QImage(W, H, QImage.Format_RGB32)
            image.fill(QColor("#ffffff"))
            p = QPainter(image)
            p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing
                             | QPainter.SmoothPixmapTransform)
            self.painter_scene(p, t)
        else:
            key = (id(self._pix), self.cam.x(), self.cam.y(), self.cam.width())
            if self._base is None or self._base_key != key:
                self._base = QImage(W, H, QImage.Format_RGB32)
                bp = QPainter(self._base)
                bp.setRenderHint(QPainter.SmoothPixmapTransform)
                dpr = self._pix.devicePixelRatio()
                self._pix.setDevicePixelRatio(1.0)
                src = QRectF(self.cam.x() * dpr, self.cam.y() * dpr,
                             self.cam.width() * dpr, self.cam.height() * dpr)
                bp.drawPixmap(QRectF(0, 0, W, H), self._pix, src)
                self._pix.setDevicePixelRatio(dpr)
                bp.end()
                self._base_key = key
            image = self._base.copy()
            p = QPainter(image)
            p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing
                             | QPainter.SmoothPixmapTransform)
        busy = [self._draw_highlight(p, h, t) for h in self.highlights]
        busy = [r for r in busy if r is not None]
        if self.painter_scene is None:
            for picture in self.pictures:
                r = self._draw_picture(p, picture, t)
                if r is not None:
                    busy.append(r)
            for menu in self.popups:
                r = self._draw_popup(p, menu, t)
                if r is not None:
                    busy.append(r)
            tip_rect = self._draw_tooltip(p, t)
            if tip_rect is not None:
                busy.append(tip_rect)
            if self.cursor_visible:
                self._draw_cursor(p, t)
        for card in self.cards:
            if card.kind == "lower":
                self._draw_lower_third(p, card, t)
        for card in self.cards:
            if card.kind == "chapter":
                self._draw_chapter(p, card, t)
        self._draw_caption(p, t, busy)
        p.end()
        return image

    # ------------------------------------------------------------------ overlays
    def _draw_highlight(self, p: QPainter, h: Highlight, t: float) -> QRectF | None:
        fade_in = ease_out((t - h.t_on) / 0.22)
        fade_out = 1.0 if h.t_off is None else 1 - ease_out((t - h.t_off) / 0.2)
        alpha = min(fade_in, fade_out)
        if alpha <= 0:
            return None
        rect = self._highlight_rect(h)
        if rect is None:
            return None
        if h.prev is not None and t - h.t_move < 0.45:
            rect = lerp_rect(h.prev, rect, ease_in_out((t - h.t_move) / 0.45))
        out = self.rect_to_out(rect)
        grow = (1 - fade_in) * 10
        out = out.adjusted(-grow, -grow, grow, grow)
        glow = QColor(ACCENT)
        glow.setAlphaF(0.22 * alpha)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(glow, 9))
        p.drawRoundedRect(out, 12, 12)
        line = QColor(ACCENT)
        line.setAlphaF(alpha)
        p.setPen(QPen(line, 3))
        p.drawRoundedRect(out, 12, 12)
        return out

    def _highlight_rect(self, h: Highlight) -> QRectF | None:
        """Window rectangle of a highlight box (padded, clipped to what can be seen)."""
        try:
            rect = self.rect_of(h.target)
            if h.clip is not None:
                rect = rect.intersected(self.visible_clip(h.clip).adjusted(-h.pad, -h.pad,
                                                                         h.pad, h.pad))
        except RuntimeError:
            return None
        if rect.isEmpty():
            return None
        return rect.adjusted(-h.pad, -h.pad, h.pad, h.pad)

    def _draw_tooltip(self, p: QPainter, t: float) -> QRectF | None:
        if self.tip is None:
            return None
        text, t_on, t_off = self.tip
        alpha = ease_out((t - t_on) / 0.15)
        if t_off is not None:
            alpha = min(alpha, 1 - ease_out((t - t_off) / 0.15))
        if alpha <= 0:
            return None
        pal = self.palette
        metrics = QFontMetricsF(self._tip_font)
        lines = text.split("\n")
        width = max(metrics.horizontalAdvance(line) for line in lines) + 16 + 2
        height = metrics.height() * len(lines) + 12 + 2
        origin = QPointF(self.cursor.x() + 12, self.cursor.y() + 22)
        if origin.x() + width > WINDOW_SIZE[0] - 4:
            origin.setX(self.cursor.x() - width - 6)
        box = QRectF(origin.x(), origin.y(), width, height)
        s = W / self.cam.width()
        p.save()
        p.setOpacity(alpha)
        p.translate(-self.cam.x() * s, -self.cam.y() * s)
        p.scale(s, s)
        p.setPen(QPen(QColor(pal.border), 1))
        p.setBrush(QColor(pal.surface_alt))
        p.drawRoundedRect(box, 6, 6)
        p.setFont(self._tip_font)
        p.setPen(QColor(pal.text))
        y = box.y() + 7 + metrics.ascent()
        for line in lines:
            p.drawText(QPointF(box.x() + 9, y), line)
            y += metrics.height()
        p.restore()
        return self.rect_to_out(box)

    def _draw_popup(self, p: QPainter, menu: Popup, t: float) -> QRectF | None:
        alpha = ease_out((t - menu.t_on) / 0.12)
        if menu.t_off is not None:
            alpha = min(alpha, 1 - ease_out((t - menu.t_off) / 0.12))
        if alpha <= 0:
            return None
        pal = self.palette
        s = W / self.cam.width()
        metrics = QFontMetricsF(self._tip_font)
        p.save()
        p.setOpacity(alpha)
        p.translate(-self.cam.x() * s, -self.cam.y() * s)
        p.scale(s, s)
        for i, a in enumerate((18, 10, 5)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(20, 33, 61, a))
            p.drawRoundedRect(menu.rect.adjusted(-i - 1, -i + 2, i + 1, i + 4), 7 + i, 7 + i)
        p.setPen(QPen(QColor(pal.border), 1))
        p.setBrush(QColor(pal.surface))
        p.drawRoundedRect(menu.rect, 7, 7)
        hover = next((i for i in range(len(menu.items))
                      if menu.item_rect(i).contains(self.cursor)), None)
        p.setFont(self._tip_font)
        for i, text in enumerate(menu.items):
            r = menu.item_rect(i)
            if i == hover or (hover is None and i == menu.current):
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(37, 125, 224, 51))  # the app's selection colour
                p.drawRoundedRect(r, 5, 5)
            p.setPen(QColor(pal.text))
            p.drawText(QPointF(r.x() + 10, r.y() + (r.height() + metrics.ascent()
                                                    - metrics.descent()) / 2), text)
        p.restore()
        return self.rect_to_out(menu.rect)

    def _draw_picture(self, p: QPainter, pic: Picture, t: float) -> QRectF | None:
        appear = ease_out((t - pic.t_on) / 0.5)
        alpha = appear if pic.t_off is None else min(appear, 1 - ease_out((t - pic.t_off) / 0.35))
        if alpha <= 0:
            return None
        rect = QRectF(pic.rect)
        rect.translate((1 - appear) * 160, 0)
        p.save()
        p.setOpacity(alpha)
        for i, a in enumerate((40, 24, 12)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(20, 33, 61, a))
            p.drawRoundedRect(rect.adjusted(-2 * i - 2, -2 * i + 4, 2 * i + 2, 2 * i + 10), 10, 10)
        p.drawImage(rect, pic.image)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#c9d2de"), 1.5))
        p.drawRect(rect)
        if pic.caption:
            f = font(22, QFont.DemiBold)
            p.setFont(f)
            m = QFontMetricsF(f)
            tag = QRectF(rect.x(), rect.y() - 50, m.horizontalAdvance(pic.caption) + 32, 40)
            p.setPen(Qt.NoPen)
            p.setBrush(ACCENT)
            p.drawRoundedRect(tag, 8, 8)
            p.setPen(QColor("#ffffff"))
            p.drawText(QPointF(tag.x() + 16, tag.y() + (40 + m.ascent() - m.descent()) / 2),
                       pic.caption)
        p.restore()
        return rect.adjusted(0, -50, 0, 0)

    def _draw_cursor(self, p: QPainter, t: float) -> None:
        pos = self.to_out(self.cursor)
        for centre, t0 in self.ripples:
            age = t - t0
            if 0 <= age <= 0.5:
                q = ease_out(age / 0.5)
                c = self.to_out(centre)
                radius = 8 + 30 * q
                fill = QColor(ACCENT)
                fill.setAlphaF(0.20 * (1 - q))
                ring = QColor(ACCENT)
                ring.setAlphaF(0.85 * (1 - q))
                p.setBrush(fill)
                p.setPen(QPen(ring, 3))
                p.drawEllipse(c, radius, radius)
        self.ripples = [(c, t0) for c, t0 in self.ripples if t - t0 <= 0.5]
        scale = 1.25 * (0.88 if t < self.pressed_until else 1.0)
        arrow = QPolygonF([QPointF(x * scale + pos.x(), y * scale + pos.y()) for x, y in
                           ((0, 0), (0, 22), (5.4, 16.8), (9.2, 25.6), (12.8, 24.1),
                            (9.1, 15.5), (16, 15.5))])
        shadow = QPolygonF([pt + QPointF(1.5, 2.5) for pt in arrow])
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawPolygon(shadow)
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(QColor("#111111"), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.drawPolygon(arrow)

    def _draw_caption(self, p: QPainter, t: float, busy: list[QRectF]) -> None:
        if self.audio is None:
            return
        caption = next((c for c in self.audio.captions if c.start <= t < c.end), None)
        if caption is None:
            return
        metrics = QFontMetricsF(self._caption_font)
        line_h = metrics.height()
        width = max(metrics.horizontalAdvance(line) for line in caption.lines) + 48
        height = line_h * len(caption.lines) + 24
        box = QRectF((W - width) / 2, H - 60 - height, width, height)
        if any(box.intersects(r) for r in busy):
            box.moveTop(60)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 179))  # 70 % black
        p.drawRoundedRect(box, 10, 10)
        p.setFont(self._caption_font)
        p.setPen(QColor("#ffffff"))
        y = box.y() + 12 + metrics.ascent()
        for line in caption.lines:
            p.drawText(QPointF((W - metrics.horizontalAdvance(line)) / 2, y), line)
            y += line_h

    def _draw_lower_third(self, p: QPainter, card: Card, t: float) -> None:
        if not (card.t_on <= t <= card.t_off + 0.4):
            return
        appear = ease_out((t - card.t_on) / 0.45)
        vanish = 1 - ease_out((t - card.t_off) / 0.35) if t > card.t_off else 1.0
        alpha = min(appear, vanish)
        over_f, title_f = font(17, QFont.DemiBold), font(31, QFont.DemiBold)
        over_m, title_m = QFontMetricsF(over_f), QFontMetricsF(title_f)
        width = max(over_m.horizontalAdvance(card.overline) + 3 * len(card.overline),
                    title_m.horizontalAdvance(card.title)) + 30 + 34
        height = 96
        x = 48 - (1 - appear) * 40
        box = QRectF(x, H - 168 - height, width, height)
        p.save()
        p.setOpacity(alpha)
        for i, a in enumerate((26, 16, 8)):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(20, 33, 61, a))
            p.drawRoundedRect(box.adjusted(-i - 1, -i + 2, i + 1, i + 5), 14 + i, 14 + i)
        p.setBrush(QColor("#ffffff"))
        p.drawRoundedRect(box, 14, 14)
        bar = QPainterPath()
        bar.addRoundedRect(QRectF(box.x(), box.y(), 22, box.height()), 14, 14)
        clip = QPainterPath()
        clip.addRect(QRectF(box.x(), box.y(), 8, box.height()))
        p.setBrush(ACCENT)
        p.drawPath(bar.intersected(clip))
        over_f.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        p.setFont(over_f)
        p.setPen(ACCENT)
        p.drawText(QPointF(box.x() + 30, box.y() + 18 + over_m.ascent()), card.overline)
        p.setFont(title_f)
        p.setPen(INK)
        p.drawText(QPointF(box.x() + 30, box.y() + 44 + title_m.ascent()), card.title)
        p.restore()

    def _draw_chapter(self, p: QPainter, card: Card, t: float) -> None:
        if t > card.t_off:
            return
        fade = 1.0 if t < card.t_off - 0.32 else 1 - ease_in_out((t - (card.t_off - 0.32)) / 0.32)
        p.save()
        p.setOpacity(fade)
        draw_chapter_card(p, card.overline, card.title, t - card.t_on)
        p.restore()


# --------------------------------------------------------------------------- shared graphics

def draw_logo(p: QPainter, rect: QRectF) -> None:
    from PySide6.QtSvg import QSvgRenderer
    renderer = getattr(draw_logo, "_renderer", None)
    if renderer is None:
        root = Path(__file__).resolve().parents[2]
        renderer = draw_logo._renderer = QSvgRenderer(str(root / "assets" / "logo.svg"))
    renderer.render(p, rect)


def draw_chapter_card(p: QPainter, overline: str, title: str, age: float) -> None:
    """White chapter card: overline, title and a growing accent bar (age = seconds shown)."""
    p.fillRect(QRectF(0, 0, W, H), QColor("#ffffff"))
    # Quiet Gantt motif on the right (process colours at low opacity).
    colours = PROCESS_COLOURS[:4]
    rows = [[(0, 3), (6, 2), (11, 1)], [(3, 3), (9, 2)], [(1, 2), (7, 4)], [(4, 2), (10, 3)]]
    p.save()
    p.setOpacity(p.opacity() * 0.13 * ease_out(age / 0.6))
    p.setPen(Qt.NoPen)
    for r, (colour, blocks) in enumerate(zip(colours, rows)):
        for start, length in blocks:
            p.setBrush(QColor(colour))
            p.drawRoundedRect(QRectF(1180 + start * 52, 300 + r * 96, length * 52 - 8, 58), 10, 10)
    p.restore()
    rise = (1 - ease_out(age / 0.5)) * 26
    p.save()
    p.setOpacity(p.opacity() * ease_out(age / 0.4))
    over = font(28, QFont.DemiBold)
    over.setLetterSpacing(QFont.AbsoluteSpacing, 5)
    p.setFont(over)
    p.setPen(ACCENT)
    p.drawText(QPointF(190, 430 + rise), overline)
    p.setFont(font(84, QFont.DemiBold))
    p.setPen(INK)
    p.drawText(QPointF(184, 540 + rise), title)
    p.restore()
    bar = 150 * ease_out((age - 0.12) / 0.5)
    if bar > 0:
        p.setPen(Qt.NoPen)
        p.setBrush(ACCENT)
        p.drawRoundedRect(QRectF(190, 590 + rise, bar, 9), 4.5, 4.5)
    draw_logo(p, QRectF(190, 950, 46, 46))
    p.setFont(font(24, QFont.DemiBold))
    p.setPen(INK)
    p.drawText(QPointF(252, 982), "CPU Scheduling Simulator")
    note = "Educational simulation · does not control the Windows scheduler"
    nf = font(22)
    p.setFont(nf)
    p.setPen(MUTED)
    p.drawText(QPointF(W - 190 - QFontMetricsF(nf).horizontalAdvance(note), 982), note)


def axes_rect(canvas, ax, x0: float, x1: float, y0: float, y1: float, window: QWidget) -> QRectF:
    """Window rectangle (logical px) of a data-space box on a Matplotlib Qt canvas."""
    (ax0, ay0), (ax1, ay1) = ax.transData.transform([(x0, y0), (x1, y1)])
    dpr = canvas.devicePixelRatioF()
    height = canvas.height()
    left, right = sorted((ax0 / dpr, ax1 / dpr))
    top, bottom = sorted((height - ay0 / dpr, height - ay1 / dpr))
    origin = canvas.mapTo(window, QPoint(0, 0))
    return QRectF(origin.x() + left, origin.y() + top, right - left, bottom - top)

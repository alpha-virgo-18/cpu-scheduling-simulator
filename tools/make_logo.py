r"""The CPU Scheduling Simulator logo (concept A, chosen by the user), written as plain SVG.

Usage (from the project folder):
    venv\Scripts\python.exe tools\make_logo.py build
        writes the app's logo files: assets\logo.svg (40 px and larger), assets\logo-small.svg
        (16-32 px), assets\logo.png (256 px, for PDFs and the README) and assets\app.ico
        (16-256 px, window and taskbar icon).
    venv\Scripts\python.exe tools\make_logo.py preview
        writes the three original concepts to assets\logo_concepts\ with a preview sheet
        (256 / 48 / 40 / 32 / 16 px on dark and light backgrounds).

Only SVG features that Qt's renderer supports are used (gradients, paths, opacity; no
filters), so the files look the same in the app as in a browser. Each concept has a
simplified "small" drawing for 16-32 px, where fine detail would only turn into blur.
"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
CONCEPTS_DIR = PROJECT / "assets" / "logo_concepts"

BLUE, ORANGE, GREEN, AMBER, VIOLET = "#338ced", "#e76624", "#00a888", "#d28e05", "#9887ef"


def _svg(body: str, defs: str) -> str:
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 256 256" width="256" '
            f'height="256">\n<defs>\n{defs}\n</defs>\n{body}\n</svg>\n')


def _soft_shadow(x: float, y: float, size: float, radius: float, dy: float,
                 layers: int = 5, alpha: float = 0.07) -> str:
    """A blurred-looking shadow made of growing, faint rounded squares (no SVG filters)."""
    rects = []
    for i in range(layers, 0, -1):
        grow = i * 2.4
        rects.append(f'<rect x="{x - grow}" y="{y + dy - grow}" width="{size + 2 * grow}" '
                     f'height="{size + 2 * grow}" rx="{radius + grow}" fill="#000" '
                     f'fill-opacity="{alpha}"/>')
    return "\n".join(rects)


def _pins(lo: float, hi: float, count: int, width: float, length: float, overlap: float,
          centre_span: float, fill_v: str, fill_h: str, rx: float = 3,
          outline: str | None = None) -> str:
    """Pins on all four sides of a square body spanning ``lo``..``hi``."""
    mid = (lo + hi) / 2
    step = centre_span / (count - 1) if count > 1 else 0
    centres = [mid - centre_span / 2 + i * step for i in range(count)]
    stroke = (f' stroke="{outline}" stroke-width="{max(1.5, width / 8):.1f}"' if outline else "")
    out = []
    for c in centres:
        x = c - width / 2
        out.append(f'<rect x="{x}" y="{lo - length}" width="{width}" height="{length + overlap}" '
                   f'rx="{rx}" fill="{fill_v}"{stroke}/>')  # top
        out.append(f'<rect x="{x}" y="{hi - overlap}" width="{width}" height="{length + overlap}" '
                   f'rx="{rx}" fill="{fill_v}"{stroke}/>')  # bottom
        out.append(f'<rect x="{lo - length}" y="{x}" width="{length + overlap}" height="{width}" '
                   f'rx="{rx}" fill="{fill_h}"{stroke}/>')  # left
        out.append(f'<rect x="{hi - overlap}" y="{x}" width="{length + overlap}" height="{width}" '
                   f'rx="{rx}" fill="{fill_h}"{stroke}/>')  # right
    return "\n".join(out)


# --------------------------------------------------------------------------- concept A
def concept_a(small: bool = False) -> str:
    """Classic processor: navy package, gold pins, a schedule (Gantt staircase) on the die."""
    defs = """
<linearGradient id="goldV" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#fff0b0"/><stop offset="0.45" stop-color="#e5b443"/>
  <stop offset="1" stop-color="#9c6f17"/></linearGradient>
<linearGradient id="goldH" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#fff0b0"/><stop offset="0.45" stop-color="#e5b443"/>
  <stop offset="1" stop-color="#9c6f17"/></linearGradient>
<linearGradient id="body" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#4a5f8c"/><stop offset="1" stop-color="#18203a"/></linearGradient>
<linearGradient id="bevel" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#ffffff" stop-opacity="0.45"/>
  <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.06"/>
  <stop offset="1" stop-color="#000000" stop-opacity="0.35"/></linearGradient>
<linearGradient id="die" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#0d1424"/><stop offset="1" stop-color="#1f2c4c"/></linearGradient>
<linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff" stop-opacity="0.16"/>
  <stop offset="0.55" stop-color="#ffffff" stop-opacity="0"/></linearGradient>"""
    if small:
        body = "\n".join([
            _pins(44, 212, 3, 26, 30, 6, 104, "url(#goldV)", "url(#goldH)", rx=5),
            '<rect x="44" y="44" width="168" height="168" rx="26" fill="url(#body)" '
            'stroke="#0d1220" stroke-width="6"/>',
            '<rect x="80" y="80" width="96" height="96" rx="14" fill="url(#die)"/>',
            f'<rect x="92" y="94" width="44" height="20" rx="5" fill="{BLUE}"/>',
            f'<rect x="120" y="118" width="40" height="20" rx="5" fill="{ORANGE}"/>',
            f'<rect x="104" y="142" width="34" height="20" rx="5" fill="{GREEN}"/>',
        ])
        return _svg(body, defs)
    body = "\n".join([
        _soft_shadow(48, 48, 160, 24, dy=9),
        _pins(48, 208, 5, 12, 26, 6, 112, "url(#goldV)", "url(#goldH)"),
        '<rect x="48" y="48" width="160" height="160" rx="24" fill="url(#body)" '
        'stroke="#0b1020" stroke-width="2"/>',
        '<rect x="54.5" y="54.5" width="147" height="147" rx="19" fill="none" '
        'stroke="url(#bevel)" stroke-width="3"/>',
        '<circle cx="68" cy="68" r="5" fill="#9fb2d8" fill-opacity="0.8"/>',  # pin-1 mark
        '<rect x="80" y="80" width="96" height="96" rx="14" fill="url(#die)" '
        'stroke="#5b8def" stroke-opacity="0.65" stroke-width="2"/>',
        # the schedule: P1, P2, P3 taking turns on the CPU
        f'<rect x="92" y="96" width="36" height="14" rx="4" fill="{BLUE}"/>',
        f'<rect x="128" y="116" width="30" height="14" rx="4" fill="{ORANGE}"/>',
        f'<rect x="104" y="136" width="24" height="14" rx="4" fill="{GREEN}"/>',
        f'<rect x="158" y="96" width="8" height="14" rx="3" fill="{BLUE}"/>',
        '<rect x="92" y="158" width="74" height="3" rx="1.5" fill="#8fa3c7" '
        'fill-opacity="0.75"/>',
        '<rect x="48" y="48" width="160" height="160" rx="24" fill="url(#gloss)"/>',
    ])
    return _svg(body, defs)


# --------------------------------------------------------------------------- concept B
def _wedges(cx: float, cy: float, r: float, colours: list[str]) -> str:
    """A pie of equal slices (the time slices of Round Robin), clockwise from 12 o'clock."""
    import math
    out, n = [], len(colours)
    for i, colour in enumerate(colours):
        a0 = -math.pi / 2 + 2 * math.pi * i / n
        a1 = -math.pi / 2 + 2 * math.pi * (i + 1) / n
        x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
        x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
        out.append(f'<path d="M{cx},{cy} L{x0:.2f},{y0:.2f} A{r},{r} 0 0,1 {x1:.2f},{y1:.2f} Z" '
                   f'fill="{colour}"/>')
    return "\n".join(out)


def concept_b(small: bool = False) -> str:
    """App tile: blue-violet tile, a white chip, Round Robin time slices on the die."""
    defs = """
<linearGradient id="tile" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#3f93f7"/><stop offset="1" stop-color="#5a3bd4"/></linearGradient>
<linearGradient id="tileGloss" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff" stop-opacity="0.24"/>
  <stop offset="0.5" stop-color="#ffffff" stop-opacity="0"/></linearGradient>
<linearGradient id="chip" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#d9e1f0"/></linearGradient>
<linearGradient id="pinV" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#c9d3e6"/></linearGradient>
<linearGradient id="pinH" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#c9d3e6"/></linearGradient>"""
    slices = [BLUE, ORANGE, GREEN, AMBER]
    if small:
        body = "\n".join([
            '<rect x="8" y="8" width="240" height="240" rx="52" fill="url(#tile)"/>',
            _pins(70, 186, 3, 22, 24, 6, 76, "url(#pinV)", "url(#pinH)", rx=5),
            '<rect x="70" y="70" width="116" height="116" rx="20" fill="url(#chip)"/>',
            _wedges(128, 128, 40, slices),
            '<circle cx="128" cy="128" r="40" fill="none" stroke="#ffffff" stroke-width="0"/>',
        ])
        return _svg(body, defs)
    gaps = "\n".join(f'<rect x="126" y="{128 - 38}" width="4" height="38" fill="#ffffff" '
                     f'transform="rotate({angle} 128 128)"/>' for angle in (0, 90, 180, 270))
    body = "\n".join([
        '<rect x="12" y="12" width="232" height="232" rx="54" fill="url(#tile)"/>',
        '<rect x="12" y="12" width="232" height="232" rx="54" fill="url(#tileGloss)"/>',
        '<rect x="13.5" y="13.5" width="229" height="229" rx="52.5" fill="none" '
        'stroke="#ffffff" stroke-opacity="0.22" stroke-width="3"/>',
        _soft_shadow(76, 76, 104, 18, dy=10, alpha=0.08),
        _pins(76, 180, 4, 11, 20, 5, 72, "url(#pinV)", "url(#pinH)"),
        '<rect x="76" y="76" width="104" height="104" rx="18" fill="url(#chip)" '
        'stroke="#c3cde0" stroke-width="1.5"/>',
        _wedges(128, 128, 36, slices),
        gaps,
        '<circle cx="128" cy="128" r="9" fill="#ffffff" stroke="#c3cde0" stroke-width="1.5"/>',
    ])
    return _svg(body, defs)


# --------------------------------------------------------------------------- concept C
def concept_c(small: bool = False) -> str:
    """Raised graphite chip with chrome pins and a glowing die showing the schedule."""
    defs = """
<linearGradient id="chrome" x1="0" y1="0" x2="1" y2="0">
  <stop offset="0" stop-color="#ffffff"/><stop offset="0.5" stop-color="#c3cad6"/>
  <stop offset="1" stop-color="#7d8696"/></linearGradient>
<linearGradient id="chromeH" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff"/><stop offset="0.5" stop-color="#c3cad6"/>
  <stop offset="1" stop-color="#7d8696"/></linearGradient>
<linearGradient id="top" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#3a404b"/><stop offset="1" stop-color="#1b1f26"/></linearGradient>
<linearGradient id="side" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#14171c"/><stop offset="1" stop-color="#08090b"/></linearGradient>
<linearGradient id="glow" x1="0" y1="0" x2="1" y2="1">
  <stop offset="0" stop-color="#2ee6f6"/><stop offset="1" stop-color="#3b6ef5"/></linearGradient>
<linearGradient id="sheen" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0" stop-color="#ffffff" stop-opacity="0.35"/>
  <stop offset="0.5" stop-color="#ffffff" stop-opacity="0"/></linearGradient>"""
    if small:
        body = "\n".join([
            _pins(46, 210, 3, 24, 30, 6, 104, "url(#chrome)", "url(#chromeH)", rx=5,
                  outline="#4b5361"),
            '<rect x="46" y="52" width="164" height="164" rx="26" fill="url(#side)"/>',
            '<rect x="46" y="40" width="164" height="164" rx="26" fill="url(#top)"/>',
            '<rect x="78" y="72" width="100" height="100" rx="16" fill="url(#glow)"/>',
            '<rect x="92" y="94" width="50" height="20" rx="6" fill="#ffffff"/>',
            '<rect x="114" y="128" width="50" height="20" rx="6" fill="#ffffff" '
            'fill-opacity="0.8"/>',
        ])
        return _svg(body, defs)
    body = "\n".join([
        _soft_shadow(50, 56, 156, 24, dy=12, alpha=0.06),
        _pins(50, 206, 5, 11, 26, 6, 112, "url(#chrome)", "url(#chromeH)", outline="#4b5361"),
        # the package has thickness: a darker side under the top face
        '<rect x="50" y="58" width="156" height="156" rx="24" fill="url(#side)"/>',
        '<rect x="50" y="46" width="156" height="156" rx="24" fill="url(#top)" '
        'stroke="#4a515e" stroke-width="1.5"/>',
        '<rect x="56" y="52" width="144" height="144" rx="19" fill="none" stroke="#ffffff" '
        'stroke-opacity="0.12" stroke-width="2"/>',
        # glowing die: soft halo, glass face, sheen
        '<rect x="74" y="70" width="108" height="108" rx="18" fill="#2ee6f6" '
        'fill-opacity="0.12"/>',
        '<rect x="80" y="76" width="96" height="96" rx="14" fill="url(#glow)"/>',
        '<rect x="92" y="92" width="38" height="13" rx="4.5" fill="#ffffff"/>',
        '<rect x="130" y="112" width="32" height="13" rx="4.5" fill="#ffffff" '
        'fill-opacity="0.85"/>',
        '<rect x="104" y="132" width="26" height="13" rx="4.5" fill="#ffffff" '
        'fill-opacity="0.7"/>',
        '<rect x="92" y="154" width="72" height="3" rx="1.5" fill="#ffffff" '
        'fill-opacity="0.55"/>',
        '<rect x="80" y="76" width="96" height="48" rx="14" fill="url(#sheen)"/>',
    ])
    return _svg(body, defs)


CONCEPTS = {"a": ("A · Classic gold-pin chip", concept_a),
            "b": ("B · App tile with time slices", concept_b),
            "c": ("C · Raised graphite chip, glowing die", concept_c)}


# --------------------------------------------------------------------------- rendering
def render(svg_text: str, size: int):
    """Render SVG text to a QImage of ``size`` x ``size`` (Qt's renderer, as in the app)."""
    from PySide6.QtCore import QByteArray, QRectF, Qt
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtSvg import QSvgRenderer
    renderer = QSvgRenderer(QByteArray(svg_text.encode("utf-8")))
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
    renderer.render(painter, QRectF(0, 0, size, size))
    painter.end()
    return image


def drawing_for(key: str, size: int) -> str:
    return CONCEPTS[key][1](small=size <= 32)


def write_concepts(folder: Path = CONCEPTS_DIR) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for key, (_title, make) in CONCEPTS.items():
        (folder / f"concept_{key}.svg").write_text(make(False), encoding="utf-8")
        (folder / f"concept_{key}_small.svg").write_text(make(True), encoding="utf-8")


def preview_sheet(path: Path) -> None:
    from PySide6.QtCore import QRect, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter

    sizes = [256, 48, 40, 32, 16]  # 40 px = the sidebar logo
    backgrounds = [("Dark", "#0f1115", "#efefef"), ("Light", "#f4f6f9", "#191919")]
    zoom = 4  # 16 and 32 px are also shown magnified, pixel by pixel
    panel_w = sum(sizes) + 6 * 24 + 32 * zoom + 16 * zoom + 2 * 24
    row_h = 256 + 70
    width = 40 + len(backgrounds) * (panel_w + 24)
    height = 60 + len(CONCEPTS) * (row_h + 20)
    sheet = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    sheet.fill(QColor("#e9ecf1"))
    p = QPainter(sheet)
    p.setRenderHint(QPainter.Antialiasing)
    title_font = QFont("Segoe UI", 15, QFont.DemiBold)
    small_font = QFont("Segoe UI", 9)
    p.setFont(title_font)
    p.setPen(QColor("#191919"))
    p.drawText(QRect(40, 14, width, 36), Qt.AlignVCenter,
               "CPU Scheduling Simulator — logo concepts (256 / 48 / 40 / 32 / 16 px, then 32 "
               "and 16 px magnified ×4)")
    for row, key in enumerate(CONCEPTS):
        top = 60 + row * (row_h + 20)
        for col, (bg_name, bg, ink) in enumerate(backgrounds):
            left = 40 + col * (panel_w + 24)
            p.fillRect(QRect(left, top, panel_w, row_h), QColor(bg))
            p.setFont(title_font)
            p.setPen(QColor(ink))
            p.drawText(QRect(left + 16, top + 8, panel_w, 30), Qt.AlignVCenter,
                       f"{CONCEPTS[key][0]} — {bg_name}")
            x = left + 24
            base = top + 48 + 256
            for size in sizes:
                image = render(drawing_for(key, size), size)
                p.drawImage(x, base - size, image)
                p.setFont(small_font)
                p.drawText(QRect(x - 14, base + 4, size + 28, 16), Qt.AlignHCenter,
                           "40 sidebar" if size == 40 else f"{size}")
                x += size + 24
            for size in (32, 16):
                image = render(drawing_for(key, size), size).scaled(
                    size * zoom, size * zoom, Qt.IgnoreAspectRatio, Qt.FastTransformation)
                p.drawImage(x, base - size * zoom, image)
                p.drawText(QRect(x, base + 4, size * zoom, 16), Qt.AlignHCenter,
                           f"{size} px ×{zoom}")
                x += size * zoom + 24
    p.end()
    sheet.save(str(path))


ASSETS = PROJECT / "assets"
CHOSEN = "a"
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 96, 128, 256]


def _to_pil(image):
    """QImage -> Pillow image (via an in-memory PNG)."""
    from io import BytesIO

    from PIL import Image
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    data = QByteArray()
    buffer = QBuffer(data)
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    buffer.close()
    return Image.open(BytesIO(bytes(data))).convert("RGBA")


def build(folder: Path = ASSETS) -> list[Path]:
    """Write the chosen logo as the app's SVG, PNG and multi-size ICO files."""
    make = CONCEPTS[CHOSEN][1]
    written = []
    for name, small in (("logo.svg", False), ("logo-small.svg", True)):
        path = folder / name
        path.write_text(make(small), encoding="utf-8")
        written.append(path)
    png = folder / "logo.png"
    render(make(False), 256).save(str(png))
    written.append(png)
    # Each icon size is drawn separately (small sizes use the simplified drawing), so
    # Windows never has to shrink the detailed 256 px image down to 16 px itself.
    frames = [_to_pil(render(drawing_for(CHOSEN, size), size)) for size in ICO_SIZES]
    ico = folder / "app.ico"
    frames[-1].save(ico, format="ICO", sizes=[(s, s) for s in ICO_SIZES],
                    append_images=frames[:-1])
    written.append(ico)
    return written


def main(argv: list[str]) -> int:
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(argv)  # noqa: F841 (fonts/painting)
    if len(argv) > 1 and argv[1] == "build":
        for path in build():
            print(f"Wrote {path.relative_to(PROJECT)} ({path.stat().st_size / 1024:.1f} KB)")
        return 0
    if len(argv) > 1 and argv[1] == "preview":
        write_concepts()
        out = CONCEPTS_DIR / "preview.png"
        preview_sheet(out)
        print(f"Wrote {CONCEPTS_DIR} (3 concepts) and {out}")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))

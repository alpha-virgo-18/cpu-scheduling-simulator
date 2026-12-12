"""The app logo for PDF documents (a PNG rendered from assets/logo.svg by tools/make_logo.py)."""
from __future__ import annotations

import logging
from pathlib import Path

from reportlab.platypus import Image

LOGO_PNG = Path(__file__).resolve().parents[1] / "assets" / "logo.png"


def logo_image(size: float, path: Path = LOGO_PNG) -> Image | None:
    """The logo as a ``size`` x ``size`` flowable, or None (with a warning) if it is missing."""
    if not path.exists():
        logging.getLogger("cpu_scheduler").warning("Logo not found for the PDF: %s", path)
        return None
    return Image(str(path), width=size, height=size, mask="auto")  # keep the transparency

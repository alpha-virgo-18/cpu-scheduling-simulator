"""The app presents itself as a product: no course or "OS project" wording anywhere it shows.

Checks every string the window can display (all pages, the sign-in screen, tour steps) and
every paragraph written into a PDF report and the User Manual.
"""
import re

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QTableView, QWidget

from core.process import sample_processes
from core.scheduler import run_algorithm
from gui import tutorial
from reports import exporter, manual

COURSE_WORDING = re.compile(
    r"\bOS\s+project\b|\bsemester\b|\bcourse\s*(project|work)\b|\babout\s+project\b"
    r"|operating\s+systems?\s+(project|course)|\b(student|university|college)\s+project\b",
    re.IGNORECASE)


def _widget_strings(root: QWidget) -> list[str]:
    strings = []
    for widget in [root, *root.findChildren(QWidget)]:
        for attr in ("text", "toolTip", "placeholderText", "windowTitle", "title",
                     "accessibleName", "accessibleDescription", "statusTip"):
            getter = getattr(widget, attr, None)
            if not callable(getter):
                continue
            try:
                value = getter()
            except TypeError:  # a method with the same name that needs arguments
                continue
            if isinstance(value, str) and value:
                strings.append(value)
        if isinstance(widget, QComboBox):
            strings += [widget.itemText(i) for i in range(widget.count())]
        if isinstance(widget, QTableView) and widget.model() is not None:
            model = widget.model()
            for section in range(model.columnCount()):
                header = model.headerData(section, Qt.Horizontal)
                if isinstance(header, str):
                    strings.append(header)
    return strings


def _offending(strings) -> list[str]:
    return sorted({s for s in strings if COURSE_WORDING.search(s)})


def test_pattern_catches_the_old_wording():
    for text in ("Simulator · OS Project", "Operating Systems semester project",
                 "About Project", "Simulation report — Operating Systems semester project"):
        assert COURSE_WORDING.search(text), text
    for text in ("OS concepts demonstrated", "Educational simulation — not the real Windows "
                 "scheduler", "the project folder", "While the Google project is in testing"):
        assert not COURSE_WORDING.search(text), text


def test_no_course_wording_in_the_window(app_window):
    _state, window, _errors = app_window
    for key in window.pages:  # create every page
        window.navigate(key)
    strings = _widget_strings(window) + _widget_strings(window.auth)
    strings += [f"{s.title} {s.text}" for s in tutorial.build_steps(window)]
    assert len(strings) > 200  # the walk really reached the pages
    assert _offending(strings) == []


def _recording_paragraph(real, texts: list[str]):
    """A Paragraph subclass that remembers its text, so a test can read a PDF's wording."""

    class RecordingParagraph(real):
        def __init__(self, text, *args, **kwargs):
            texts.append(str(text))
            super().__init__(text, *args, **kwargs)

    return RecordingParagraph


@pytest.mark.parametrize("module", [exporter, manual], ids=["report", "manual"])
def test_no_course_wording_in_pdfs(module, tmp_path, monkeypatch):
    texts: list[str] = []
    monkeypatch.setattr(module, "Paragraph", _recording_paragraph(module.Paragraph, texts))
    if module is exporter:
        path = tmp_path / "report.pdf"
        exporter.export_pdf_report(run_algorithm("rr", sample_processes()), path)
    else:
        path = manual.build_user_manual(tmp_path / "manual.pdf", {})
    assert len(texts) > 10
    assert _offending(texts) == []
    assert not COURSE_WORDING.search(path.read_bytes().decode("latin-1"))  # PDF metadata

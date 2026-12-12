"""Application colour tokens and the Qt style sheet (dark default, light optional)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from visualization.chart_theme import ChartTheme, chart_theme

_chart_theme_name = "dark"  # charts follow the app theme; kept here so no chart import is needed


def set_chart_theme_name(name: str) -> None:
    global _chart_theme_name
    _chart_theme_name = name


def current_chart_theme() -> ChartTheme:
    return chart_theme(_chart_theme_name)


def current_theme_name() -> str:
    """The app theme currently applied ("dark" or "light")."""
    return _chart_theme_name

ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
CHECK_ICON = (ASSETS_DIR / "check.svg").as_posix()
CHEVRON_DOWN = (ASSETS_DIR / "chevron-down.svg").as_posix()
CHEVRON_UP = (ASSETS_DIR / "chevron-up.svg").as_posix()
GOOGLE_LOGO = (ASSETS_DIR / "google-g.svg").as_posix()
# App logo (built by tools/make_logo.py): detailed drawing from 40 px, simplified below.
LOGO_SVG = (ASSETS_DIR / "logo.svg").as_posix()
LOGO_SMALL_SVG = (ASSETS_DIR / "logo-small.svg").as_posix()
APP_ICON = (ASSETS_DIR / "app.ico").as_posix()

ICON_FONT = "Segoe Fluent Icons"
ICON_FALLBACK_FONT = "Segoe MDL2 Assets"
UI_FONT = "Segoe UI Variable Text"


class Icons:
    """Segoe Fluent Icons / MDL2 code points (built into Windows 10/11)."""

    # accounts, help and tutorial (written as escapes for readability)
    CONTACT = "\ue77b"
    SIGN_OUT = "\uf3b1"
    VIEW = "\ue890"
    HIDE = "\ued1a"
    LOCK = "\ue72e"
    MAIL = "\ue715"
    ADD_USER = "\ue8fa"
    HELP = "\ue897"
    KEY = "\ue8d7"
    SWITCH_USER = "\ue748"
    BOOK = "\ue82d"
    OPEN_EXTERNAL = "\ue8a7"
    WARNING = "\ue7ba"
    COPY = "\ue8c8"
    ERASE = "\ue75c"
    TAG = "\ue8ec"
    FAST_FORWARD = "\ueb9d"
    PALETTE = "\ue790"
    SLIDERS = "\ue9e9"
    ARCHIVE = "\ue7b8"
    LIGHTBULB = "\ue82f"
    LEVELS = "\ue8fd"  # MLFQ queue levels
    AGING = "\ue823"  # priority that rises with time waited
    FAIRNESS = "\ue716"  # people: how evenly processes were treated
    SWEEP = "\ue9d2"  # area chart: quantum sweep
    # Layered message icons (Fluent design: a filled shape plus a symbol drawn on top of it,
    # both at the same size). Present in Segoe Fluent Icons and Segoe MDL2 Assets.
    SHAPE_CIRCLE = "\uea3b"
    SHAPE_TRIANGLE = "\uf139"
    MARK_EXCLAMATION = "\uf13c"
    MARK_CROSS = "\uf13d"
    MARK_CHECK = "\uf13e"
    MARK_QUESTION = "\uf142"

    CPU = ""
    DASHBOARD = ""
    PROCESSES = ""
    ALGORITHMS = ""
    SIMULATION = ""
    ANALYSIS = ""
    BATTLE = ""
    HISTORY = ""
    SETTINGS = ""
    ABOUT = ""
    PLAY = ""
    PAUSE = ""
    STOP = ""
    PREV = ""
    NEXT = ""
    RESET = ""
    ADD = ""
    EDIT = ""
    DELETE = ""
    SHUFFLE = ""
    IMPORT = ""
    EXPORT = ""
    SAVE = ""
    DOCUMENT = ""
    SEARCH = ""
    ZOOM_IN = ""
    ZOOM_OUT = ""
    FIT = ""
    MOON = ""
    SUN = ""
    MONITOR = ""
    CHECK = ""
    CLOSE = ""
    TIMER = ""
    COMPARE = ""
    REPORT = ""
    PIE = ""


@dataclass(frozen=True)
class Palette:
    name: str
    window: str
    sidebar: str
    surface: str
    surface_alt: str
    surface_hover: str
    border: str
    text: str
    text_secondary: str
    text_muted: str
    accent: str
    accent_hover: str
    accent_soft: str
    accent_text: str
    success: str
    warning: str
    danger: str
    danger_soft: str
    selection: str


DARK = Palette(
    name="dark", window="#0f1115", sidebar="#13161b", surface="#1a1d24",
    surface_alt="#20242c", surface_hover="#272c36", border="#2a2f3a",
    text="#efefef", text_secondary="#a0a6b1", text_muted="#6f7683",
    accent="#2f7fe0", accent_hover="#3d8ff0", accent_soft="rgba(51,140,237,0.16)",
    accent_text="#6aabf1", success="#53c556", warning="#fbb315", danger="#eb6263",
    danger_soft="rgba(235,98,99,0.14)", selection="rgba(51,140,237,0.28)")

LIGHT = Palette(
    name="light", window="#f4f6f9", sidebar="#ffffff", surface="#ffffff",
    surface_alt="#f3f5f8", surface_hover="#eaeef4", border="#e1e5eb",
    text="#191919", text_secondary="#5b6170", text_muted="#8a909c",
    accent="#2370cd", accent_hover="#1b64be", accent_soft="rgba(37,125,224,0.12)",
    accent_text="#1b64be", success="#006c10", warning="#b77900", danger="#c62f30",
    danger_soft="rgba(220,60,61,0.10)", selection="rgba(37,125,224,0.20)")


def palette(name: str) -> Palette:
    return LIGHT if name == "light" else DARK


def _slot_rules(p: Palette) -> str:
    """Per-process colours for chips and the CPU status line, by palette slot.

    Dynamic colours are set through a property + these shared rules: giving widgets their
    own style sheets makes every theme change and playback step much slower.
    """
    theme = chart_theme(p.name)
    rules = []

    def chip(slot) -> str:
        # Also name the card: "QFrame#Card QLabel { background: transparent }" outranks a
        # selector without an ID, which used to hide the chip colour inside cards.
        return (f'QLabel[role="chip"][slot="{slot}"], '
                f'QFrame#Card QLabel[role="chip"][slot="{slot}"]')

    for slot, color in enumerate(theme.categorical):
        ink = theme.label_ink(slot)
        rules.append(f'{chip(slot)} {{ background: {color}; color: {ink}; }}')
        rules.append(f'QLabel#CpuTitle[tone="slot{slot}"] {{ color: {color}; }}')
    rules += [f'{chip("more")} {{ background: {p.surface_hover}; color: {p.text}; }}',
              f'QLabel#CpuTitle[tone="idle"] {{ color: {p.text_secondary}; }}',
              f'QLabel#CpuTitle[tone="switch"] {{ color: {p.warning}; }}',
              f'QLabel#CpuTitle[tone="finished"] {{ color: {p.success}; }}']
    return "\n".join(rules)


def _google_button_rules(p: Palette) -> str:
    """Google's sign-in button branding: neutral fill and outline, dark/light variants."""
    fill, outline, ink, hover = (("#131314", "#8E918F", "#E3E3E3", "#1f2023") if p.name == "dark"
                                 else ("#FFFFFF", "#747775", "#1F1F1F", "#f2f2f2"))
    return (f"QPushButton#GoogleButton {{ background: {fill}; border: 1px solid {outline}; "
            f"color: {ink}; border-radius: 8px; padding: 8px 14px; font-weight: 600; }}\n"
            f"QPushButton#GoogleButton:hover {{ background: {hover}; }}\n"
            f"QPushButton#GoogleButton:disabled {{ color: {p.text_muted}; "
            f"border-color: {p.border}; background: {p.surface_alt}; }}")


def build_stylesheet(p: Palette) -> str:
    # One family in the catch-all rule: a fallback list there makes Qt resolve fonts for
    # every widget (2-3x slower start-up and theme changes). Where the family is missing
    # (Windows 10) Qt uses the application font, Segoe UI.
    return _slot_rules(p) + "\n" + _google_button_rules(p) + "\n" + f"""
* {{ font-family: "{UI_FONT}"; font-size: 10pt; color: {p.text}; }}
QMainWindow, QWidget#AppRoot, QStackedWidget, QScrollArea, QWidget#PageBody {{
    background: {p.window}; }}
QToolTip {{ background: {p.surface_alt}; color: {p.text}; border: 1px solid {p.border};
    padding: 6px 8px; border-radius: 6px; }}

/* ---------- sidebar ---------- */
QFrame#Sidebar {{ background: {p.sidebar}; border-right: 1px solid {p.border}; }}
QScrollArea#SidebarScroll, QWidget#SidebarNav {{ background: {p.sidebar}; }}
QLabel#AppTitle {{ font-size: 13pt; font-weight: 600; }}
QLabel#AppSubtitle {{ color: {p.text_muted}; font-size: 8.5pt; }}
QPushButton#NavButton {{ text-align: left; padding: 9px 12px; border: none; border-radius: 8px;
    background: transparent; color: {p.text_secondary}; font-size: 10pt;
    font-family: "{ICON_FONT}", "{ICON_FALLBACK_FONT}", "{UI_FONT}", "Segoe UI"; }}
QPushButton#NavButton:hover {{ background: {p.surface_hover}; color: {p.text}; }}
QPushButton#NavButton:checked {{ background: {p.accent_soft}; color: {p.accent_text};
    font-weight: 600; }}
QLabel#NavSection {{ color: {p.text_muted}; font-size: 8pt; font-weight: 600;
    padding: 10px 12px 2px 12px; letter-spacing: 1px; }}

/* ---------- accounts ---------- */
QWidget#AuthScreen, QScrollArea#AuthScroll, QWidget#AuthBody {{ background: {p.window}; }}
QFrame#AuthCard {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 16px; }}
QFrame#AuthCard QLabel, QFrame#AuthCard QCheckBox {{ background: transparent; }}
QLabel[role="auth-title"] {{ font-size: 17pt; font-weight: 600; }}
QLabel[role="brand-title"] {{ font-size: 15pt; font-weight: 600; }}
QLabel[role="field-label"] {{ color: {p.text_secondary}; font-size: 9pt; font-weight: 600; }}
QLabel[role="code"] {{ font-family: "Cascadia Mono", "Consolas", monospace; font-size: 16pt;
    font-weight: 600; letter-spacing: 2px; background: {p.surface_alt};
    border: 1px dashed {p.border}; border-radius: 8px; padding: 12px; }}
QPushButton[variant="link"] {{ background: transparent; border: none; padding: 2px 0;
    color: {p.accent_text}; }}
QPushButton[variant="link"]:hover {{ text-decoration: underline; background: transparent; }}
QPushButton[variant="link"]:disabled {{ color: {p.text_muted}; background: transparent; }}
QFrame#TourBubble {{ background: {p.surface}; border: 2px solid {p.accent}; border-radius: 12px; }}
QFrame#TourBubble QLabel {{ background: transparent; }}
QFrame#AccountBox {{ background: {p.surface_alt}; border: 1px solid {p.border};
    border-radius: 10px; }}
QFrame#AccountBox QLabel {{ background: transparent; }}
QLabel#Avatar, QFrame#Card QLabel#Avatar, QFrame#AccountBox QLabel#Avatar {{
    background: {p.accent}; color: #ffffff; border-radius: 17px; font-weight: 600;
    font-size: 10pt; }}
QLabel#Avatar[guest="true"], QFrame#Card QLabel#Avatar[guest="true"],
QFrame#AccountBox QLabel#Avatar[guest="true"] {{ background: {p.surface_hover};
    color: {p.text_secondary}; }}
QLabel#AccountName {{ font-weight: 600; }}
QLabel#AccountEmail {{ color: {p.text_muted}; font-size: 8.5pt; }}

/* ---------- typography ---------- */
QLabel[role="page-title"] {{ font-size: 19pt; font-weight: 600; }}
QLabel[role="page-subtitle"] {{ color: {p.text_secondary}; font-size: 10pt; }}
QLabel[role="card-title"] {{ font-size: 11pt; font-weight: 600; }}
QLabel[role="card-subtitle"] {{ color: {p.text_secondary}; font-size: 9pt; }}
QLabel[role="stat-label"] {{ color: {p.text_secondary}; font-size: 9pt; }}
QLabel[role="stat-value"] {{ font-size: 20pt; font-weight: 600; }}
QLabel[role="stat-caption"] {{ color: {p.text_muted}; font-size: 8.5pt; }}
QLabel[role="muted"] {{ color: {p.text_secondary}; }}
QLabel[role="small"] {{ color: {p.text_muted}; font-size: 8.5pt; }}
QLabel[role="icon"] {{ font-family: "{ICON_FONT}", "{ICON_FALLBACK_FONT}"; color: {p.accent_text};
    font-size: 13pt; }}
QLabel[role="card-icon"] {{ font-family: "{ICON_FONT}", "{ICON_FALLBACK_FONT}";
    color: {p.accent_text}; font-size: 12.5pt; padding-top: 1px; }}
QLabel[role="empty-icon"] {{ font-family: "{ICON_FONT}", "{ICON_FALLBACK_FONT}";
    color: {p.text_muted}; font-size: 26pt; }}
QLabel[role="error"] {{ color: {p.danger}; }}
QLabel[role="success"] {{ color: {p.success}; }}
QLabel[role="banner"] {{ background: {p.accent_soft}; border-radius: 8px; padding: 10px 12px;
    color: {p.text}; }}
QLabel[role="warning-banner"] {{ background: {p.danger_soft}; border-radius: 8px;
    padding: 10px 12px; color: {p.text}; }}
QLabel[role="big-time"] {{ font-size: 24pt; font-weight: 600; }}
QLabel[role="chip"] {{ border-radius: 6px; padding: 3px 9px; font-weight: 600; }}

/* ---------- cards ---------- */
QFrame#Card {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 12px; }}
QFrame#Card QLabel {{ background: transparent; }}
QFrame#SelectableCard {{ background: {p.surface}; border: 1px solid {p.border};
    border-radius: 12px; }}
QFrame#SelectableCard:hover {{ border: 1px solid {p.accent}; }}
QFrame#SelectableCard[selected="true"] {{ border: 2px solid {p.accent};
    background: {p.surface_alt}; }}
QFrame#SelectableCard QLabel {{ background: transparent; }}
QFrame#Divider {{ background: {p.border}; max-height: 1px; min-height: 1px; border: none; }}

/* ---------- buttons ---------- */
QPushButton {{ background: {p.surface_alt}; border: 1px solid {p.border}; border-radius: 8px;
    padding: 7px 14px; }}
QPushButton:hover {{ background: {p.surface_hover}; border-color: {p.accent}; }}
QPushButton:pressed {{ background: {p.border}; }}
QPushButton:disabled {{ color: {p.text_muted}; background: {p.surface_alt};
    border-color: {p.border}; }}
QPushButton:checked {{ background: {p.accent_soft}; border-color: {p.accent};
    color: {p.accent_text}; }}
QPushButton[variant="primary"] {{ background: {p.accent}; border: 1px solid {p.accent};
    color: #ffffff; font-weight: 600; }}
QPushButton[variant="primary"]:hover {{ background: {p.accent_hover}; }}
QPushButton[variant="primary"]:disabled {{ background: {p.surface_hover}; color: {p.text_muted};
    border-color: {p.border}; }}
QPushButton[variant="danger"] {{ color: {p.danger}; }}
QPushButton[variant="danger"]:hover {{ background: {p.danger_soft}; border-color: {p.danger}; }}
QPushButton[variant="danger"]:disabled {{ color: {p.text_muted}; background: {p.surface_alt};
    border-color: {p.border}; }}
QPushButton[variant="ghost"] {{ background: transparent; border: 1px solid transparent; }}
QPushButton[variant="ghost"]:hover {{ background: {p.surface_hover}; border-color: {p.border}; }}
QPushButton[icontext="true"] {{ font-family: "{ICON_FONT}", "{UI_FONT}", "Segoe UI"; }}
QPushButton[iconbutton="true"] {{ font-family: "{ICON_FONT}", "{ICON_FALLBACK_FONT}";
    font-size: 12pt; padding: 6px 9px; min-width: 18px; }}

/* ---------- inputs ---------- */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{ background: {p.surface_alt};
    border: 1px solid {p.border}; border-radius: 7px; padding: 5px 8px; min-height: 20px;
    selection-background-color: {p.accent}; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border: 1px solid {p.accent}; }}
QLineEdit[invalid="true"], QSpinBox[invalid="true"] {{ border: 1px solid {p.danger}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox::down-arrow {{ image: url("{CHEVRON_DOWN}"); width: 12px; height: 12px; }}
QComboBox QAbstractItemView {{ background: {p.surface}; border: 1px solid {p.border};
    selection-background-color: {p.selection}; selection-color: {p.text}; outline: none; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 18px; border: none;
    background: transparent; }}
QSpinBox::up-button:hover, QSpinBox::down-button:hover {{ background: {p.surface_hover}; }}
QSpinBox::up-arrow {{ image: url("{CHEVRON_UP}"); width: 10px; height: 10px; }}
QSpinBox::down-arrow {{ image: url("{CHEVRON_DOWN}"); width: 10px; height: 10px; }}
QCheckBox, QRadioButton {{ spacing: 8px; background: transparent; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 16px; height: 16px; }}
QCheckBox::indicator {{ border: 1px solid {p.text_muted}; border-radius: 4px;
    background: {p.surface_alt}; }}
QCheckBox::indicator:checked {{ background: {p.accent}; border-color: {p.accent};
    image: url("{CHECK_ICON}"); }}
QRadioButton::indicator {{ border: 1px solid {p.text_muted}; border-radius: 9px;
    background: {p.surface_alt}; }}
QRadioButton::indicator:checked {{ border-color: {p.accent};
    background: qradialgradient(cx:0.5, cy:0.5, radius:0.5, fx:0.5, fy:0.5,
        stop:0 #ffffff, stop:0.36 #ffffff, stop:0.42 {p.accent}, stop:1 {p.accent}); }}

/* ---------- tables ---------- */
QTableView, QTableWidget, QListWidget {{ background: {p.surface}; alternate-background-color: {p.surface_alt};
    border: 1px solid {p.border}; border-radius: 8px; gridline-color: {p.border};
    selection-background-color: {p.selection}; selection-color: {p.text}; outline: none; }}
QTableView::item, QTableWidget::item {{ padding: 4px 6px; border: none; }}
QTableView::item:selected, QTableWidget::item:selected {{ background: {p.selection};
    color: {p.text}; }}
QHeaderView::section {{ background: {p.surface_alt}; color: {p.text_secondary}; border: none;
    border-bottom: 1px solid {p.border}; border-right: 1px solid {p.border};
    padding: 6px 8px; font-weight: 600; font-size: 9pt; }}
QTableCornerButton::section {{ background: {p.surface_alt}; border: none; }}
QListWidget::item {{ padding: 6px 8px; border-radius: 6px; }}
QListWidget::item:selected {{ background: {p.selection}; color: {p.text}; }}

/* ---------- misc ---------- */
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p.border}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {p.text_muted}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p.border}; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QSlider::groove:horizontal {{ height: 4px; background: {p.border}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {p.accent}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: {p.accent}; width: 14px; height: 14px;
    margin: -6px 0; border-radius: 7px; }}
QProgressBar {{ background: {p.surface_alt}; border: none; border-radius: 4px; max-height: 8px;
    text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {p.accent}; border-radius: 4px; }}
QGroupBox {{ border: 1px solid {p.border}; border-radius: 10px; margin-top: 14px;
    padding: 12px 10px 10px 10px; font-weight: 600; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; }}
QPlainTextEdit, QTextBrowser {{ background: {p.surface_alt}; border: 1px solid {p.border};
    border-radius: 8px; padding: 6px; }}
QDialog {{ background: {p.surface}; }}

/* ---------- in-app dialogs (gui/dialogs.py) ---------- */
QFrame#DialogCard {{ background: {p.surface}; border: 1px solid {p.border}; border-radius: 14px; }}
QFrame#DialogCard[standalone="true"] {{ border: none; border-radius: 0; }}
QFrame#DialogCard QLabel, QFrame#DialogCard QCheckBox {{ background: transparent; }}
QScrollArea#DialogScroll, QWidget#DialogBody {{ background: {p.surface}; }}
QLabel[role="dialog-title"] {{ font-size: 13pt; font-weight: 600; }}
QLabel[role="dialog-text"] {{ color: {p.text_secondary}; }}
QFrame#DialogCard QPushButton:focus {{ border: 2px solid {p.accent_text}; padding: 6px 13px; }}
QFrame#DialogCard QPushButton[variant="link"]:focus {{ border: none; padding: 2px 0;
    text-decoration: underline; }}
QLabel#Toast {{ background: {p.text}; color: {p.window}; border-radius: 8px;
    padding: 10px 16px; font-weight: 600; }}
"""

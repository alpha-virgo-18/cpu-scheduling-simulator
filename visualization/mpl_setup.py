"""Matplotlib defaults shared by every chart (imported by the drawing modules only).

Kept separate from chart_theme so that importing the colour palette (e.g. for the Qt
style sheet) does not load Matplotlib, which takes over a second.
"""
import matplotlib

# Use the Windows UI font when available; DejaVu Sans (bundled with Matplotlib) otherwise.
matplotlib.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
matplotlib.rcParams["hatch.linewidth"] = 0.8

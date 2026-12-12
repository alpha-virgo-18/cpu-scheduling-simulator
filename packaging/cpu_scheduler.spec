# PyInstaller recipe for the Windows desktop app (one folder, no console window).
# Build with:  venv\Scripts\python.exe packaging\build.py
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent  # noqa: F821 (SPECPATH is provided by PyInstaller)
NAME = "CPU Scheduling Simulator"

# Run-time files. Screenshots (README only) and tests are not shipped.
datas = [(str(path), "assets") for path in (ROOT / "assets").iterdir() if path.is_file()]
datas.append((str(ROOT / "docs" / "User_Manual.pdf"), "docs"))
google_client = ROOT / "config" / "google_oauth_client.json"
if google_client.exists():  # "Continue with Google" for every user of the installed app
    datas.append((str(google_client), "config"))

# Pages are imported by name when first opened (gui/main_window.py), so list them.
hiddenimports = collect_submodules("gui")

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=hiddenimports,
    excludes=["pytest", "_pytest", "tests", "tkinter", "IPython", "matplotlib.tests",
              "numpy.tests", "PyInstaller"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=NAME,
    icon=str(ROOT / "assets" / "app.ico"),
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)

r"""Build the website's copy of the user manual with the "Demo Student" demo account.

Usage (from the project folder, with the app's virtual environment):
    venv\Scripts\python.exe website\scripts\build_manual_copy.py

Uses the app's own manual builder (docs/build_manual.py and reports/manual.py) without
changing it; only the demo account shown in the screenshots differs. Writes
website/public/docs/User_Manual.pdf. The app's docs/User_Manual.pdf is left untouched.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_DIR))

OUTPUT = Path(__file__).resolve().parents[1] / "public" / "docs" / "User_Manual.pdf"


def main() -> int:
    import main as app_main
    from docs import build_manual
    from gui.app_state import AppState
    from reports.manual import build_user_manual

    original_sign_up = AppState.sign_up

    def demo_sign_up(self, display_name, email, *args, **kwargs):
        return original_sign_up(self, "Demo Student", "demo@example.com", *args, **kwargs)

    AppState.sign_up = demo_sign_up
    # Like the installed app: Google client read in place from the project (never copied).
    bundled = PROJECT_DIR / app_main.GOOGLE_CLIENT_FILE
    app_main.google_client_path = lambda settings_path, *a, **k: bundled

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cpu_sim_manual_") as tmp:
        images = build_manual.capture(Path(tmp))
        path = build_user_manual(OUTPUT, images)
    print(f"Wrote {path} ({path.stat().st_size / 1024:.0f} KB) with {len(images)} screenshots.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

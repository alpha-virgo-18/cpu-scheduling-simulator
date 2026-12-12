"""Build the Windows desktop app and its installer.

    venv\\Scripts\\python.exe packaging\\build.py              app folder + Setup.exe
    venv\\Scripts\\python.exe packaging\\build.py --app-only   only the app folder
    venv\\Scripts\\python.exe packaging\\build.py --skip-audit skip the vulnerability check

Needs PyInstaller in the venv (pip install pyinstaller) and, for the installer, Inno Setup 6
(https://jrsoftware.org/isinfo.php). Before building, the installed libraries are checked for
known vulnerabilities with pip-audit (pip install pip-audit), if it is installed. Outputs:
    build\\dist\\CPU Scheduling Simulator\\CPU Scheduling Simulator.exe   (the app folder)
    exports\\installer\\CPU_Scheduling_Simulator_Setup_<version>.exe        (the installer)
    exports\\installer\\CPU_Scheduling_Simulator_Setup_<version>.exe.sha256 (its SHA-256 checksum)
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
APP_DIR = BUILD / "dist" / "CPU Scheduling Simulator"
OUTPUT = ROOT / "exports" / "installer"


def audit_dependencies() -> None:
    """Stop if an installed library has a known vulnerability (pip-audit, online check)."""
    try:
        import pip_audit  # noqa: F401
    except ImportError:
        print("Audit:     skipped (pip-audit is not installed)")
        return
    done = subprocess.run([sys.executable, "-m", "pip_audit", "--progress-spinner", "off"],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")
    report = (done.stdout + done.stderr).strip()
    if done.returncode == 0:
        print("Audit:     no known vulnerabilities in the installed libraries")
    elif "Found" in report and "vulnerabilit" in report:
        raise SystemExit(f"Vulnerable libraries found; update them before releasing:\n{report}")
    else:  # e.g. no internet connection: say so, but do not block the build
        reason = report.splitlines()[-1] if report else f"exit code {done.returncode}"
        print(f"Audit:     could not be completed ({reason})")


def write_checksum(path: Path) -> str:
    """SHA-256 of the installer, saved next to it (users can compare with Get-FileHash)."""
    digest = hashlib.sha256(path.read_bytes()).hexdigest().upper()
    path.with_name(path.name + ".sha256").write_text(f"{digest} *{path.name}\n", encoding="ascii")
    return digest


def build_app() -> Path:
    subprocess.run([sys.executable, "-m", "PyInstaller", str(ROOT / "packaging" / "cpu_scheduler.spec"),
                    "--noconfirm", "--clean", "--distpath", str(BUILD / "dist"),
                    "--workpath", str(BUILD / "work")], check=True, cwd=ROOT)
    exe = APP_DIR / "CPU Scheduling Simulator.exe"
    if not exe.exists():
        raise SystemExit(f"PyInstaller finished but {exe} is missing")
    return exe


def self_test(exe: Path) -> dict:
    """Run the built app's smoke test (temporary data, off-screen window)."""
    import json
    report = BUILD / "selftest.json"
    report.unlink(missing_ok=True)
    code = subprocess.run([str(exe), "--self-test", str(report)], timeout=600).returncode
    result = json.loads(report.read_text(encoding="utf-8")) if report.exists() else {}
    if code != 0 or not result.get("ok"):
        raise SystemExit(f"Self-test of the built app failed:\n{result.get('error', code)}")
    if (ROOT / "config" / "google_oauth_client.json").exists() and not result.get("google_configured"):
        raise SystemExit("Self-test: the built app does not find its Google OAuth client")
    return result


def find_iscc() -> Path | None:
    candidates = [shutil.which("ISCC")]
    for base in (os.environ.get("LOCALAPPDATA", "") + r"\Programs",
                 os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", "")):
        if base:
            candidates.append(str(Path(base) / "Inno Setup 6" / "ISCC.exe"))
    return next((Path(c) for c in candidates if c and Path(c).exists()), None)


def build_installer() -> Path:
    iscc = find_iscc()
    if iscc is None:
        raise SystemExit("Inno Setup 6 (ISCC.exe) not found: install it from "
                         "https://jrsoftware.org/isinfo.php, or use --app-only.")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    subprocess.run([str(iscc), f"/DAppVersion={VERSION}", f"/DSourceDir={APP_DIR}",
                    f"/DOutputDir={OUTPUT}", str(ROOT / "packaging" / "installer.iss")],
                   check=True, cwd=ROOT / "packaging")
    return OUTPUT / f"CPU_Scheduling_Simulator_Setup_{VERSION}.exe"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--app-only", action="store_true", help="skip the installer")
    parser.add_argument("--skip-audit", action="store_true", help="skip the vulnerability check")
    args = parser.parse_args()
    if not args.skip_audit:
        audit_dependencies()
    exe = build_app()
    print(f"App:       {exe}")
    result = self_test(exe)
    print(f"Self-test: passed ({', '.join(result['steps'])}; "
          f"Google sign-in {'configured' if result.get('google_configured') else 'not configured'})")
    if not args.app_only:
        installer = build_installer()
        print(f"Installer: {installer}")
        print(f"SHA-256:   {write_checksum(installer)}")


if __name__ == "__main__":
    main()

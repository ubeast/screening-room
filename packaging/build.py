"""Build the desktop app for this computer, check it, and zip it for download.

    uv run --group app python packaging/build.py

Result in output/ (git-ignored):
    output/dist/Screening Room.app          Mac (or output/dist/Screening Room/ on Windows/Linux)
    output/Screening-Room-<version>-<platform>.zip   what goes on the GitHub Release

GitHub Actions runs this on a Windows, an Apple-chip Mac and an Intel Mac
runner (.github/workflows/release.yml), so no Windows PC is needed.
"""

import os
import platform
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

from make_icon import make_icon  # same folder; Python puts the script's folder on the path

ROOT: Path = Path(__file__).resolve().parents[1]
OUTPUT: Path = ROOT / "output"
DIST: Path = OUTPUT / "dist"
WORK: Path = OUTPUT / "build"
SPEC: Path = ROOT / "packaging" / "screening-room.spec"
APP_NAME: str = "Screening Room"
# Must match config.HOME_ENV_VAR: points the self-test at a throwaway folder
# so checking the app never touches anyone's real Documents/Screening Room.
HOME_ENV_VAR: str = "SCREENING_ROOM_HOME"
SELF_TEST_TIMEOUT_S: int = 120


def platform_label() -> str:
    """Name for the download, e.g. mac-apple-silicon, mac-intel, windows."""
    machine = platform.machine().lower()
    if sys.platform == "darwin":
        return "mac-apple-silicon" if machine == "arm64" else "mac-intel"
    if sys.platform == "win32":
        return "windows"
    return f"linux-{machine}"


def built_paths() -> tuple[Path, Path]:
    """(what to zip, the executable inside it) for this platform."""
    if sys.platform == "darwin":
        app = DIST / f"{APP_NAME}.app"
        return app, app / "Contents" / "MacOS" / APP_NAME
    folder = DIST / APP_NAME
    exe = folder / (f"{APP_NAME}.exe" if sys.platform == "win32" else APP_NAME)
    return folder, exe


def self_test(exe: Path) -> None:
    """Run the built app's --self-test in an empty data folder; stop on failure."""
    with tempfile.TemporaryDirectory() as home:
        env = {**os.environ, HOME_ENV_VAR: home}
        result = subprocess.run([str(exe), "--self-test"], env=env, timeout=SELF_TEST_TIMEOUT_S, check=False)
    if result.returncode != 0:
        sys.exit(f"Self-test failed (exit code {result.returncode}): the app is broken, not uploading it.")
    print("Self-test passed: the app set up a data folder and served the catalog.")


def zip_app(target: Path, version: str) -> Path:
    """Zip the app. On a Mac, ditto keeps the .app's symlinks and attributes intact."""
    dest = OUTPUT / f"Screening-Room-{version}-{platform_label()}.zip"
    dest.unlink(missing_ok=True)
    if sys.platform == "darwin":
        subprocess.run(["ditto", "-c", "-k", "--keepParent", str(target), str(dest)], check=True)
    else:
        shutil.make_archive(str(dest.with_suffix("")), "zip", root_dir=target.parent, base_dir=target.name)
    return dest


def check_tkinter() -> None:
    """Stop early if this Python has no tkinter: the app's window needs it.

    Some Pythons (e.g. the one on GitHub's macOS runners) leave it out. uv's
    own builds include it: set UV_PYTHON_PREFERENCE=only-managed.
    """
    try:
        import tkinter  # noqa: F401
    except ImportError:
        sys.exit(f"This Python ({sys.executable}) has no tkinter, which the app's window needs.\n"
                 "Use uv's own Python: UV_PYTHON_PREFERENCE=only-managed uv run --group app python packaging/build.py")


def main() -> None:
    check_tkinter()
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    make_icon(OUTPUT / "icon.png")
    subprocess.run(
        [sys.executable, "-m", "PyInstaller", str(SPEC), "--noconfirm", "--clean",
         "--distpath", str(DIST), "--workpath", str(WORK)],
        cwd=ROOT, check=True,
    )
    target, exe = built_paths()
    self_test(exe)
    print(f"Built {target}\nDownload: {zip_app(target, version)}")


if __name__ == "__main__":
    main()

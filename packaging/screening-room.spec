# PyInstaller recipe for the desktop app. Run it through build.py, not directly
# (build.py draws the icon first and checks the result).
#
# Builds for the computer it runs on: a Mac .app on a Mac (Apple chip or
# Intel, whichever the Mac is), a folder with Screening Room.exe on Windows.
# A single Mac app for both chips ("universal2") isn't possible here: Pillow
# publishes separate wheels per chip, so GitHub Actions builds one of each.
#
# This file is Python run by PyInstaller, which supplies Analysis, PYZ, EXE,
# COLLECT, BUNDLE and SPECPATH.

import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(SPECPATH).parent  # noqa: F821  # SPECPATH comes from PyInstaller
APP_NAME = "Screening Room"
BUNDLE_ID = "io.github.ubeast.screening-room"
VERSION = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
ICON = ROOT / "output" / "icon.png"

# Only files tracked by git go into the app: the sample shelf and the page,
# never local caches, a .env with keys, or anything else lying around.
# pyproject.toml: config.py reads the app's version from it.
tracked = subprocess.run(
    ["git", "ls-files", "site", "data", "packaging/READ ME.txt", ".env.example", "pyproject.toml"],
    cwd=ROOT, check=True, capture_output=True, text=True,
).stdout.splitlines()
datas = [(str(ROOT / f), str(Path(f).parent)) for f in tracked]

a = Analysis(  # noqa: F821
    [str(ROOT / "packaging" / "launch.py")],
    pathex=[str(ROOT / "src")],
    datas=datas,
    noarchive=False,
)
pyz = PYZ(a.pure)  # noqa: F821
exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    console=False,  # the app has its own window; no black terminal on Windows
    icon=str(ICON),
)
coll = COLLECT(exe, a.binaries, a.datas, name=APP_NAME)  # noqa: F821

if sys.platform == "darwin":
    app = BUNDLE(  # noqa: F821
        coll,
        name=f"{APP_NAME}.app",
        icon=str(ICON),
        bundle_identifier=BUNDLE_ID,
        version=VERSION,
        info_plist={
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
            "NSHighResolutionCapable": True,
        },
    )

"""Draw the app icon (a disc on the catalog's dark background) as a PNG.

Run by build.py; PyInstaller turns the PNG into the Mac .icns and the Windows
.ico itself. Drawn in code rather than kept as a binary so it's easy to tweak
and needs no design tool. Colours are the page's own (--bg, --accent, --ink
in site/styles.css).
"""

from pathlib import Path

from PIL import Image, ImageDraw

SIZE: int = 1024
BG: str = "#060608"
ACCENT: str = "#d4a873"
DEEP: str = "#1a130c"
INK: str = "#f3eee6"
# Rounded-square margin and corner, roughly as macOS draws app icons.
MARGIN: int = 100
CORNER: int = 180


def make_icon(dest: Path) -> Path:
    """Write the icon to dest and return it."""
    img = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((MARGIN, MARGIN, SIZE - MARGIN, SIZE - MARGIN), CORNER, fill=BG)
    c = SIZE // 2
    for r, colour in ((330, ACCENT), (300, DEEP), (190, ACCENT), (110, BG), (60, INK), (30, BG)):
        d.ellipse((c - r, c - r, c + r, c + r), fill=colour)
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    return dest


if __name__ == "__main__":
    print(make_icon(Path(__file__).resolve().parents[1] / "output" / "icon.png"))

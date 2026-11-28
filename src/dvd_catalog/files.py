"""Reading and writing the pipeline's data files: always UTF-8, always atomic.

Two problems this module exists to prevent:

  * Encoding. Without an explicit encoding, Python uses the OS default,
    which is cp1252 on Windows. The JSON is written with ensure_ascii=False
    (names like "Erich von Stroheim" or "Maria de Medeiros" stay readable),
    so a cp1252 write of a name it can't encode crashes the build.
  * Half-written files. lookup.py and enrich.py save after every film so an
    interrupted build keeps its progress. A plain write_text that is cut off
    by Ctrl+C or a crash leaves truncated JSON, and the next build then dies
    on a JSONDecodeError. Writing to a temporary file in the same folder and
    renaming it over the original is atomic: readers see the old file or the
    new one, never half of one.
"""

import json
import os
import tempfile
from pathlib import Path
from typing import Any

ENCODING: str = "utf-8"


def read_text(path: Path) -> str:
    """The file's text, decoded as UTF-8."""
    return path.read_text(encoding=ENCODING)


def read_json(path: Path, default: Any) -> Any:
    """Parsed JSON file, or `default` if it doesn't exist yet."""
    return json.loads(read_text(path)) if path.exists() else default


def write_bytes(path: Path, data: bytes) -> None:
    """Replace `path` with `data` atomically (temp file + rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        # mkstemp makes the file owner-only (0600); keep the old file's
        # permissions, or ordinary ones, so a web server can still read site/.
        os.chmod(tmp, path.stat().st_mode & 0o777 if path.exists() else 0o644)
        os.replace(tmp, path)
    except BaseException:
        # Includes KeyboardInterrupt: never leave the temp file behind.
        Path(tmp).unlink(missing_ok=True)
        raise


def write_text(path: Path, text: str) -> None:
    """Replace `path` with `text` (UTF-8) atomically."""
    write_bytes(path, text.encode(ENCODING))


def write_json(path: Path, data: Any, *, indent: int | None = 2, sort_keys: bool = False) -> None:
    """Write `data` as UTF-8 JSON (non-ASCII kept readable), atomically."""
    write_text(path, json.dumps(data, indent=indent, ensure_ascii=False, sort_keys=sort_keys))

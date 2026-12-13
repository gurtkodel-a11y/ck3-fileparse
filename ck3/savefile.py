"""
ck3.savefile
~~~~~~~~~~~~
Locate and read CK3 save files without a separate extraction step.

Handles the three inputs we meet in practice:
  * a live ``.ck3`` (SAV0 header + embedded ZIP, or an old bare ZIP) with a
    plaintext ``gamestate``
  * an already-extracted plaintext ``.txt``
  * a gzip'd plaintext fixture (``.txt.gz`` / ``.gz``) from tests/slice_fixture.py

Ironman/binary saves (gamestate starting with SAV0 / U1\\x01 / U1\\x00) are
rejected: they need ck3-melt.
"""

from __future__ import annotations

import gzip
import io
import zipfile
from pathlib import Path

DEFAULT_SAVES_DIR = Path.home() / "Documents" / "Paradox Interactive" / "Crusader Kings III" / "save games"

_BINARY_MAGIC = (b"SAV0", b"U1\x01", b"U1\x00")


class SaveError(Exception):
    """The file could not be read as a plaintext CK3 gamestate."""


def _gamestate_bytes(data: bytes) -> bytes | None:
    """Plaintext gamestate bytes from a .ck3 file's contents, or None."""
    if data[:2] == b"PK":
        blob = data
    elif data[:4] == b"SAV0":
        offset = data.find(b"PK\x03\x04")
        if offset == -1:
            return None
        blob = data[offset:]
    else:
        return None
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            if "gamestate" not in zf.namelist():
                return None
            raw = zf.read("gamestate")
    except zipfile.BadZipFile:
        return None
    if any(raw.startswith(m) for m in _BINARY_MAGIC):
        return None            # ironman / binary
    return raw


def read_gamestate_text(path: Path) -> str:
    """Return the plaintext gamestate for a .ck3, .txt or .gz path."""
    path = Path(path)
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8", errors="ignore") as fh:
            return fh.read()
    if path.suffix.lower() == ".ck3":
        raw = _gamestate_bytes(path.read_bytes())
        if raw is None:
            raise SaveError(f"{path.name}: not a plaintext save (ironman/binary needs ck3-melt)")
        return raw.decode("utf-8", errors="replace")
    return path.read_text(encoding="utf-8", errors="ignore")


def list_saves(saves_dir: Path = DEFAULT_SAVES_DIR) -> list[Path]:
    """All .ck3 files, newest first."""
    return sorted(Path(saves_dir).glob("*.ck3"), key=lambda p: p.stat().st_mtime, reverse=True)


def find_latest_save(saves_dir: Path = DEFAULT_SAVES_DIR, *, skip_autosaves: bool = False) -> Path:
    """Newest .ck3 whose gamestate is readable plaintext."""
    saves_dir = Path(saves_dir)
    if not saves_dir.exists():
        raise SaveError(f"Saves directory not found: {saves_dir}")
    for cand in list_saves(saves_dir):
        if skip_autosaves and cand.stem.startswith("autosave"):
            continue
        if _gamestate_bytes(cand.read_bytes()) is not None:
            return cand
    raise SaveError(f"No plaintext .ck3 save found in {saves_dir}")

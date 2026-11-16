"""Local history: every save keeps a copy of the file in the app data folder, so you can go back without git.
Copies live in <app data>/history/<hash of the path>/<timestamp>.txt; only the newest MAX per file are kept."""
import hashlib
import os
import time
from pathlib import Path

MAX = 50                       # copies per file
MAX_SIZE = 2_000_000           # bytes: bigger files are not snapshotted


def history_dir():
    folder = os.environ.get("BYTEBELLCODE_SETTINGS_DIR")
    if folder:
        return Path(folder) / "history"
    from PyQt6.QtCore import QStandardPaths
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(base or Path.home() / ".bytebellcode") / "history"


def _folder(path):
    key = hashlib.sha1(str(Path(path).resolve()).encode("utf-8", "replace")).hexdigest()[:16]
    return history_dir() / key


def snapshot(path, text, now=None):
    """Keep a copy of text as saved for path. Returns the copy's path, or None (too big, same as the last copy, or no write access)."""
    if len(text) > MAX_SIZE:
        return None
    folder = _folder(path)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        existing = sorted(folder.glob("*.txt"))
        if existing and existing[-1].read_text(encoding="utf-8", errors="replace") == text:
            return None
        stamp = int((now if now is not None else time.time()) * 1000)
        if existing and existing[-1].stem >= f"{stamp:015d}":      # two saves in the same millisecond keep order
            stamp = int(existing[-1].stem) + 1
        target = folder / f"{stamp:015d}.txt"
        target.write_text(text, encoding="utf-8", newline="\n")
        existing.append(target)
        for old in existing[:-MAX]:
            old.unlink(missing_ok=True)
        return target
    except OSError:
        return None


def versions(path):
    """[(timestamp seconds, copy path)] newest first."""
    folder = _folder(path)
    if not folder.is_dir():
        return []
    return [(int(p.stem) / 1000, p) for p in sorted(folder.glob("*.txt"), reverse=True)]


def read(copy):
    return Path(copy).read_text(encoding="utf-8", errors="replace")


def label(stamp, text_now, text_then):
    """A line for a list: 2026-11-16 14:03   (+3 -1 lines)."""
    added = removed = 0
    import difflib
    for tag, a1, a2, b1, b2 in difflib.SequenceMatcher(None, text_then.split("\n"), text_now.split("\n"), autojunk=False).get_opcodes():
        if tag in ("replace", "delete"):
            removed += a2 - a1
        if tag in ("replace", "insert"):
            added += b2 - b1
    return f"{time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(stamp))}    (+{added} -{removed})"

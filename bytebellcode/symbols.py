"""Symbols of a whole project (Ctrl+T): functions and classes of every source file, found with the outline patterns."""
import os
from pathlib import Path

from . import highlight, outline
from .palette import fuzzy
from .searchpanel import SKIP_DIRS

MAX_FILE = 400_000


def project_symbols(root, limit=6000):
    """List of (label, (path, line)) for the folder; label is "name  kind  relative/path:line"."""
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(files):
            path = Path(folder) / name
            language = highlight.language_for(path)
            if language not in outline.PATTERNS:
                continue
            try:
                if path.stat().st_size > MAX_FILE:
                    continue
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            rel = os.path.relpath(path, root)
            for number, kind, symbol, _depth in outline.symbols(text, language):
                found.append((f"{symbol}   {kind}   {rel}:{number}", (str(path), number)))
                if len(found) >= limit:
                    return found
    return found


def search(entries, query, limit=50):
    """The entries that match the query, best first (the same fuzzy matching as the command palette)."""
    scored = []
    for label, value in entries:
        s = fuzzy(query, label.split("   ")[0])
        if s is not None:
            scored.append((s, label, value))
    scored.sort(key=lambda x: -x[0])
    return [(label, value) for _s, label, value in scored[:limit]]

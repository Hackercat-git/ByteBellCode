"""The committed version (HEAD) of a file, so the editor can show what changed since the last commit."""
import os
import subprocess
from pathlib import Path

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def head_text(path):
    """Text of the file as in the last commit, or None (not in a git repository, not tracked, git missing)."""
    if not path:
        return None
    p = Path(path)
    try:
        out = subprocess.run(["git", "show", f"HEAD:./{p.name}"], cwd=str(p.parent), capture_output=True,
                             timeout=5, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    if out.returncode != 0:
        return None
    return out.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n")

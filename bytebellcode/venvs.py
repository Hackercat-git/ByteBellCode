"""Find Python environments: virtual environments in the project folder, and the Pythons on this computer."""
import os
import shutil
from pathlib import Path

VENV_NAMES = (".venv", "venv", "env", ".env", "virtualenv")


def venv_python(folder):
    """Path to the python executable of a virtual environment folder, or None when it is not one."""
    root = Path(folder)
    if not (root / "pyvenv.cfg").is_file():
        return None
    for rel in (("Scripts", "python.exe"), ("bin", "python3"), ("bin", "python")):
        candidate = root.joinpath(*rel)
        if candidate.is_file():
            return str(candidate)
    return None


def project_venvs(folder, depth=1):
    """[(label, python path)] for virtual environments directly inside the folder (and one level down)."""
    found = []
    root = Path(folder)
    if not root.is_dir():
        return found
    names = [root / n for n in VENV_NAMES]
    if depth:
        try:
            names += [p for p in sorted(root.iterdir()) if p.is_dir() and not p.name.startswith(".") and p.name not in VENV_NAMES]
        except OSError:
            pass
    seen = set()
    for candidate in names:
        python = venv_python(candidate)
        if python and python not in seen:
            seen.add(python)
            found.append((f"{candidate.relative_to(root)} (venv)", python))
    return found


def system_pythons():
    """[(label, python path)] for the Python 3 interpreters on PATH."""
    found, seen = [], set()
    for name in ("python3", "python", "py"):
        path = shutil.which(name)
        if path and os.path.realpath(path) not in seen and "WindowsApps" not in path:
            seen.add(os.path.realpath(path))
            found.append((path, path))
    return found


def choices(folder):
    return project_venvs(folder) + system_pythons()

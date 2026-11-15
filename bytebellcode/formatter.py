"""Format a file: use the language's own formatter when it is installed, otherwise tidy whitespace (trailing spaces, final newline)."""
import json
import shutil
import subprocess
import sys

from . import runner

_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def tidy(text):
    """Always available: no trailing spaces, tabs-only indent kept, exactly one newline at the end."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    return "\n".join(lines).rstrip("\n") + "\n"


def _run(argv, text, cwd=None):
    try:
        out = subprocess.run(argv, input=text, capture_output=True, text=True, encoding="utf-8", timeout=30,
                             cwd=cwd, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 and out.stdout.strip() else None


def _python_formatters(path):
    py = runner.find_python()
    options = []
    if shutil.which("ruff"):
        options.append(("ruff", ["ruff", "format", "--stdin-filename", path or "x.py", "-"]))
    if shutil.which("black"):
        options.append(("black", ["black", "-q", "-"]))
    if py:
        options.append(("ruff", [py, "-m", "ruff", "format", "--stdin-filename", path or "x.py", "-"]))
        options.append(("black", [py, "-m", "black", "-q", "-"]))
    return options


def _others(language, path):
    if language == "go":
        return [("gofmt", ["gofmt"])] if shutil.which("gofmt") else []
    if language == "rust":
        return [("rustfmt", ["rustfmt", "--emit", "stdout", "--edition", "2021"])] if shutil.which("rustfmt") else []
    if language in ("c", "java"):
        return [("clang-format", ["clang-format", f"--assume-filename={path or 'x.c'}"])] if shutil.which("clang-format") else []
    if language == "javascript" or (path or "").lower().endswith((".html", ".css", ".json", ".md", ".yml", ".yaml")):
        found = shutil.which("prettier")
        return [("prettier", [found, "--stdin-filepath", path or "x.js"])] if found else []
    return []


def format_text(text, language, path=None):
    """Return (new text, name of the tool used). Never raises; falls back to plain tidying."""
    if language == "json":
        try:
            return json.dumps(json.loads(text), indent=2, ensure_ascii=False) + "\n", "json"
        except ValueError:
            return tidy(text), "tidy"
    options = _python_formatters(path) if language == "python" else _others(language, path)
    for name, argv in options:
        result = _run(argv, text)
        if result is not None:
            return result, name
    return tidy(text), "tidy"

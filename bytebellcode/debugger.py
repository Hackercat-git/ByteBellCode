"""Helpers for the Python debugger (pdb): read where it stopped, and the commands that ask for the variables."""
import json
import re

# pdb prints "> /path/to/file.py(12)function()" every time it stops
_STOP = re.compile(r"^> (.+?)\((\d+)\)([^\n]*)", re.M)
_PROMPT = "(Pdb) "
VARS_MARK = "@@VARS "
# one line, runs inside the stopped program: prints its simple variables as JSON after the marker
VARS_COMMAND = ('!import json as __bbj; print("@@VARS " + __bbj.dumps({k: repr(v)[:200] for k, v in locals().items() '
                'if not k.startswith("__") and type(v).__name__ not in ("module", "function", "type")}))')


def last_stop(text):
    """(file, line) of the last place pdb reported in text, or None."""
    found = _STOP.findall(text.replace(_PROMPT, "").replace(chr(13), ""))
    if not found:
        return None
    path, line, _rest = found[-1]
    return path, int(line)


def split_output(text):
    """Separate what the user should see from the variables line. Returns (visible text, variables dict or None)."""
    variables = None
    visible = []
    for line in text.split("\n"):
        stripped = line.replace(_PROMPT, "")
        if VARS_MARK in stripped:
            try:
                variables = json.loads(stripped.split(VARS_MARK, 1)[1])
            except ValueError:
                pass
            continue
        visible.append(line)
    return "\n".join(visible), variables


def breakpoint_commands(path, lines):
    """pdb commands that set a breakpoint on every line (path with forward slashes: pdb is fine with them on Windows too)."""
    return [f"b {str(path).replace(chr(92), '/')}:{n}" for n in sorted(lines)]

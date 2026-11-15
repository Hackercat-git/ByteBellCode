"""Spots files and text that look like secrets (passwords, keys, tokens), so they are not saved or committed by accident.
Heuristics only: a warning, never a block. Nothing is sent anywhere."""
import fnmatch
import re
from pathlib import Path

RISKY_NAMES = [".env", ".env.*", "*.key", "*.pem", "*.p12", "*.pfx", "*.vault", "*credentials*.json", "id_rsa", "id_ed25519",
               "*.kdbx", "secrets.*", ".netrc", "*.ovpn"]

PATTERNS = [
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY")),
    ("AWS access key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b")),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("API key (sk-)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("Discord webhook", re.compile(r"https://(?:ptb\.|canary\.)?discord(?:app)?\.com/api/webhooks/\d+/[\w-]+")),
    ("password in code", re.compile(r"""(?i)\b(?:password|passwd|pwd|secret|api[_-]?key|token)\b\s*[:=]\s*["'][^"'\s]{6,}["']""")),
]

# values that are obviously placeholders
PLACEHOLDER = re.compile(r"(?i)(example|changeme|your[_-]?|xxxx|<.*>|\*{3,}|placeholder|dummy|test)")


def risky_filenames(paths):
    """Paths whose file name matches RISKY_NAMES (the example/template files .env.example and *.sample are fine)."""
    found = []
    for p in paths:
        name = Path(p).name
        if name.endswith((".example", ".sample", ".template")):
            continue
        if any(fnmatch.fnmatch(name.lower(), pat) for pat in RISKY_NAMES):
            found.append(p)
    return found


def scan_text(text, max_hits=5):
    """[(line number, what it looks like)] for lines that seem to contain a secret."""
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        for label, rx in PATTERNS:
            m = rx.search(line)
            if m and not (label == "password in code" and PLACEHOLDER.search(m.group(0))):
                hits.append((number, label))
                break
        if len(hits) >= max_hits:
            break
    return hits


def scan_history(folder, max_commits=400, max_hits=50):
    """Look through the added lines of the last commits of a Git repository.
    Returns [(commit (short), file, what it looks like)]: only lines that were added, each place once. Reads only, sends nothing."""
    import subprocess
    import sys
    flags = 0x08000000 if sys.platform == "win32" else 0
    try:
        out = subprocess.run(["git", "-C", str(folder), "log", "-p", "--all", "-n", str(max_commits), "--no-color",
                              "--format=commit %h", "--no-ext-diff", "-U0"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120, creationflags=flags)
    except (OSError, subprocess.SubprocessError):
        return []
    if out.returncode != 0:
        return []
    hits, seen = [], set()
    commit = path = ""
    for line in out.stdout.splitlines():
        if line.startswith("commit "):
            commit = line[7:].strip()
        elif line.startswith("+++ b/"):
            path = line[6:]
        elif line.startswith("+") and not line.startswith("+++"):
            for label, rx in PATTERNS:
                m = rx.search(line)
                if m and not (label == "password in code" and PLACEHOLDER.search(m.group(0))):
                    key = (path, label, m.group(0))
                    if key not in seen:
                        seen.add(key)
                        hits.append((commit, path, label))
                    break
        if len(hits) >= max_hits:
            break
    return hits

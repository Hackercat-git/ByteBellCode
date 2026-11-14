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

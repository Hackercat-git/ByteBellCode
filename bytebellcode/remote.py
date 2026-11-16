"""Remote files over SSH: list, open and save files on a server (a homelab box, a CTF machine) with the ssh and scp that come with
Windows 10+, macOS and Linux. No extra libraries, no passwords stored: keys and ssh-agent do the login (BatchMode, so it never hangs on a prompt).

Hosts are what you would type: user@host or a name from ~/.ssh/config, optionally user@host:2222. A remote path is shown as ssh://host/path."""
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "-o", "StrictHostKeyChecking=accept-new"]
FLAGS = 0x08000000 if sys.platform == "win32" else 0
HOST_RE = re.compile(r"^(?:[\w.-]+@)?[\w.-]+(?::\d{1,5})?$")


class RemoteError(Exception):
    pass


def available():
    return shutil.which("ssh") is not None and shutil.which("scp") is not None


def split_host(host):
    """'user@box:2222' -> ('user@box', '2222'); no port gives None."""
    if not HOST_RE.match(host or ""):
        raise RemoteError("Not a valid host")
    if ":" in host:
        name, port = host.rsplit(":", 1)
        return name, port
    return host, None


def url(host, path):
    return f"ssh://{host}{path if path.startswith('/') else '/' + path}"


def parse_url(text):
    """'ssh://user@box:22/home/me/a.py' -> ('user@box:22', '/home/me/a.py'), or None."""
    m = re.match(r"^ssh://([^/]+)(/.*)$", text or "")
    return (m.group(1), m.group(2)) if m else None


def _ssh(host, remote_command, timeout=20, input_bytes=None):
    name, port = split_host(host)
    argv = ["ssh", *SSH_OPTS] + (["-p", port] if port else []) + [name, remote_command]
    try:
        run = subprocess.run(argv, capture_output=True, timeout=timeout, input=input_bytes, creationflags=FLAGS)
    except subprocess.TimeoutExpired as e:
        raise RemoteError("Timed out") from e
    except OSError as e:
        raise RemoteError(str(e)) from e
    if run.returncode != 0:
        raise RemoteError(run.stderr.decode("utf-8", "replace").strip() or f"ssh exit {run.returncode}")
    return run.stdout


def listing(host, path="."):
    """[(name, is_dir)] of a remote folder, folders first. Also returns the absolute path as the first value: (cwd, entries)."""
    out = _ssh(host, f"cd {shlex.quote(path)} && pwd && ls -1Ap").decode("utf-8", "replace").split("\n")
    cwd = out[0].strip()
    entries = []
    for line in out[1:]:
        if not line.strip():
            continue
        is_dir = line.endswith("/")
        entries.append((line.rstrip("/"), is_dir))
    entries.sort(key=lambda e: (not e[1], e[0].lower()))
    return cwd, entries


def read(host, path, limit=5_000_000):
    data = _ssh(host, f"head -c {limit + 1} {shlex.quote(path)}", timeout=60)
    if len(data) > limit:
        raise RemoteError("File is too big to edit remotely")
    return data.decode("utf-8", "replace")


def write(host, path, text):
    """Replace a remote file with text (written to a temp name first, then moved, so a broken connection never leaves half a file)."""
    tmp = path + ".bbc-tmp"
    _ssh(host, f"cat > {shlex.quote(tmp)} && mv {shlex.quote(tmp)} {shlex.quote(path)}", timeout=60,
         input_bytes=text.replace("\r\n", "\n").encode("utf-8"))


def run_command(host, command, timeout=60):
    """Output of a command on the server (for running a script there)."""
    return _ssh(host, command, timeout=timeout).decode("utf-8", "replace")


def cache_path(host, path):
    """Where a local copy of a remote file lives (the editor needs a real path to highlight it and for its tab name)."""
    safe_host = re.sub(r"[^\w.-]", "_", host)
    return Path(tempfile.gettempdir()) / "bytebellcode-remote" / safe_host / path.lstrip("/").replace("/", posixpath.sep)

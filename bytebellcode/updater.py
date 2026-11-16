"""Update check: asks the GitHub releases API once a week whether a newer version exists, and tells you where to get it.
It only reads a public version number: it never sends anything about you, never downloads or installs by itself, and is off until
you turn it on (Help > Check for updates always works). The repo can be private: then the check says it cannot see releases."""
import json
import re
import time
import urllib.error
import urllib.request

from . import __version__

REPO = "Hackercat-git/ByteBellCode"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
PAGE = f"https://github.com/{REPO}/releases/latest"
INTERVAL = 7 * 24 * 3600


def parse(version):
    """'v0.8.1' -> (0, 8, 1); anything else is (0,)."""
    nums = re.findall(r"\d+", (version or "").split("-")[0])
    return tuple(int(n) for n in nums) or (0,)


def is_newer(latest, current=__version__):
    return parse(latest) > parse(current)


def due(last_check, now=None, interval=INTERVAL):
    return (now if now is not None else time.time()) - (last_check or 0) >= interval


def fetch_latest(opener=None, timeout=6):
    """(tag, page url) of the latest release, or raises OSError (no network, private repo, rate limit)."""
    request = urllib.request.Request(API, headers={"Accept": "application/vnd.github+json", "User-Agent": "ByteBellCode-updatecheck"})
    try:
        with (opener or urllib.request.urlopen)(request, timeout=timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, ValueError, TimeoutError) as e:
        raise OSError(str(e)) from e
    return str(data.get("tag_name", "")), str(data.get("html_url", PAGE))


def check(opener=None):
    """('newer', tag, url) / ('current', tag, url) / ('unknown', reason, PAGE)."""
    try:
        tag, link = fetch_latest(opener)
    except OSError as e:
        return "unknown", str(e), PAGE
    return ("newer" if is_newer(tag) else "current"), tag, link

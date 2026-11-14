import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from bytebellcode import i18n  # noqa: E402


@pytest.fixture(scope="session")
def qapp():
    app = QApplication.instance() or QApplication([])
    yield app


@pytest.fixture(autouse=True)
def isolated_settings(tmp_path, monkeypatch):
    """Every test gets its own empty settings file, so sessions and options never leak between tests (or into yours)."""
    monkeypatch.setenv("BYTEBELLCODE_SETTINGS_DIR", str(tmp_path))
    yield


@pytest.fixture(autouse=True)
def english():
    i18n.set_dutch(False)
    yield
    i18n.set_dutch(None)


def wait_for(app, condition, timeout=20):
    end = time.time() + timeout
    while time.time() < end:
        app.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    return False

"""Search in all files of the open folder."""
import os
import re
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget

from .i18n import tr

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".idea", ".vscode", ".mypy_cache", ".pytest_cache"}
MAX_FILE = 1_000_000


def search_files(root, query, case=False, regex=False, limit=1000, should_stop=lambda: False):
    """Yield (path, line number, line text). Skips build/cache folders, binary files and files over 1 MB."""
    if not query:
        return
    flags = 0 if case else re.IGNORECASE
    try:
        rx = re.compile(query if regex else re.escape(query), flags)
    except re.error:
        return
    count = 0
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if should_stop():
                return
            path = Path(folder) / name
            try:
                if path.stat().st_size > MAX_FILE:
                    continue
                data = path.read_bytes()
            except OSError:
                continue
            if b"\0" in data[:2048]:
                continue
            for number, line in enumerate(data.decode("utf-8", errors="replace").splitlines(), 1):
                if rx.search(line):
                    yield path, number, line.strip()[:200]
                    count += 1
                    if count >= limit:
                        return


class SearchThread(QThread):
    found = pyqtSignal(str, int, str)

    def __init__(self, root, query, case, regex):
        super().__init__()
        self.args = (root, query, case, regex)
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        root, query, case, regex = self.args
        for path, number, text in search_files(root, query, case, regex, should_stop=lambda: self._stop):
            self.found.emit(str(path), number, text)


class SearchPanel(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.root = None
        self.thread = None
        self.query = QLineEdit()
        self.query.setPlaceholderText(tr("Search in all files"))
        self.case = QCheckBox(tr("Match case"))
        self.regex = QCheckBox(tr("Regex"))
        self.status = QLabel("")
        self.status.setObjectName("sub")
        self.results = QListWidget()
        top = QHBoxLayout()
        top.addWidget(self.query, 1)
        top.addWidget(self.case)
        top.addWidget(self.regex)
        box = QVBoxLayout(self)
        box.addLayout(top)
        box.addWidget(self.status)
        box.addWidget(self.results, 1)
        self.query.returnPressed.connect(self.start)
        self.results.itemActivated.connect(self.open_result)

    def set_root(self, folder):
        self.root = folder

    def focus_query(self):
        self.query.setFocus()
        self.query.selectAll()

    def start(self):
        if self.thread is not None:
            self.thread.stop()
            self.thread.wait(2000)
        self.results.clear()
        text = self.query.text()
        if not text or not self.root:
            self.status.setText("")
            return
        self.status.setText(tr("Searching..."))
        self.thread = SearchThread(self.root, text, self.case.isChecked(), self.regex.isChecked())
        self.thread.found.connect(self.add_result)
        self.thread.finished.connect(self.finished)
        self.thread.start()

    def add_result(self, path, number, text):
        try:
            shown = os.path.relpath(path, self.root)
        except ValueError:
            shown = path
        item = QListWidgetItem(f"{shown}:{number}:  {text}")
        item.setData(256, (path, number))
        self.results.addItem(item)

    def finished(self):
        n = self.results.count()
        self.status.setText(tr("{n} results").format(n=n) if n else tr("No matches"))

    def open_result(self, item):
        path, number = item.data(256)
        self.window.open_at(path, number)

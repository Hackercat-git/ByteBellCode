"""Search in all files of the open folder."""
import os
import re
from pathlib import Path

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox,
                             QPushButton, QVBoxLayout, QWidget)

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


def replace_in_files(root, query, replacement, case=False, regex=False, skip=()):
    """Replace in every text file under root. Returns (changed files, replacements, skipped paths).
    Files in skip (for example open with unsaved edits) are left alone and listed in skipped."""
    flags = 0 if case else re.IGNORECASE
    try:
        rx = re.compile(query if regex else re.escape(query), flags)
    except re.error:
        return [], 0, []
    skip = {os.path.normcase(os.path.abspath(p)) for p in skip}
    changed, total, skipped = [], 0, []
    paths = {p for p, _n, _t in search_files(root, query, case, regex, limit=10 ** 9)}
    for path in sorted(paths):
        if os.path.normcase(os.path.abspath(path)) in skip:
            skipped.append(str(path))
            continue
        try:
            text = Path(path).read_bytes().decode("utf-8")
        except (OSError, UnicodeDecodeError):
            skipped.append(str(path))
            continue
        try:
            new, count = rx.subn((lambda _m: replacement) if not regex else replacement, text)
        except re.error:
            skipped.append(str(path))
            continue
        if count and new != text:
            Path(path).write_bytes(new.encode("utf-8"))
            changed.append(str(path))
            total += count
    return changed, total, skipped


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
        self.replacement = QLineEdit()
        self.replacement.setPlaceholderText(tr("Replace with"))
        self.replace_button = QPushButton(tr("Replace in all files"))
        self.replace_button.clicked.connect(self.replace_all)
        second = QHBoxLayout()
        second.addWidget(self.replacement, 1)
        second.addWidget(self.replace_button)
        box = QVBoxLayout(self)
        box.addLayout(top)
        box.addLayout(second)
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

    def replace_all(self, confirm=True):
        """Replace the search text in all files after asking. Open files with unsaved changes are skipped."""
        text = self.query.text()
        if not text or not self.root:
            return None
        if confirm and QMessageBox.question(
                self, "ByteBell Code",
                tr("Replace \"{a}\" with \"{b}\" in all files? Use Git to undo it.").format(a=text, b=self.replacement.text())
        ) != QMessageBox.StandardButton.Yes:
            return None
        unsaved = self.window.unsaved_paths()
        changed, total, skipped = replace_in_files(self.root, text, self.replacement.text(), self.case.isChecked(),
                                                   self.regex.isChecked(), unsaved)
        note = tr("{n} replaced").format(n=total) + f" ({len(changed)} " + tr("files") + ")"
        if skipped:
            note += " - " + tr("skipped {n} files (unsaved or not text)").format(n=len(skipped))
        self.results.clear()
        self.status.setText(note)
        return changed, total, skipped

    def open_result(self, item):
        path, number = item.data(256)
        self.window.open_at(path, number)

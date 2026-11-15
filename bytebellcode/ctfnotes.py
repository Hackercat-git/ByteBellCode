"""CTF notes: a list of challenges (name, category, points, status, flag, notes) kept in the project folder.
The file is .bytebell-ctf.json in the folder; add it to .gitignore if the flags should stay private (the panel does that)."""
import json
import time
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton,
                             QSpinBox, QVBoxLayout, QWidget)

from .i18n import tr

FILE = ".bytebell-ctf.json"
CATEGORIES = ["web", "pwn", "crypto", "reverse", "forensics", "misc", "osint"]
STATUSES = ["todo", "working", "solved", "stuck"]


def load(folder):
    try:
        data = json.loads((Path(folder) / FILE).read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def save(folder, challenges):
    path = Path(folder) / FILE
    path.write_text(json.dumps(challenges, indent=2, ensure_ascii=False), encoding="utf-8", newline="\n")
    ignore = Path(folder) / ".gitignore"                       # flags are not for the public repo
    try:
        text = ignore.read_text(encoding="utf-8") if ignore.exists() else ""
        if FILE not in text.splitlines():
            ignore.write_text(text + ("" if text.endswith("\n") or not text else "\n") + FILE + "\n", encoding="utf-8", newline="\n")
    except OSError:
        pass


def new_challenge(name, category="misc"):
    return {"name": name, "category": category if category in CATEGORIES else "misc", "points": 0, "status": "todo",
            "flag": "", "notes": "", "started": 0, "seconds": 0}


def summary(challenges):
    """(solved, total, points of solved ones)"""
    solved = [c for c in challenges if c.get("status") == "solved"]
    return len(solved), len(challenges), sum(int(c.get("points", 0) or 0) for c in solved)


class CtfPanel(QWidget):
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.folder = None
        self.challenges = []
        self.current = -1
        self.list = QListWidget()
        self.name = QLineEdit()
        self.name.setPlaceholderText(tr("Challenge name"))
        self.category = QComboBox()
        self.category.addItems(CATEGORIES)
        self.status = QComboBox()
        self.status.addItems(STATUSES)
        self.points = QSpinBox()
        self.points.setRange(0, 100000)
        self.flag = QLineEdit()
        self.flag.setPlaceholderText("flag{...}")
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText(tr("Notes"))
        self.add_button = QPushButton(tr("Add"))
        self.remove_button = QPushButton(tr("Remove"))
        self.total = QLabel("")
        self.total.setObjectName("sub")
        left = QVBoxLayout()
        left.addWidget(self.list, 1)
        buttons = QHBoxLayout()
        buttons.addWidget(self.add_button)
        buttons.addWidget(self.remove_button)
        left.addLayout(buttons)
        left.addWidget(self.total)
        right = QVBoxLayout()
        right.addWidget(self.name)
        row = QHBoxLayout()
        row.addWidget(self.category)
        row.addWidget(self.status)
        row.addWidget(QLabel(tr("Points")))
        row.addWidget(self.points)
        right.addLayout(row)
        right.addWidget(self.flag)
        right.addWidget(self.notes, 1)
        box = QHBoxLayout(self)
        box.addLayout(left, 2)
        box.addLayout(right, 3)
        self.add_button.clicked.connect(self.add)
        self.remove_button.clicked.connect(self.remove)
        self.list.currentRowChanged.connect(self.select)
        for w in (self.name, self.flag):
            w.editingFinished.connect(self.store)
        self.category.currentIndexChanged.connect(self.store)
        self.status.currentIndexChanged.connect(self.store)
        self.points.editingFinished.connect(self.store)
        self.notes.textChanged.connect(self.store)

    def set_folder(self, folder):
        self.folder = folder
        self.challenges = load(folder) if folder else []
        self.fill()

    def fill(self, keep=None):
        self.list.blockSignals(True)
        self.list.clear()
        icons = {"todo": "○", "working": "◐", "solved": "✔", "stuck": "✘"}
        for c in self.challenges:
            item = QListWidgetItem(f"{icons.get(c.get('status'), '○')} {c.get('name', '?')}  ({c.get('category', '')})")
            item.setData(Qt.ItemDataRole.UserRole, c.get("name"))
            self.list.addItem(item)
        self.list.blockSignals(False)
        s, n, pts = summary(self.challenges)
        self.total.setText(tr("{a} of {b} solved, {p} points").format(a=s, b=n, p=pts))
        if self.challenges:
            self.list.setCurrentRow(min(keep if keep is not None else 0, len(self.challenges) - 1))
        else:
            self.current = -1
            self.select(-1)

    def select(self, row):
        self.current = row
        on = 0 <= row < len(self.challenges)
        for w in (self.name, self.category, self.status, self.points, self.flag, self.notes, self.remove_button):
            w.setEnabled(on)
            if w is not self.remove_button:
                w.blockSignals(True)
        c = self.challenges[row] if on else new_challenge("")
        self.name.setText(c.get("name", ""))
        self.category.setCurrentText(c.get("category", "misc"))
        self.status.setCurrentText(c.get("status", "todo"))
        self.points.setValue(int(c.get("points", 0) or 0))
        self.flag.setText(c.get("flag", ""))
        self.notes.setPlainText(c.get("notes", ""))
        for w in (self.name, self.category, self.status, self.points, self.flag, self.notes):
            w.blockSignals(False)

    def store(self, *_):
        if not (0 <= self.current < len(self.challenges)) or not self.folder:
            return
        c = self.challenges[self.current]
        c.update(name=self.name.text() or c.get("name", "?"), category=self.category.currentText(), status=self.status.currentText(),
                 points=self.points.value(), flag=self.flag.text(), notes=self.notes.toPlainText())
        if c["status"] == "working" and not c.get("started"):
            c["started"] = int(time.time())
        if c["status"] == "solved" and c.get("started"):
            c["seconds"] = int(time.time()) - int(c["started"])
        save(self.folder, self.challenges)
        item = self.list.item(self.current)
        if item is not None:
            icons = {"todo": "○", "working": "◐", "solved": "✔", "stuck": "✘"}
            item.setText(f"{icons.get(c['status'], '○')} {c['name']}  ({c['category']})")
        s, n, pts = summary(self.challenges)
        self.total.setText(tr("{a} of {b} solved, {p} points").format(a=s, b=n, p=pts))

    def add(self, name=None):
        if not self.folder:
            return
        text = name if isinstance(name, str) else tr("New challenge")
        self.challenges.append(new_challenge(text))
        save(self.folder, self.challenges)
        self.fill(keep=len(self.challenges) - 1)

    def remove(self):
        if 0 <= self.current < len(self.challenges) and self.folder:
            del self.challenges[self.current]
            save(self.folder, self.challenges)
            self.fill(keep=self.current)

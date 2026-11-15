"""Command palette (Ctrl+Shift+P) and quick open (Ctrl+P): type a few letters, pick with Enter."""
import os
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from .searchpanel import SKIP_DIRS


def fuzzy(query, text):
    """Score for how well the letters of query appear in order in text (higher is better), or None when they do not."""
    q, t = query.lower(), text.lower()
    if not q:
        return 0
    score, pos, last = 0, 0, -2
    for ch in q:
        found = t.find(ch, pos)
        if found < 0:
            return None
        score += 3 if found == last + 1 else 1                      # letters that follow each other count most
        if found == 0 or t[found - 1] in " /\\_-.":
            score += 2                                              # start of a word
        last, pos = found, found + 1
    if q in t:
        score += 10
    return score - len(t) * 0.01


def project_files(root, limit=5000):
    """Relative paths of the files in the folder, skipping build and cache folders."""
    found = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
        for name in sorted(files):
            found.append(os.path.relpath(os.path.join(folder, name), root))
            if len(found) >= limit:
                return found
    return found


class Palette(QDialog):
    """entries: list of (label, value). The picked value is in self.chosen (None when cancelled)."""
    def __init__(self, parent, entries, placeholder=""):
        super().__init__(parent, Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.entries = list(entries)
        self.chosen = None
        self.setModal(True)
        self.resize(560, 380)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(placeholder)
        self.list = QListWidget()
        box = QVBoxLayout(self)
        box.setContentsMargins(8, 8, 8, 8)
        box.addWidget(self.edit)
        box.addWidget(self.list, 1)
        self.edit.textChanged.connect(self.refilter)
        self.edit.returnPressed.connect(self.accept_current)
        self.list.itemActivated.connect(lambda _item: self.accept_current())
        self.list.itemClicked.connect(lambda _item: self.accept_current())
        self.edit.installEventFilter(self)
        self.refilter("")
        parent_geo = parent.geometry() if parent is not None else None
        if parent_geo is not None:
            self.move(parent_geo.center().x() - self.width() // 2, parent_geo.top() + 80)

    def refilter(self, query):
        self.list.clear()
        scored = []
        for label, value in self.entries:
            s = fuzzy(query.strip(), label)
            if s is not None:
                scored.append((s, label, value))
        scored.sort(key=lambda x: -x[0])
        for _s, label, value in scored[:200]:
            item = QListWidgetItem(label)
            item.setData(256, value)
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)

    def eventFilter(self, obj, event):
        if obj is self.edit and event.type() == event.Type.KeyPress:
            step = {Qt.Key.Key_Down: 1, Qt.Key.Key_Up: -1}.get(event.key())
            if step:
                row = max(0, min(self.list.count() - 1, self.list.currentRow() + step))
                self.list.setCurrentRow(row)
                return True
            if event.key() == Qt.Key.Key_Escape:
                self.reject()
                return True
        return super().eventFilter(obj, event)

    def accept_current(self):
        item = self.list.currentItem()
        if item is not None:
            self.chosen = item.data(256)
            self.accept()


def pick(parent, entries, placeholder=""):
    """Show the palette and return the chosen value, or None."""
    dialog = Palette(parent, entries, placeholder)
    dialog.edit.setFocus()
    dialog.exec()
    return dialog.chosen


def command_entries(actions):
    """Palette entries for a list of QActions (menu text without & and the ▶ sign), with their shortcuts."""
    entries = []
    for act in actions:
        label = act.text().replace("&", "").replace("▶ ", "").strip()
        if not label:
            continue
        key = act.shortcut().toString()
        entries.append((label + (f"    {key}" if key else ""), act))
    return entries


def file_entries(root):
    return [(rel, str(Path(root) / rel)) for rel in project_files(root)]

"""Outline: a list of the functions and classes in the open file, found with simple patterns (no language server needed)."""
import re

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QListWidget, QListWidgetItem

from .i18n import tr

PATTERNS = {
    "python": [(r"^(\s*)class\s+(\w+)", "class"), (r"^(\s*)(?:async\s+)?def\s+(\w+)", "def")],
    "javascript": [(r"^(\s*)(?:export\s+)?(?:default\s+)?class\s+(\w+)", "class"),
                   (r"^(\s*)(?:export\s+)?(?:async\s+)?function\s*\*?\s*(\w+)", "function"),
                   (r"^(\s*)(?:export\s+)?const\s+(\w+)\s*=\s*(?:async\s*)?(?:\([^)]*\)|\w+)\s*=>", "function")],
    "java": [(r"^(\s*)(?:public\s+|private\s+|protected\s+|static\s+|final\s+|abstract\s+)*(?:class|interface|enum)\s+(\w+)", "class"),
             (r"^(\s*)(?:public|private|protected)\s+(?:static\s+)?(?:final\s+)?[\w<>\[\],]+\s+(\w+)\s*\(", "method")],
    "c": [(r"^()(?:struct|class|enum|namespace)\s+(\w+)", "type"),
          (r"^()(?:static\s+|inline\s+|const\s+|unsigned\s+)*[A-Za-z_][\w:<>\*&\s]*?[\s\*&](\w+)\s*\([^;]*$", "function")],
    "go": [(r"^()func\s+(?:\([^)]*\)\s*)?(\w+)", "func"), (r"^()type\s+(\w+)", "type")],
    "rust": [(r"^(\s*)(?:pub\s+)?(?:async\s+)?fn\s+(\w+)", "fn"), (r"^(\s*)(?:pub\s+)?(?:struct|enum|trait|impl)\s+(\w+)", "type")],
    "php": [(r"^(\s*)(?:abstract\s+|final\s+)?class\s+(\w+)", "class"),
            (r"^(\s*)(?:public\s+|private\s+|protected\s+|static\s+)*function\s+(\w+)", "function")],
    "ruby": [(r"^(\s*)class\s+(\w+)", "class"), (r"^(\s*)module\s+(\w+)", "module"), (r"^(\s*)def\s+([\w.?!]+)", "def")],
    "lua": [(r"^()(?:local\s+)?function\s+([\w.:]+)", "function")],
    "perl": [(r"^()sub\s+(\w+)", "sub")],
    "bash": [(r"^()(?:function\s+)?(\w+)\s*\(\)\s*\{?", "function")],
    "julia": [(r"^()function\s+(\w+)", "function")],
    "powershell": [(r"^()function\s+([\w-]+)", "function")],
}


def symbols(text, language):
    """List of (line number, kind, name, depth) in file order."""
    rules = [(re.compile(p), kind) for p, kind in PATTERNS.get(language, [])]
    found = []
    if not rules:
        return found
    for number, line in enumerate(text.split("\n"), 1):
        if not line.strip():
            continue
        for rx, kind in rules:
            m = rx.match(line)
            if m:
                depth = len(m.group(1).replace("\t", "    ")) // 4
                found.append((number, kind, m.group(2), depth))
                break
    return found


class OutlinePanel(QListWidget):
    """Shows the symbols of the current editor; click one to jump there."""
    def __init__(self, window):
        super().__init__()
        self.window = window
        self.editor = None
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(500)
        self.timer.timeout.connect(self.refresh)
        self.itemActivated.connect(self.jump)
        self.itemClicked.connect(self.jump)

    def watch(self, editor):
        if self.editor is not None:
            try:
                self.editor.textChanged.disconnect(self.timer.start)
            except TypeError:
                pass
        self.editor = editor
        if editor is not None:
            editor.textChanged.connect(self.timer.start)
        self.refresh()

    def refresh(self):
        self.clear()
        if self.editor is None:
            return
        for number, kind, name, depth in symbols(self.editor.toPlainText(), self.editor.language):
            item = QListWidgetItem("    " * depth + name + f"   {kind}")
            item.setData(256, number)
            self.addItem(item)
        if self.count() == 0:
            item = QListWidgetItem(tr("No functions or classes found"))
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.addItem(item)

    def jump(self, item):
        number = item.data(256)
        if number and self.editor is not None:
            self.editor.goto_line(number)
            self.editor.setFocus()

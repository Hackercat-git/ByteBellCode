"""Hex editor: a table of bytes (offset, 16 hex columns, text), with search, go to offset, editing and saving.
The logic (dump, search, patch) is plain functions so it can be tested without a window."""
import re
from pathlib import Path

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from .i18n import tr

WIDTH = 16
MAX_FILE = 64 * 1024 * 1024


def dump(data, start=0, width=WIDTH):
    """Lines like '00000010  48 65 6c 6c 6f ...  |Hello...|'."""
    lines = []
    for off in range(0, len(data), width):
        chunk = data[off:off + width]
        hexes = " ".join(f"{b:02x}" for b in chunk).ljust(width * 3 - 1)
        text = "".join(chr(b) if 32 <= b < 127 else "." for b in chunk)
        lines.append(f"{start + off:08x}  {hexes}  |{text}|")
    return lines


def parse_dump_line(line):
    """Bytes in a dump line (the hex columns), or None if it is not a dump line."""
    m = re.match(r"^([0-9a-fA-F]{8})  ((?:[0-9a-fA-F]{2} ?)*)", line)
    if not m:
        return None
    return m.group(1), bytes.fromhex(m.group(2).replace(" ", ""))


def parse_dump(text):
    """The bytes of a whole (possibly edited) dump: every line starts at its own offset; gaps are not allowed."""
    out = bytearray()
    for line in text.split("\n"):
        if not line.strip():
            continue
        parsed = parse_dump_line(line)
        if parsed is None:
            raise ValueError(line)
        offset, chunk = parsed
        if int(offset, 16) != len(out):
            raise ValueError(line)
        out += chunk
    return bytes(out)


def parse_pattern(text):
    """'48 65 6c' / '0x48656c' / '"Hello"' / 'Hello' -> bytes."""
    text = text.strip()
    if len(text) >= 2 and text[0] == text[-1] == '"':
        return text[1:-1].encode("utf-8")
    clean = re.sub(r"(0x|\\x|[\s:,])", "", text)
    if clean and len(clean) % 2 == 0 and re.fullmatch(r"[0-9a-fA-F]+", clean):
        return bytes.fromhex(clean)
    return text.encode("utf-8")


def find_all(data, pattern, limit=500):
    found, start = [], 0
    while pattern and len(found) < limit:
        i = data.find(pattern, start)
        if i < 0:
            break
        found.append(i)
        start = i + 1
    return found


def patch(data, offset, new_bytes):
    """data with new_bytes written over it at offset (the size never changes)."""
    if offset < 0 or offset + len(new_bytes) > len(data):
        raise ValueError("outside the file")
    return data[:offset] + bytes(new_bytes) + data[offset + len(new_bytes):]


def strings(data, minimum=4, limit=2000):
    """[(offset, text)] of printable ASCII runs (like the strings command)."""
    return [(m.start(), m.group().decode("ascii")) for m in re.finditer(rb"[ -~]{%d,}" % minimum, data)][:limit]


class HexPanel(QWidget):
    """Shows a file as a dump. Edit the hex columns in place (the size must stay the same), then Save."""
    def __init__(self, window=None):
        super().__init__()
        self.window = window
        self.path = None
        self.data = b""
        self.view = QPlainTextEdit()
        self.view.setFont(QFont("Consolas" if __import__("sys").platform == "win32" else "monospace", 10))
        self.view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.search = QLineEdit()
        self.search.setPlaceholderText(tr('Find bytes (48 65 6c) or text ("Hello")'))
        self.goto = QLineEdit()
        self.goto.setPlaceholderText(tr("Go to offset (0x...)"))
        self.goto.setMaximumWidth(160)
        self.sections = QComboBox()
        self.sections.setToolTip(tr("Jump to a section of the program"))
        self.sections.hide()
        self.apply_button = QPushButton(tr("Apply edits"))
        self.save_button = QPushButton(tr("Save"))
        self.info = QLabel("")
        self.info.setObjectName("sub")
        row = QHBoxLayout()
        row.addWidget(self.search, 1)
        row.addWidget(self.goto)
        row.addWidget(self.sections)
        row.addWidget(self.apply_button)
        row.addWidget(self.save_button)
        box = QVBoxLayout(self)
        box.addLayout(row)
        box.addWidget(self.view, 1)
        box.addWidget(self.info)
        self.search.returnPressed.connect(self.find_next)
        self.goto.returnPressed.connect(self.go)
        self.sections.activated.connect(self.jump_to_section)
        self.apply_button.clicked.connect(self.apply_edits)
        self.save_button.clicked.connect(self.save)
        self.hits = []
        self.hit_index = -1

    def open_file(self, path):
        size = Path(path).stat().st_size
        if size > MAX_FILE:
            raise ValueError(tr("File is too big for the hex view."))
        self.path = str(path)
        self.set_data(Path(path).read_bytes())

    def set_data(self, data):
        self.data = bytes(data)
        self.view.setPlainText("\n".join(dump(self.data)))
        self.hits, self.hit_index = [], -1
        self.info.setText(tr("{n} bytes").format(n=len(self.data)))
        self.fill_sections()

    def fill_sections(self):
        """For an ELF program: a list of its sections (.text, .rodata, ...) to jump to."""
        from . import elfinfo
        self.sections.clear()
        try:
            found = elfinfo.sections(self.data)
        except elfinfo.NotElf:
            found = []
        for name, offset, size in found:
            self.sections.addItem(f"{name}    0x{offset:x}  ({size} bytes)", offset)
        self.sections.setVisible(bool(found))

    def jump_to_section(self, index):
        offset = self.sections.itemData(index)
        if offset is not None and offset < len(self.data):
            self.select_offset(int(offset))

    def line_of(self, offset):
        return offset // WIDTH

    def select_offset(self, offset, length=1):
        block = self.view.document().findBlockByLineNumber(self.line_of(offset))
        if not block.isValid():
            return
        col = 10 + (offset % WIDTH) * 3
        cursor = self.view.textCursor()
        cursor.setPosition(block.position() + col)
        cursor.setPosition(block.position() + col + min(length, WIDTH - offset % WIDTH) * 3 - 1, cursor.MoveMode.KeepAnchor)
        self.view.setTextCursor(cursor)
        self.view.centerCursor()

    def go(self):
        try:
            offset = int(self.goto.text().strip(), 0)
        except ValueError:
            self.info.setText(tr("That is not a valid offset."))
            return False
        if not 0 <= offset < len(self.data):
            self.info.setText(tr("That is not a valid offset."))
            return False
        self.select_offset(offset)
        return True

    def find_next(self):
        pattern = parse_pattern(self.search.text())
        if not self.hits or self.hits_for != pattern:
            self.hits, self.hits_for, self.hit_index = find_all(self.data, pattern), pattern, -1
        if not self.hits:
            self.info.setText(tr("Not found"))
            return None
        self.hit_index = (self.hit_index + 1) % len(self.hits)
        offset = self.hits[self.hit_index]
        self.select_offset(offset, len(pattern))
        self.info.setText(tr("Match {i} of {n} at 0x{off:x}").format(i=self.hit_index + 1, n=len(self.hits), off=offset))
        return offset

    hits_for = None

    def apply_edits(self):
        try:
            new = parse_dump(self.view.toPlainText())
        except ValueError:
            self.info.setText(tr("The dump has a broken line; the offsets must follow each other."))
            return False
        self.data = new
        self.set_data(new)
        return True

    def save(self, path=None):
        if not self.apply_edits():
            return False
        target = path or self.path
        if not target:
            return False
        Path(target).write_bytes(self.data)
        self.path = str(target)
        self.info.setText(tr("Saved {name}").format(name=Path(target).name))
        return True


__all__ = ["HexPanel", "dump", "parse_dump", "parse_pattern", "find_all", "patch", "strings", "Qt"]

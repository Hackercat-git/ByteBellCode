"""The text editor widget: line numbers, current-line highlight, auto-indent, error-line marker."""
import difflib
import os
import re
from pathlib import Path

from PyQt6.QtCore import QPoint, QRect, QSize, QStringListModel, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QPainter, QTextCharFormat, QTextCursor, QTextDocument, QTextFormat
from PyQt6.QtWidgets import QCompleter, QPlainTextEdit, QTextEdit, QWidget

from . import theme
from . import snippets
from .highlight import LANGUAGES, Highlighter, language_for

INDENT = "    "
PAIRS = {"(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}
MIN_FONT, MAX_FONT, DEFAULT_FONT = 8, 32, 11
BIG_FILE = 1_000_000          # characters; above this no syntax colours
COMMENT_PREFIX = {"python": "# ", "bash": "# ", "javascript": "// ", "java": "// ", "c": "// ", "go": "// ", "rust": "// ",
                  "php": "// ", "ruby": "# ", "perl": "# ", "r": "# ", "julia": "# ", "powershell": "# ", "lua": "-- ",
                  "sql": "-- ", "batch": "REM "}


class _Gutter(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_gutter(event)

    def mousePressEvent(self, event):
        self.editor.gutter_click(int(event.position().y()), int(event.position().x()))


class CodeEditor(QPlainTextEdit):
    def __init__(self, path=None, parent=None):
        super().__init__(parent)
        self.setProperty("code", True)
        self.path = None
        self.error_line = None
        self.error_word = ""
        self.mtime = None
        self._completer = None
        self.baseline = None         # the saved text, line by line; None for a new file
        self.changed_lines = set()    # line numbers (1-based) that differ from the saved text
        self.breakpoints = set()      # line numbers (1-based) where the debugger stops
        self.debug_line = None        # the line the debugger is waiting at
        self.too_big = False          # very large files are shown without colours to stay fast
        self._change_timer = QTimer(self)
        self._change_timer.setSingleShot(True)
        self._change_timer.setInterval(350)
        self._change_timer.timeout.connect(self.recompute_changes)
        font = QFont("JetBrains Mono")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(DEFAULT_FONT)
        self.setFont(font)
        self._update_tabs()
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.gutter = _Gutter(self)
        self.highlighter = Highlighter(self.document())
        self.blockCountChanged.connect(self._update_margin)
        self.updateRequest.connect(self._scroll_gutter)
        self.folded = set()           # first lines (0-based block numbers) of the folded blocks of code
        self.cursorPositionChanged.connect(self._show_cursor_line)
        self.cursorPositionChanged.connect(self._refresh_marks)
        self.textChanged.connect(self.unfold_all)
        self.textChanged.connect(self.clear_error)
        self.textChanged.connect(self._change_timer.start)
        self._update_margin()
        self._refresh_marks()
        if path:
            self.set_path(path)

    # ---- font size
    def _update_tabs(self):
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * len(INDENT))

    def set_font_size(self, points):
        points = max(MIN_FONT, min(MAX_FONT, int(points)))
        font = self.font()
        font.setPointSize(points)
        self.setFont(font)
        self._update_tabs()
        self._update_margin()
        self.resizeEvent(None)
        return points

    def font_size(self):
        return self.font().pointSize()

    # ---- file handling
    def set_path(self, path):
        self.path = str(path) if path else None
        self.highlighter.set_language(None if self.too_big else language_for(self.path))

    @property
    def language(self):
        """The language of the file (from its name), also when colours are switched off for a huge file."""
        return language_for(self.path)

    def load(self, path):
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        self.too_big = len(text) > BIG_FILE
        self.setPlainText(text)
        self.document().setModified(False)
        self.set_path(path)
        self._reset_baseline()

    def save(self, path=None):
        target = Path(path or self.path)
        target.write_text(self.toPlainText(), encoding="utf-8", newline="\n")
        self.document().setModified(False)
        self.set_path(target)
        self._reset_baseline()

    # ---- marks for changed lines (compared with the saved text)
    def _reset_baseline(self):
        try:
            self.mtime = os.path.getmtime(self.path) if self.path else None   # to tell our own saves from outside changes
        except OSError:
            self.mtime = None
        self.baseline = self.toPlainText().split("\n")
        self.changed_lines = set()
        self.gutter.update()

    def recompute_changes(self):
        if self.baseline is None or self.blockCount() > 6000:
            return
        now = self.toPlainText().split("\n")
        changed = set()
        matcher = difflib.SequenceMatcher(None, self.baseline, now, autojunk=False)
        for tag, _i1, _i2, j1, j2 in matcher.get_opcodes():
            if tag in ("replace", "insert"):
                changed.update(range(j1 + 1, j2 + 1))
            elif tag == "delete":
                changed.add(min(j1 + 1, len(now)))      # mark the line after a deletion
        if changed != self.changed_lines:
            self.changed_lines = changed
            self.gutter.update()

    # ---- gutter
    def gutter_width(self):
        digits = max(3, len(str(self.blockCount())))
        return 34 + self.fontMetrics().horizontalAdvance("9") * digits

    def _update_margin(self, *_):
        self.setViewportMargins(self.gutter_width(), 0, 0, 0)

    def _scroll_gutter(self, rect, dy):
        if dy:
            self.gutter.scroll(0, dy)
        else:
            self.gutter.update(0, rect.y(), self.gutter.width(), rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_margin()

    def resizeEvent(self, event):
        if event is not None:
            super().resizeEvent(event)
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))

    def paint_gutter(self, event):
        painter = QPainter(self.gutter)
        painter.fillRect(event.rect(), QColor(theme.BG))
        painter.fillRect(self.gutter.width() - 1, event.rect().top(), 1, event.rect().height(), QColor(theme.BORDER))
        change_colour = QColor("#F5A623")
        block = self.firstVisibleBlock()
        number = block.blockNumber()
        top = round(self.blockBoundingGeometry(block).translated(self.contentOffset()).top())
        bottom = top + round(self.blockBoundingRect(block).height())
        current = self.textCursor().blockNumber()
        height = self.fontMetrics().height()
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                if number + 1 == self.error_line:
                    painter.setPen(QColor(theme.ERROR))
                elif number == current:
                    painter.setPen(QColor(theme.accent()))
                else:
                    painter.setPen(QColor(theme.DIM))
                painter.drawText(0, top, self.gutter.width() - 22, height, Qt.AlignmentFlag.AlignRight, str(number + 1))
                if number + 1 in self.breakpoints:
                    painter.setBrush(QColor(theme.ERROR))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawEllipse(3, top + (height - 8) // 2, 8, 8)
                if number + 1 == self.debug_line:
                    painter.setBrush(QColor("#F5A623"))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawPolygon([QPoint(2, top + 2), QPoint(2, top + height - 2), QPoint(11, top + height // 2)])
                if number + 1 in self.changed_lines:
                    painter.fillRect(self.gutter.width() - 4, top, 3, max(1, bottom - top), change_colour)
                if number in self.folded or self.foldable(number):
                    painter.setPen(QColor(theme.accent() if number in self.folded else theme.DIM))
                    painter.drawText(self.gutter.width() - 18, top, 12, height, Qt.AlignmentFlag.AlignCenter,
                                     "▸" if number in self.folded else "▾")
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            number += 1

    # ---- line marks
    def _refresh_marks(self):
        marks = []
        cur = QTextEdit.ExtraSelection()
        cur.format.setBackground(QColor(theme.CURRENT_LINE))
        cur.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        cur.cursor = self.textCursor()
        cur.cursor.clearSelection()
        marks.append(cur)
        pair = self.matching_brackets()
        if pair:
            for position in pair:
                sel = QTextEdit.ExtraSelection()
                sel.format = QTextCharFormat()
                sel.format.setBackground(QColor(theme.accent()).darker(250 if theme.MODE == "dark" else 100))
                sel.format.setForeground(QColor(theme.accent()) if theme.MODE == "dark" else QColor(theme.FG))
                sel.cursor = self.textCursor()
                sel.cursor.setPosition(position)
                sel.cursor.setPosition(position + 1, QTextCursor.MoveMode.KeepAnchor)
                marks.append(sel)
        if self.debug_line:
            block = self.document().findBlockByNumber(self.debug_line - 1)
            if block.isValid():
                dbg = QTextEdit.ExtraSelection()
                dbg.format = QTextCharFormat()
                dbg.format.setBackground(QColor(245, 166, 35, 70))
                dbg.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                dbg.cursor = self.textCursor()
                dbg.cursor.setPosition(block.position())
                marks.append(dbg)
        if self.error_line:
            block = self.document().findBlockByNumber(self.error_line - 1)
            if block.isValid():
                err = QTextEdit.ExtraSelection()
                err.format = QTextCharFormat()
                err.format.setBackground(QColor(255, 83, 112, 50))
                err.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
                err.cursor = self.textCursor()
                err.cursor.setPosition(block.position())
                marks.append(err)
                squiggle = self._word_selection(block)
                if squiggle is not None:
                    marks.append(squiggle)
        self.setExtraSelections(marks)
        self.gutter.update()

    def matching_brackets(self, limit=20000):
        """(position, position) of the bracket next to the cursor and its partner, or None. Looks at most `limit` characters away."""
        doc = self.document()
        pos = self.textCursor().position()
        open_, close = "([{", ")]}"
        for at in (pos - 1, pos):
            if at < 0 or at >= doc.characterCount() - 1:
                continue
            ch = doc.characterAt(at)
            if ch in open_:
                partner, step = close[open_.index(ch)], 1
            elif ch in close:
                partner, step = open_[close.index(ch)], -1
            else:
                continue
            depth, i, seen = 0, at, 0
            while 0 <= i < doc.characterCount() - 1 and seen < limit:
                c = doc.characterAt(i)
                if c == ch:
                    depth += 1
                elif c == partner:
                    depth -= 1
                    if depth == 0:
                        return at, i
                i += step
                seen += 1
            return None
        return None

    def _word_selection(self, block):
        """A wavy underline under the name the error is about, when it is on the error line."""
        if not self.error_word:
            return None
        m = re.search(r"(?<!\w)" + re.escape(self.error_word) + r"(?!\w)", block.text())
        if not m:
            return None
        sel = QTextEdit.ExtraSelection()
        sel.format = QTextCharFormat()
        sel.format.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
        sel.format.setUnderlineColor(QColor(theme.ERROR))
        sel.cursor = self.textCursor()
        sel.cursor.setPosition(block.position() + m.start())
        sel.cursor.setPosition(block.position() + m.end(), QTextCursor.MoveMode.KeepAnchor)
        return sel

    def refresh_theme(self):
        self.highlighter.refresh_colors()
        self._refresh_marks()

    def mark_error(self, line, word=""):
        self.error_line = line
        self.error_word = word or ""
        self._refresh_marks()
        if line:
            block = self.document().findBlockByNumber(line - 1)
            if block.isValid():
                cursor = self.textCursor()
                cursor.setPosition(block.position())
                self.setTextCursor(cursor)
                self.centerCursor()

    def clear_error(self):
        if self.error_line:
            self.error_line = None
            self.error_word = ""
            self._refresh_marks()

    # ---- breakpoints and the debugger's current line
    def gutter_click(self, y, x=0):
        cursor = self.cursorForPosition(QPoint(0, max(0, y)))
        if x >= self.gutter.width() - 20:
            self.toggle_fold(cursor.blockNumber())
        else:
            self.toggle_breakpoint(cursor.blockNumber() + 1)

    # ---- folding: a line followed by more deeply indented lines can hide them (works for Python, and for braces when indented)
    @staticmethod
    def _indent(text):
        return len(text.expandtabs(4)) - len(text.expandtabs(4).lstrip())

    def fold_end(self, number):
        """Last block number that belongs to the block starting at line `number` (0-based), or None when nothing is indented below it."""
        doc = self.document()
        start = doc.findBlockByNumber(number)
        if not start.isValid() or not start.text().strip():
            return None
        base = self._indent(start.text())
        end, block = None, start.next()
        while block.isValid():
            text = block.text()
            if text.strip():
                if self._indent(text) <= base:
                    break
                end = block.blockNumber()
            block = block.next()
        return end

    def foldable(self, number):
        """Cheap check used while painting: the next non-empty line is indented deeper."""
        block = self.document().findBlockByNumber(number)
        if not block.text().strip():
            return False
        base = self._indent(block.text())
        nxt = block.next()
        while nxt.isValid() and not nxt.text().strip():
            nxt = nxt.next()
        return nxt.isValid() and self._indent(nxt.text()) > base

    def toggle_fold(self, number=None):
        number = self.textCursor().blockNumber() if number is None else number
        if number in self.folded:
            self.unfold(number)
            return True
        end = self.fold_end(number)
        if end is None:
            return False
        doc = self.document()
        first = doc.findBlockByNumber(number)
        for n in range(number + 1, end + 1):
            doc.findBlockByNumber(n).setVisible(False)
        self.folded.add(number)
        self._relayout(first, doc.findBlockByNumber(end))
        cursor = self.textCursor()
        if number < cursor.blockNumber() <= end:           # the cursor was inside what is now hidden
            cursor.setPosition(first.position())
            self.setTextCursor(cursor)
        return True

    def unfold(self, number):
        end = self.fold_end(number)
        doc = self.document()
        for n in range(number + 1, (end if end is not None else number) + 1):
            doc.findBlockByNumber(n).setVisible(True)
        self.folded.discard(number)
        self._relayout(doc.findBlockByNumber(number), doc.findBlockByNumber(end if end is not None else number))

    def unfold_all(self):
        if not self.folded:
            return
        doc = self.document()
        block = doc.begin()
        while block.isValid():
            block.setVisible(True)
            block = block.next()
        self.folded.clear()
        self._relayout(doc.begin(), doc.lastBlock())

    def fold_all(self):
        self.unfold_all()
        done = -1
        for n in range(self.blockCount()):
            if n > done and self.fold_end(n) is not None and self._indent(self.document().findBlockByNumber(n).text()) == 0:
                done = self.fold_end(n)
                self.toggle_fold(n)

    def _relayout(self, first, last):
        doc = self.document()
        doc.markContentsDirty(first.position(), last.position() + last.length() - first.position())
        self.viewport().update()
        self.gutter.update()

    def _show_cursor_line(self):
        """The cursor (search result, jump to line, error) is inside folded code: open the folds."""
        if self.folded and not self.textCursor().block().isVisible():
            self.unfold_all()

    def toggle_breakpoint(self, line=None):
        line = line or self.textCursor().blockNumber() + 1
        self.breakpoints.symmetric_difference_update({line})
        self.gutter.update()

    def show_debug_line(self, line):
        self.debug_line = line
        self._refresh_marks()
        if line:
            self.goto_line(line)

    # ---- editing helpers: duplicate, move and delete a line, format, snippets
    def _line_range(self):
        """(cursor spanning the whole lines of the selection, first block, last block)."""
        cursor = self.textCursor()
        start, end = cursor.selectionStart(), cursor.selectionEnd()
        doc = self.document()
        first = doc.findBlock(start)
        last = doc.findBlock(end)
        if end > start and end == last.position():
            last = last.previous()                    # a selection that ends at the start of a line does not include it
        return first, last

    def duplicate_line(self):
        first, last = self._line_range()
        cursor = self.textCursor()
        cursor.beginEditBlock()
        text = "\n".join(self._block_text(b) for b in self._blocks(first, last))
        cursor.setPosition(last.position() + last.length() - 1)
        cursor.insertText("\n" + text)
        cursor.endEditBlock()

    def move_line(self, delta):
        first, last = self._line_range()
        doc = self.document()
        neighbour = last.next() if delta > 0 else first.previous()
        if not neighbour.isValid():
            return
        block_text = "\n".join(self._block_text(b) for b in self._blocks(first, last))
        other = neighbour.text()
        target_line = first.blockNumber() + delta          # blocks are not valid after the edit: remember the number now
        cursor = self.textCursor()
        cursor.beginEditBlock()
        if delta > 0:
            cursor.setPosition(first.position())
            cursor.setPosition(neighbour.position() + neighbour.length() - 1, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(other + "\n" + block_text)
        else:
            cursor.setPosition(neighbour.position())
            cursor.setPosition(last.position() + last.length() - 1, QTextCursor.MoveMode.KeepAnchor)
            cursor.insertText(block_text + "\n" + other)
        cursor.endEditBlock()
        cursor.setPosition(doc.findBlockByNumber(target_line).position())
        self.setTextCursor(cursor)

    def delete_line(self):
        first, last = self._line_range()
        cursor = self.textCursor()
        cursor.beginEditBlock()
        if last.next().isValid():
            cursor.setPosition(first.position())
            cursor.setPosition(last.next().position(), QTextCursor.MoveMode.KeepAnchor)
        elif first.previous().isValid():
            cursor.setPosition(first.previous().position() + first.previous().length() - 1)
            cursor.setPosition(last.position() + last.length() - 1, QTextCursor.MoveMode.KeepAnchor)
        else:
            cursor.setPosition(first.position())
            cursor.setPosition(last.position() + last.length() - 1, QTextCursor.MoveMode.KeepAnchor)
        cursor.removeSelectedText()
        cursor.endEditBlock()

    @staticmethod
    def _block_text(block):
        return block.text()

    @staticmethod
    def _blocks(first, last):
        block = first
        while block.isValid():
            yield block
            if block == last:
                return
            block = block.next()

    def replace_all_text(self, text):
        """Replace the whole text as one undo step (keeps the cursor line)."""
        if text == self.toPlainText():
            return False
        line = self.textCursor().blockNumber()
        cursor = self.textCursor()
        cursor.beginEditBlock()
        cursor.select(QTextCursor.SelectionType.Document)
        cursor.insertText(text)
        cursor.endEditBlock()
        block = self.document().findBlockByNumber(min(line, self.blockCount() - 1))
        cursor.setPosition(block.position())
        self.setTextCursor(cursor)
        return True

    def try_snippet(self):
        """Tab after a snippet word (like "for" or "def") turns it into a block. True when something was expanded."""
        cursor = self.textCursor()
        if cursor.hasSelection():
            return False
        before = cursor.block().text()[:cursor.positionInBlock()]
        m = re.search(r"(\w+)$", before)
        if not m or before[:m.start()].strip():
            return False                               # only at the start of a line (after the indent)
        word = m.group(1)
        expanded = snippets.expand(self.language, word)
        if expanded is None:
            return False
        body, offset = expanded
        indent = before[:m.start()]
        tab = "\t" if self.language == "go" else INDENT

        def fit(text):
            return text.replace("\t", tab).replace("\n", "\n" + indent)

        start = cursor.position() - len(word)
        cursor.beginEditBlock()
        cursor.setPosition(start)
        cursor.setPosition(start + len(word), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(fit(body))
        cursor.endEditBlock()
        cursor.setPosition(start + len(fit(body[:offset])))
        self.setTextCursor(cursor)
        return True

    # ---- comment toggle (Ctrl+/)
    def toggle_comment(self):
        prefix = COMMENT_PREFIX.get(self.language)
        if not prefix:
            return False
        doc = self.document()
        cursor = self.textCursor()
        start, end = sorted((cursor.selectionStart(), cursor.selectionEnd()))
        first = doc.findBlock(start).blockNumber()
        last = doc.findBlock(max(start, end - 1) if end > start else end).blockNumber()
        blocks = [doc.findBlockByNumber(n) for n in range(first, last + 1)]
        marker = prefix.strip()
        filled = [b for b in blocks if b.text().strip()]
        uncomment = bool(filled) and all(b.text().lstrip().startswith(marker) for b in filled)
        indent = min((len(b.text()) - len(b.text().lstrip()) for b in filled), default=0)
        edit = QTextCursor(doc)
        edit.beginEditBlock()
        for b in blocks:
            if not b.text().strip():
                continue
            c = QTextCursor(b)
            if uncomment:
                pos = b.position() + len(b.text()) - len(b.text().lstrip())
                c.setPosition(pos)
                remove = len(marker) + (1 if b.text().lstrip()[len(marker):len(marker) + 1] == " " else 0)
                c.setPosition(pos + remove, QTextCursor.MoveMode.KeepAnchor)
                c.removeSelectedText()
            else:
                c.setPosition(b.position() + indent)
                c.insertText(prefix)
        edit.endEditBlock()
        return True

    # ---- word completion (Ctrl+Space): keywords of the language plus words already in the file
    def _prefix(self):
        cursor = self.textCursor()
        m = re.search(r"[A-Za-z_]\w*$", cursor.block().text()[:cursor.positionInBlock()])
        return m.group(0) if m else ""

    def completions(self, prefix=None):
        prefix = self._prefix() if prefix is None else prefix
        if not prefix:
            return []
        words = set(re.findall(r"[A-Za-z_]\w{2,}", self.toPlainText()))
        words.update(LANGUAGES.get(self.language, {}).get("keywords", []))
        return sorted((w for w in words if w.startswith(prefix) and w != prefix), key=lambda w: (w.lower(), w))

    def complete(self):
        """Insert the only match, or show a list. Returns the matches."""
        prefix = self._prefix()
        matches = self.completions(prefix)
        if len(matches) == 1:
            self.insert_completion(matches[0])
        elif matches:
            if self._completer is None:
                self._completer = QCompleter(self)
                self._completer.setWidget(self)
                self._completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
                self._completer.setCompletionMode(QCompleter.CompletionMode.PopupCompletion)
                self._completer.activated.connect(self.insert_completion)
            self._completer.setModel(QStringListModel(matches, self._completer))
            self._completer.setCompletionPrefix(prefix)
            popup = self._completer.popup()
            rect = self.cursorRect()
            rect.setWidth(popup.sizeHintForColumn(0) + popup.verticalScrollBar().sizeHint().width() + 20)
            self._completer.complete(rect)
        return matches

    def insert_completion(self, word):
        cursor = self.textCursor()
        prefix = self._prefix()
        cursor.movePosition(QTextCursor.MoveOperation.Left, QTextCursor.MoveMode.KeepAnchor, len(prefix))
        cursor.insertText(word)
        self.setTextCursor(cursor)

    # ---- typing helpers
    def _around(self):
        """(character before the cursor, character after it) on the current line, "" at the edges."""
        cursor = self.textCursor()
        text, col = cursor.block().text(), cursor.positionInBlock()
        return (text[col - 1] if col > 0 else ""), (text[col] if col < len(text) else "")

    def _move(self, delta):
        cursor = self.textCursor()
        cursor.setPosition(cursor.position() + delta)
        self.setTextCursor(cursor)

    def _auto_pair(self, text):
        """Handle brackets and quotes. Returns True when the key was fully handled."""
        cursor = self.textCursor()
        prev, nxt = self._around()
        if text in PAIRS and cursor.hasSelection():
            chosen = cursor.selectedText().replace("\u2029", "\n")
            cursor.insertText(text + chosen + PAIRS[text])
            return True
        if text in ")]}\"'" and nxt == text:
            self._move(1)                     # type over the closing character that is already there
            return True
        if text not in PAIRS:
            return False
        if text in "\"'":
            line = cursor.block().text()[:cursor.positionInBlock()]
            if prev.isalnum() or prev == "_" or nxt.isalnum() or line.endswith(text * 2):
                return False                  # an apostrophe in a word, or the third quote of a triple quote
        elif nxt and not nxt.isspace() and nxt not in ")]}\"',;:":
            return False
        cursor.insertText(text + PAIRS[text])
        self._move(-1)
        return True

    def keyPressEvent(self, event):
        key = event.key()
        mods = event.modifiers()
        text = event.text()
        if self._completer is not None and self._completer.popup().isVisible() and key in (
                Qt.Key.Key_Enter, Qt.Key.Key_Return, Qt.Key.Key_Escape, Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            event.ignore()           # the popup list handles these keys
            return
        if key == Qt.Key.Key_Space and mods == Qt.KeyboardModifier.ControlModifier:
            self.complete()
            return
        if text and len(text) == 1 and not mods & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                                                    | Qt.KeyboardModifier.MetaModifier):
            if self._auto_pair(text):
                return
        if key == Qt.Key.Key_Slash and mods == Qt.KeyboardModifier.ControlModifier:
            self.toggle_comment()
            return
        if key == Qt.Key.Key_Backspace and not mods and not self.textCursor().hasSelection():
            prev, nxt = self._around()
            if prev in PAIRS and PAIRS[prev] == nxt:
                cursor = self.textCursor()
                cursor.setPosition(cursor.position() - 1)
                cursor.setPosition(cursor.position() + 2, QTextCursor.MoveMode.KeepAnchor)
                cursor.removeSelectedText()
                return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not mods & Qt.KeyboardModifier.ShiftModifier:
            self._newline_with_indent()
            return
        if key == Qt.Key.Key_D and mods == Qt.KeyboardModifier.ControlModifier:
            self.duplicate_line()
            return
        if key == Qt.Key.Key_K and mods == (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier):
            self.delete_line()
            return
        if key in (Qt.Key.Key_Up, Qt.Key.Key_Down) and mods == Qt.KeyboardModifier.AltModifier:
            self.move_line(1 if key == Qt.Key.Key_Down else -1)
            return
        if key == Qt.Key.Key_Tab and not mods and self.try_snippet():
            return
        if key == Qt.Key.Key_Tab and not mods:
            cursor = self.textCursor()
            if cursor.hasSelection():
                self._indent_selection(True)
            else:
                col = cursor.positionInBlock()
                cursor.insertText(" " * (len(INDENT) - col % len(INDENT)))
            return
        if key == Qt.Key.Key_Backtab:
            self._indent_selection(False)
            return
        super().keyPressEvent(event)

    def _newline_with_indent(self):
        cursor = self.textCursor()
        line = cursor.block().text()
        before = line[:cursor.positionInBlock()]
        indent = line[:len(line) - len(line.lstrip(" \t"))]
        if before.rstrip().endswith((":", "{", "(", "[")):
            indent += INDENT
        after = line[cursor.positionInBlock():]
        if before.rstrip().endswith(("{", "(", "[")) and after[:1] in ("}", ")", "]"):
            cursor.insertText("\n" + indent + "\n" + indent[:-len(INDENT)])   # keep the closing bracket on its own line
            cursor.movePosition(QTextCursor.MoveOperation.Up)
            cursor.movePosition(QTextCursor.MoveOperation.EndOfLine)
        else:
            cursor.insertText("\n" + indent)
        self.setTextCursor(cursor)
        self.ensureCursorVisible()

    def _indent_selection(self, more):
        cursor = self.textCursor()
        start, end = sorted((cursor.selectionStart(), cursor.selectionEnd()))
        doc = self.document()
        first = doc.findBlock(start).blockNumber()
        last = doc.findBlock(max(start, end - 1) if end > start else end).blockNumber()
        cursor.beginEditBlock()
        for n in range(first, last + 1):
            block = doc.findBlockByNumber(n)
            c = self.textCursor()
            c.setPosition(block.position())
            if more:
                c.insertText(INDENT)
            else:
                text = block.text()
                remove = min(len(INDENT), len(text) - len(text.lstrip(" ")))
                if remove:
                    c.setPosition(block.position() + remove, c.MoveMode.KeepAnchor)
                    c.removeSelectedText()
        cursor.endEditBlock()

    # ---- find, replace, go to line
    @staticmethod
    def _flags(case, backward=False):
        flags = QTextDocument.FindFlag(0)
        if case:
            flags |= QTextDocument.FindFlag.FindCaseSensitively
        if backward:
            flags |= QTextDocument.FindFlag.FindBackward
        return flags

    def find_text(self, text, forward=True, case=False):
        """Select the next (or previous) match, wrapping around. Returns True when found."""
        if not text:
            return False
        flags = self._flags(case, not forward)
        if self.find(text, flags):
            return True
        cursor = self.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.Start if forward else QTextCursor.MoveOperation.End)
        self.setTextCursor(cursor)
        return self.find(text, flags)

    def count_matches(self, text, case=False):
        if not text:
            return 0
        n, pos, flags = 0, 0, self._flags(case)
        while True:
            found = self.document().find(text, pos, flags)
            if found.isNull():
                return n
            n, pos = n + 1, found.selectionEnd()

    def replace_current(self, text, replacement, case=False):
        """Replace the selected match (if the selection is one) and move to the next. Returns True when replaced."""
        cursor = self.textCursor()
        chosen = cursor.selectedText()
        same = chosen == text if case else chosen.lower() == text.lower()
        replaced = bool(text) and cursor.hasSelection() and same
        if replaced:
            cursor.insertText(replacement)
            self.setTextCursor(cursor)
        self.find_text(text, True, case)
        return replaced

    def replace_all(self, text, replacement, case=False):
        """Replace every match in one undo step. Returns how many."""
        if not text:
            return 0
        doc, flags, n, pos = self.document(), self._flags(case), 0, 0
        guard = QTextCursor(doc)
        guard.beginEditBlock()
        while True:
            found = doc.find(text, pos, flags)
            if found.isNull():
                break
            found.insertText(replacement)
            pos = found.position()
            n += 1
        guard.endEditBlock()
        return n

    def goto_line(self, number):
        block = self.document().findBlockByNumber(max(1, min(int(number), self.blockCount())) - 1)
        cursor = self.textCursor()
        cursor.setPosition(block.position())
        self.setTextCursor(cursor)
        self.centerCursor()
        self.setFocus()

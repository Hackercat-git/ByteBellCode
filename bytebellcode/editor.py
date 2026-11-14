"""The text editor widget: line numbers, current-line highlight, auto-indent, error-line marker."""
from pathlib import Path

from PyQt6.QtCore import QRect, QSize, Qt
from PyQt6.QtGui import QColor, QFont, QPainter, QTextCharFormat, QTextFormat
from PyQt6.QtWidgets import QPlainTextEdit, QTextEdit, QWidget

from . import theme
from .highlight import Highlighter, language_for

INDENT = "    "


class _Gutter(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.gutter_width(), 0)

    def paintEvent(self, event):
        self.editor.paint_gutter(event)


class CodeEditor(QPlainTextEdit):
    def __init__(self, path=None, parent=None):
        super().__init__(parent)
        self.setProperty("code", True)
        self.path = None
        self.error_line = None
        font = QFont("JetBrains Mono")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(11)
        self.setFont(font)
        self.setTabStopDistance(self.fontMetrics().horizontalAdvance(" ") * len(INDENT))
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.gutter = _Gutter(self)
        self.highlighter = Highlighter(self.document())
        self.blockCountChanged.connect(self._update_margin)
        self.updateRequest.connect(self._scroll_gutter)
        self.cursorPositionChanged.connect(self._refresh_marks)
        self.textChanged.connect(self.clear_error)
        self._update_margin()
        self._refresh_marks()
        if path:
            self.set_path(path)

    # ---- file handling
    def set_path(self, path):
        self.path = str(path) if path else None
        self.highlighter.set_language(language_for(self.path))

    @property
    def language(self):
        return self.highlighter.language

    def load(self, path):
        text = Path(path).read_text(encoding="utf-8", errors="replace")
        self.setPlainText(text)
        self.document().setModified(False)
        self.set_path(path)

    def save(self, path=None):
        target = Path(path or self.path)
        target.write_text(self.toPlainText(), encoding="utf-8", newline="\n")
        self.document().setModified(False)
        self.set_path(target)

    # ---- gutter
    def gutter_width(self):
        digits = max(3, len(str(self.blockCount())))
        return 14 + self.fontMetrics().horizontalAdvance("9") * digits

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
        super().resizeEvent(event)
        cr = self.contentsRect()
        self.gutter.setGeometry(QRect(cr.left(), cr.top(), self.gutter_width(), cr.height()))

    def paint_gutter(self, event):
        painter = QPainter(self.gutter)
        painter.fillRect(event.rect(), QColor(theme.BG))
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
                painter.drawText(0, top, self.gutter.width() - 8, height, Qt.AlignmentFlag.AlignRight, str(number + 1))
            block = block.next()
            top = bottom
            bottom = top + round(self.blockBoundingRect(block).height())
            number += 1

    # ---- line marks
    def _refresh_marks(self):
        marks = []
        cur = QTextEdit.ExtraSelection()
        cur.format.setBackground(QColor("#0D1A1D"))
        cur.format.setProperty(QTextFormat.Property.FullWidthSelection, True)
        cur.cursor = self.textCursor()
        cur.cursor.clearSelection()
        marks.append(cur)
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
        self.setExtraSelections(marks)
        self.gutter.update()

    def mark_error(self, line):
        self.error_line = line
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
            self._refresh_marks()

    # ---- typing helpers
    def keyPressEvent(self, event):
        key = event.key()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self._newline_with_indent()
            return
        if key == Qt.Key.Key_Tab and not event.modifiers():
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

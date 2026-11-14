from PyQt6.QtCore import Qt
from PyQt6.QtGui import QTextCursor
from PyQt6.QtTest import QTest

from bytebellcode.editor import CodeEditor


def end(editor):
    c = editor.textCursor()
    c.movePosition(QTextCursor.MoveOperation.End)
    editor.setTextCursor(c)


def test_enter_keeps_indent_and_adds_after_colon(qapp):
    e = CodeEditor()
    e.setPlainText("def f():")
    end(e)
    QTest.keyClick(e, Qt.Key.Key_Return)
    assert e.toPlainText() == "def f():\n    "
    QTest.keyClick(e, Qt.Key.Key_X)
    QTest.keyClick(e, Qt.Key.Key_Return)
    assert e.toPlainText().endswith("    x\n    ")


def test_tab_inserts_spaces(qapp):
    e = CodeEditor()
    QTest.keyClick(e, Qt.Key.Key_Tab)
    assert e.toPlainText() == "    "


def test_indent_and_unindent_selection(qapp):
    e = CodeEditor()
    e.setPlainText("a\nb\nc")
    e.selectAll()
    QTest.keyClick(e, Qt.Key.Key_Tab)
    assert e.toPlainText() == "    a\n    b\n    c"
    e.selectAll()
    QTest.keyClick(e, Qt.Key.Key_Backtab, Qt.KeyboardModifier.ShiftModifier)
    assert e.toPlainText() == "a\nb\nc"


def test_save_and_load_roundtrip(qapp, tmp_path):
    e = CodeEditor()
    e.setPlainText("print('x')\n")
    target = tmp_path / "t.py"
    e.save(target)
    assert target.read_text() == "print('x')\n"
    assert e.language == "python" and not e.document().isModified()
    f = CodeEditor()
    f.load(target)
    assert f.toPlainText() == "print('x')\n" and f.path == str(target)


def test_error_line_marker_clears_on_edit(qapp):
    e = CodeEditor()
    e.setPlainText("a\nb\nc")
    e.mark_error(2)
    assert e.error_line == 2 and e.textCursor().blockNumber() == 1
    e.insertPlainText("z")
    assert e.error_line is None

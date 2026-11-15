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


def type_text(editor, text):
    for ch in text:
        QTest.keyClicks(editor, ch)


def test_auto_close_and_type_over(qapp):
    e = CodeEditor()
    type_text(e, "print(")
    assert e.toPlainText() == "print()"
    type_text(e, ")")
    assert e.toPlainText() == "print()" and e.textCursor().position() == 7


def test_quotes_pair_but_not_in_words(qapp):
    e = CodeEditor()
    type_text(e, 'a = "')
    assert e.toPlainText() == 'a = ""'
    f = CodeEditor()
    type_text(f, "don't")
    assert f.toPlainText() == "don't"


def test_backspace_removes_empty_pair(qapp):
    e = CodeEditor()
    type_text(e, "[")
    assert e.toPlainText() == "[]"
    QTest.keyClick(e, Qt.Key.Key_Backspace)
    assert e.toPlainText() == ""


def test_selection_is_wrapped(qapp):
    e = CodeEditor()
    e.setPlainText("word")
    e.selectAll()
    type_text(e, "(")
    assert e.toPlainText() == "(word)"


def test_enter_between_braces(qapp):
    e = CodeEditor()
    type_text(e, "if x {")
    QTest.keyClick(e, Qt.Key.Key_Return)
    assert e.toPlainText() == "if x {\n    \n}"
    assert e.textCursor().blockNumber() == 1


def test_find_replace_goto_and_font(qapp):
    e = CodeEditor()
    e.setPlainText("Foo foo\nbar FOO\n")
    assert e.count_matches("foo") == 3 and e.count_matches("foo", case=True) == 1
    assert e.find_text("foo") and e.textCursor().selectedText().lower() == "foo"
    assert e.find_text("zzz") is False
    assert e.replace_all("foo", "x") == 3
    assert e.toPlainText() == "x x\nbar x\n"
    e.document().undo()
    assert e.toPlainText() == "Foo foo\nbar FOO\n"            # one undo step
    e.goto_line(2)
    assert e.textCursor().blockNumber() == 1
    e.goto_line(99)
    assert e.textCursor().blockNumber() == e.blockCount() - 1
    assert e.set_font_size(100) == 32 and e.set_font_size(1) == 8


def test_toggle_comment_python_and_c(qapp):
    e = CodeEditor("x.py")
    e.setPlainText("a = 1\n    b = 2\n\nc = 3")
    e.selectAll()
    e.toggle_comment()
    assert e.toPlainText() == "# a = 1\n#     b = 2\n\n# c = 3"
    e.selectAll()
    e.toggle_comment()
    assert e.toPlainText() == "a = 1\n    b = 2\n\nc = 3"
    c = CodeEditor("x.c")
    c.setPlainText("int a;")
    c.toggle_comment()
    assert c.toPlainText() == "// int a;"
    t = CodeEditor("notes.txt")
    t.setPlainText("hello")
    assert t.toggle_comment() is False and t.toPlainText() == "hello"


def test_changed_line_marks(qapp, tmp_path):
    f = tmp_path / "a.py"
    f.write_text("one\ntwo\nthree\n")
    e = CodeEditor()
    e.load(f)
    e.recompute_changes()
    assert e.changed_lines == set()
    e.setPlainText("one\nTWO\nthree\nfour\n")
    e.recompute_changes()
    assert e.changed_lines == {2} and e.added_lines == {4}
    e.save()
    assert e.changed_lines == set()


def test_error_word_gets_a_wavy_underline(qapp):
    e = CodeEditor("x.py")
    e.setPlainText("total = 1\nprint(totl)\n")
    e.mark_error(2, "totl")
    waves = [s for s in e.extraSelections() if s.format.underlineStyle() != s.format.UnderlineStyle.NoUnderline]
    assert len(waves) == 1 and waves[0].cursor.selectedText() == "totl"
    e.mark_error(2, "missing")
    assert not [s for s in e.extraSelections() if s.format.underlineStyle() != s.format.UnderlineStyle.NoUnderline]


def test_huge_file_has_no_colours_but_keeps_language(qapp, tmp_path):
    from bytebellcode import editor as editor_module
    f = tmp_path / "big.py"
    f.write_text("x = 1\n" * 10)
    old = editor_module.BIG_FILE
    editor_module.BIG_FILE = 20
    try:
        e = CodeEditor()
        e.load(f)
        assert e.too_big and e.language == "python" and e.highlighter.language is None
    finally:
        editor_module.BIG_FILE = old


def test_light_theme_switches_colours(qapp):
    from bytebellcode import theme
    e = CodeEditor("x.py")
    theme.set_mode("light")
    try:
        e.refresh_theme()
        assert theme.BG == "#FFFFFF" and e.highlighter.formats["keyword"].foreground().color().name() == "#006c84"
        assert "#FFFFFF" in theme.stylesheet()
    finally:
        theme.set_mode("dark")
    e.refresh_theme()
    assert e.highlighter.formats["keyword"].foreground().color().name() == "#00e5ff"

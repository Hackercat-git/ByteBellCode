"""0.6: choose Python / venv, several cursors, git changes in the gutter, split view, language server."""
import os
import sys

from PyQt6.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt6.QtGui import QKeyEvent, QMouseEvent, QTextCursor

from bytebellcode import runner, venvs
from bytebellcode.app import MainWindow
from bytebellcode.editor import CodeEditor


def key(editor, k, text="", mods=Qt.KeyboardModifier.NoModifier):
    editor.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, k, mods, text))


def editor_with(text):
    e = CodeEditor()
    e.insertPlainText(text)
    e.document().setModified(False)
    return e


def put_cursor(editor, pos):
    c = editor.textCursor()
    c.setPosition(pos)
    editor.setTextCursor(c)


# ---- Python / virtual environments
def make_venv(root, name=".venv"):
    folder = root / name
    (folder / ("Scripts" if os.name == "nt" else "bin")).mkdir(parents=True)
    (folder / "pyvenv.cfg").write_text("home = x\n")
    py = folder / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python3")
    py.write_text("")
    return str(py)


def test_project_venvs_found(tmp_path):
    py = make_venv(tmp_path)
    (tmp_path / "plain").mkdir()
    found = venvs.project_venvs(tmp_path)
    assert found == [(".venv (venv)", py)]
    assert venvs.venv_python(tmp_path / "plain") is None


def test_runner_uses_chosen_python(tmp_path):
    runner.forget_tools()
    runner.set_python(sys.executable)
    assert runner.find_python() == sys.executable
    runner.forget_tools()                      # the choice survives clearing the lookups
    assert runner.chosen_python() == sys.executable
    runner.set_python(None)
    assert runner.chosen_python() is None


def test_window_picks_project_venv_automatically(qapp, tmp_path):
    py = make_venv(tmp_path)
    w = MainWindow()
    assert w.apply_python_choice(str(tmp_path)) == py
    assert runner.chosen_python() == py
    other = tmp_path / "empty"
    other.mkdir()
    assert w.apply_python_choice(str(other)) is None
    w.close()


# ---- several cursors
def test_select_next_occurrence_and_type(qapp):
    e = editor_with("cat dog cat bird cat")
    put_cursor(e, 1)
    assert e.select_next_occurrence()               # selects the word under the cursor
    assert e.textCursor().selectedText() == "cat"
    assert e.select_next_occurrence() and e.select_next_occurrence()
    assert len(e.all_cursors()) == 3
    assert not e.select_next_occurrence()           # no fourth match: nothing new
    key(e, Qt.Key.Key_X, "x")
    assert e.toPlainText() == "x dog x bird x"
    key(e, Qt.Key.Key_Escape)
    assert e.extra_cursors == []
    e.close()


def test_cursor_on_next_lines_types_everywhere(qapp):
    e = editor_with("a\nb\nc")
    put_cursor(e, 0)
    e.add_cursor_line(1)
    e.add_cursor_line(1)
    assert len(e.all_cursors()) == 3
    key(e, Qt.Key.Key_Greater, ">")
    assert e.toPlainText() == ">a\n>b\n>c"
    key(e, Qt.Key.Key_Backspace)
    assert e.toPlainText() == "a\nb\nc"
    e.undo()
    assert e.toPlainText() == ">a\n>b\n>c"       # one undo step for all cursors
    e.close()


def test_alt_click_adds_cursor_and_plain_click_removes(qapp):
    e = editor_with("hello world")
    e.resize(400, 200)
    e.show()
    point = e.cursorRect(e.cursorForPosition(QPoint(2, 5))).center()
    pos = QPointF(point.x() + 60, point.y())
    alt = QMouseEvent(QEvent.Type.MouseButtonPress, pos, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.AltModifier)
    e.mousePressEvent(alt)
    assert len(e.extra_cursors) == 1
    plain = QMouseEvent(QEvent.Type.MouseButtonPress, pos, Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                        Qt.KeyboardModifier.NoModifier)
    e.mousePressEvent(plain)
    assert e.extra_cursors == []
    e.close()


def test_multi_cursor_enter_and_arrows(qapp):
    e = editor_with("  a\n  b")
    put_cursor(e, 3)
    e.add_cursor(len("  a\n  b"))
    key(e, Qt.Key.Key_Return, "\r")
    assert e.toPlainText() == "  a\n  \n  b\n  "
    key(e, Qt.Key.Key_Left)
    assert all(c.positionInBlock() == 1 for c in e.all_cursors())
    e.close()


def test_cursor_merge_when_they_meet(qapp):
    e = editor_with("ab")
    put_cursor(e, 1)
    e.add_cursor(2)
    key(e, Qt.Key.Key_Left)                         # both end up at 0 and 1: still two
    assert len(e.all_cursors()) == 2
    key(e, Qt.Key.Key_Left)                         # now 0 and 0: merged
    assert e.extra_cursors == []
    assert e.textCursor().position() == 0
    e.close()


def test_main_cursor_unchanged_api(qapp):
    e = editor_with("x")
    assert e.textCursor().position() == 1
    assert isinstance(e.textCursor(), QTextCursor)
    e.close()


# ---- git changes in the gutter
def git(cwd, *args):
    import subprocess
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=cwd, check=True, capture_output=True)


def test_gutter_compares_with_last_commit(qapp, tmp_path):
    import shutil
    if not shutil.which("git"):
        import pytest
        pytest.skip("no git")
    git(tmp_path, "init", "-q")
    f = tmp_path / "a.py"
    f.write_text("one\ntwo\nthree\n")
    git(tmp_path, "add", "a.py")
    git(tmp_path, "commit", "-qm", "first")
    e = CodeEditor()
    e.load(str(f))
    assert e.git_head == "one\ntwo\nthree\n"
    e.insertPlainText("zero\n")                     # at the start: a new line
    e.recompute_changes()
    assert e.added_lines == {1}
    e.save()                                        # saving does not clear the marks: the commit is the reference
    assert e.added_lines == {1}
    git(tmp_path, "add", "a.py")
    git(tmp_path, "commit", "-qm", "second")
    e.refresh_git_baseline()
    assert e.added_lines == set() and e.changed_lines == set()
    c = e.textCursor()
    c.setPosition(len("zero\n"))
    c.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
    c.insertText("TWO")
    c.movePosition(QTextCursor.MoveOperation.NextBlock)
    c.movePosition(QTextCursor.MoveOperation.NextBlock)
    c.select(QTextCursor.SelectionType.BlockUnderCursor)
    c.removeSelectedText()                          # delete "three"
    e.recompute_changes()
    assert 2 in e.changed_lines
    assert e.deleted_lines
    e.document().setModified(False)
    e.close()


def test_untracked_file_compares_with_saved_text(qapp, tmp_path):
    f = tmp_path / "n.py"
    f.write_text("a\n")
    e = CodeEditor()
    e.load(str(f))
    assert e.git_head is None
    e.insertPlainText("x")
    e.recompute_changes()
    assert e.changed_lines == {1}
    e.document().setModified(False)
    e.close()


# ---- split view
def test_split_view_shares_the_document(qapp, tmp_path):
    f = tmp_path / "s.py"
    f.write_text("print(1)\n")
    w = MainWindow()
    w.open_path(str(f))
    src = w.current()
    w.toggle_split()
    view = w.split_view
    assert view is not None and view.document() is src.document()
    view.insertPlainText("# hi\n")
    assert src.toPlainText().startswith("# hi") or "# hi" in src.toPlainText()
    assert w.act_split.isChecked()
    w.zoom(1)
    assert view.font_size() == src.font_size()
    src.document().setModified(False)
    w.close_tab(w.tabs.indexOf(src))                 # closing the file closes its second view
    assert w.split_view is None
    w.close()


def test_split_view_toggles_off(qapp):
    w = MainWindow()
    w.toggle_split()
    assert w.split_view is not None
    w.toggle_split()
    assert w.split_view is None and not w.act_split.isChecked()
    w.close()

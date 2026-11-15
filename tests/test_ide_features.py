"""Palette, outline, snippets, formatter, line editing, replace in files and the debugger."""
from bytebellcode import debugger, formatter, outline, palette, snippets
from bytebellcode.app import MainWindow
from bytebellcode.editor import CodeEditor
from bytebellcode.searchpanel import replace_in_files
from conftest import wait_for


# ---- palette
def test_fuzzy_prefers_close_matches():
    assert palette.fuzzy("sf", "Save file") is not None
    assert palette.fuzzy("zzz", "Save file") is None
    assert palette.fuzzy("run", "Run") > palette.fuzzy("run", "Format the project, then run")
    assert palette.fuzzy("", "anything") == 0


def test_project_files_skips_cache_folders(tmp_path):
    (tmp_path / "a.py").write_text("")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text("")
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "b.py").write_text("")
    names = {p.replace("\\", "/") for p in palette.project_files(tmp_path)}
    assert names == {"a.py", "src/b.py"}


def test_palette_filters_and_returns_choice(qapp):
    dialog = palette.Palette(None, [("Save file", 1), ("Run", 2), ("Open folder", 3)])
    dialog.edit.setText("run")
    assert dialog.list.count() == 1
    dialog.accept_current()
    assert dialog.chosen == 2


def test_command_palette_lists_menu_actions(qapp):
    w = MainWindow()
    labels = [label for label, _act in palette.command_entries(w.all_actions())]
    assert any(label.startswith("Save") for label in labels)
    assert any(label.startswith("Format file") for label in labels)
    assert any("Debug" in label for label in labels)
    w.close()


# ---- outline
def test_outline_python_and_java():
    py = "class A:\n    def f(self):\n        pass\n\nasync def g():\n    pass\n"
    assert [(n, k, name, d) for n, k, name, d in outline.symbols(py, "python")] == [
        (1, "class", "A", 0), (2, "def", "f", 1), (5, "def", "g", 0)]
    java = "public class Main {\n    public static void main(String[] args) {\n    }\n}\n"
    names = [s[2] for s in outline.symbols(java, "java")]
    assert names == ["Main", "main"]
    assert outline.symbols("x = 1", None) == []


def test_outline_panel_jumps(qapp):
    e = CodeEditor("x.py")
    e.insertPlainText("def one():\n    pass\n\ndef two():\n    pass\n")
    panel = outline.OutlinePanel(None)
    panel.watch(e)
    assert panel.count() == 2
    panel.jump(panel.item(1))
    assert e.textCursor().blockNumber() == 3


# ---- snippets
def test_snippet_expansion_text():
    text, offset = snippets.expand("python", "for")
    assert text.startswith("for i in range(") and offset == len("for i in range(")
    assert snippets.expand("python", "nonsense") is None


def test_tab_expands_snippet_with_indent(qapp):
    e = CodeEditor("x.py")
    e.insertPlainText("if x:\n    for")
    assert e.try_snippet()
    text = e.toPlainText()
    assert text == "if x:\n    for i in range():\n        pass"
    assert e.textCursor().positionInBlock() == len("    for i in range(")
    e2 = CodeEditor("y.py")
    e2.insertPlainText("print(for")
    assert not e2.try_snippet()           # not at the start of a line
    e3 = CodeEditor("z.py")
    e3.insertPlainText("hello")
    assert not e3.try_snippet()           # not a snippet word


# ---- line editing
def test_duplicate_move_delete_line(qapp):
    e = CodeEditor("x.py")
    e.insertPlainText("a\nb\nc")
    e.goto_line(2)
    e.duplicate_line()
    assert e.toPlainText() == "a\nb\nb\nc"
    e.goto_line(1)
    e.move_line(1)
    assert e.toPlainText() == "b\na\nb\nc"
    assert e.textCursor().blockNumber() == 1
    e.move_line(-1)
    assert e.toPlainText() == "a\nb\nb\nc"
    e.goto_line(4)
    e.delete_line()
    assert e.toPlainText() == "a\nb\nb"
    e.goto_line(1)
    e.delete_line()
    assert e.toPlainText() == "b\nb"


def test_breakpoints_toggle(qapp):
    e = CodeEditor("x.py")
    e.insertPlainText("a\nb\nc")
    e.toggle_breakpoint(2)
    e.toggle_breakpoint(3)
    e.toggle_breakpoint(2)
    assert e.breakpoints == {3}


def test_comment_prefix_for_new_languages(qapp):
    e = CodeEditor("x.rs")
    e.insertPlainText("let a = 1;")
    e.toggle_comment()
    assert e.toPlainText().startswith("// ")


# ---- formatter
def test_tidy_and_json():
    assert formatter.tidy("a  \r\nb\t\n\n\n") == "a\nb\n"
    out, how = formatter.format_text('{"a":1,"b":[1,2]}', "json")
    assert how == "json" and out == '{\n  "a": 1,\n  "b": [\n    1,\n    2\n  ]\n}\n'
    out, how = formatter.format_text("{broken", "json")
    assert how == "tidy"
    out, how = formatter.format_text("x = 1   \n", "nothing")
    assert (out, how) == ("x = 1\n", "tidy")


def test_format_current_replaces_text_once(qapp):
    w = MainWindow()
    w.new_file()
    e = w.current()
    e.insertPlainText("hello   \n\n\n")
    w.format_current()
    assert e.toPlainText().endswith("\n") and "   " not in e.toPlainText()
    e.undo()
    assert e.toPlainText() == "hello   \n\n\n"           # one undo step brings it all back
    e.document().setModified(False)
    w.close()


# ---- replace in files
def test_replace_in_files(tmp_path):
    (tmp_path / "a.txt").write_text("foo bar foo\n")
    (tmp_path / "b.txt").write_text("nothing\n")
    (tmp_path / "keep.txt").write_text("foo\n")
    changed, total, skipped = replace_in_files(tmp_path, "foo", "baz", skip=[tmp_path / "keep.txt"])
    assert total == 2 and len(changed) == 1 and len(skipped) == 1
    assert (tmp_path / "a.txt").read_text() == "baz bar baz\n"
    assert (tmp_path / "keep.txt").read_text() == "foo\n"
    changed, total, _ = replace_in_files(tmp_path, r"(b)(az)", r"\2\1", regex=True)
    assert (tmp_path / "a.txt").read_text() == "azb bar azb\n"


# ---- debugger helpers and a real session
def test_debugger_parsing():
    assert debugger.last_stop("> /tmp/x.py(3)<module>()\n-> a = 1\n(Pdb) ") == ("/tmp/x.py", 3)
    assert debugger.last_stop("nothing") is None
    visible, variables = debugger.split_output('(Pdb) @@VARS {"a": "1"}\n(Pdb) ')
    assert variables == {"a": "1"} and "@@VARS" not in visible
    assert debugger.breakpoint_commands("C:\\a\\b.py", {5, 2}) == ["b C:/a/b.py:2", "b C:/a/b.py:5"]


def test_debug_session_stops_at_breakpoint_and_steps(qapp, tmp_path):
    f = tmp_path / "d.py"
    f.write_text("a = 1\nb = a + 1\nc = b * 10\nprint('total', c)\n")
    w = MainWindow()
    w.open_path(f)
    editor = w.current()
    editor.toggle_breakpoint(3)
    w.debug_current()
    assert w.debugging
    assert wait_for(qapp, lambda: editor.debug_line == 3), "did not stop at the breakpoint"
    assert wait_for(qapp, lambda: w.variables.topLevelItemCount() >= 2)
    names = {w.variables.topLevelItem(i).text(0): w.variables.topLevelItem(i).text(1) for i in range(w.variables.topLevelItemCount())}
    assert names["a"] == "1" and names["b"] == "2"
    assert w.act_step_over.isEnabled()
    w.act_step_over.trigger()
    assert wait_for(qapp, lambda: editor.debug_line == 4)
    w.act_continue.trigger()
    assert wait_for(qapp, lambda: not w.debugging), "debugger did not close after the program ended"
    assert "total 20" in w.output.toPlainText()
    assert editor.debug_line is None and not w.act_step_over.isEnabled()
    editor.document().setModified(False)
    w.close()


def test_debug_without_breakpoints_waits_at_first_line(qapp, tmp_path):
    f = tmp_path / "e.py"
    f.write_text("x = 5\ny = x + 1\n")
    w = MainWindow()
    w.open_path(f)
    editor = w.current()
    w.debug_current()
    assert wait_for(qapp, lambda: editor.debug_line == 1)
    w.act_step_into.trigger()
    assert wait_for(qapp, lambda: editor.debug_line == 2)
    w.runner.stop()
    assert wait_for(qapp, lambda: not w.debugging)
    editor.document().setModified(False)
    w.close()


def test_debug_refuses_other_languages(qapp, tmp_path):
    f = tmp_path / "x.js"
    f.write_text("1\n")
    w = MainWindow()
    w.open_path(f)
    w.debug_current()
    assert not w.debugging and "Python" in w.card.text()
    w.current().document().setModified(False)
    w.close()


# ---- folding, brackets
CODE = "def f():\n    a = 1\n\n    b = 2\nx = 3\nclass C:\n    def g(self):\n        pass\n"


def test_fold_and_unfold(qapp):
    e = CodeEditor("x.py")
    e.insertPlainText(CODE)
    assert e.fold_end(0) == 3 and e.fold_end(4) is None and e.foldable(0) and not e.foldable(4)
    assert e.toggle_fold(0)
    doc = e.document()
    assert [doc.findBlockByNumber(n).isVisible() for n in range(5)] == [True, False, False, False, True]
    e.toggle_fold(0)
    assert all(doc.findBlockByNumber(n).isVisible() for n in range(doc.blockCount()))
    assert not e.toggle_fold(4)                  # nothing indented below it


def test_fold_all_and_cursor_reveals(qapp):
    e = CodeEditor("x.py")
    e.insertPlainText(CODE)
    e.fold_all()
    assert e.folded == {0, 5}
    e.goto_line(3)                               # a jump into folded code opens the fold
    assert not e.folded and e.document().findBlockByNumber(2).isVisible()
    e.fold_all()
    e.insertPlainText("z")                       # editing never happens inside hidden text
    assert not e.folded


def test_matching_brackets(qapp):
    e = CodeEditor("x.py")
    e.insertPlainText("f(a[1], (2))")
    cursor = e.textCursor()
    cursor.setPosition(2)                        # right after the first "("
    e.setTextCursor(cursor)
    assert e.matching_brackets() == (1, 11)
    cursor.setPosition(4)
    e.setTextCursor(cursor)                      # right after "["
    assert e.matching_brackets() == (3, 5)
    cursor.setPosition(0)
    e.setTextCursor(cursor)
    assert e.matching_brackets() is None


# ---- run arguments, tests detection, options
def test_split_args():
    from bytebellcode import runner
    assert runner.split_args("") == [] and runner.split_args("  a  b ") == ["a", "b"]
    assert runner.split_args('--name "Milan Jansen" x') == ["--name", "Milan Jansen", "x"]


def test_run_with_arguments(qapp, tmp_path):
    from bytebellcode import runner
    f = tmp_path / "args.py"
    f.write_text("import sys\nprint('ARGS', sys.argv[1:])\n")
    r = runner.Runner()
    out, done = [], []
    r.output.connect(lambda t, e: out.append(t))
    r.finished.connect(lambda *a: done.append(a))
    r.start(f, args='one "two words"')
    assert wait_for(qapp, lambda: done)
    assert "ARGS ['one', 'two words']" in "".join(out)


def test_run_args_are_remembered_per_file(qapp, tmp_path):
    w = MainWindow()
    w.set_run_args(tmp_path / "a.py", "--fast")
    w.set_run_args(tmp_path / "b.py", "x")
    assert w.run_args(tmp_path / "a.py") == "--fast" and w.run_args(tmp_path / "c.py") == ""
    w.set_run_args(tmp_path / "a.py", "")
    assert w.run_args(tmp_path / "a.py") == ""
    w.close()


def test_detect_test_command(tmp_path):
    from bytebellcode import testrun
    assert testrun.detect(tmp_path) is None
    (tmp_path / "go.mod").write_text("module x")
    assert testrun.detect(tmp_path) == ("go test ./...", "go")
    other = tmp_path / "js"
    other.mkdir()
    (other / "package.json").write_text('{"scripts": {"test": "jest"}}')
    assert testrun.detect(other) == ("npm test", "npm")
    py = tmp_path / "py"
    (py / "tests").mkdir(parents=True)
    cmd, name = testrun.detect(py)
    assert name == "pytest" and cmd.endswith("-m pytest -q")


def test_run_tests_in_terminal(qapp, tmp_path):
    (tmp_path / "test_ok.py").write_text("def test_a():\n    assert 1 + 1 == 2\n")
    w = MainWindow()
    w.set_folder(str(tmp_path))
    assert w.run_tests()
    ok = wait_for(qapp, lambda: "passed" in w.terminal.output.toPlainText(), timeout=60)
    assert ok, w.terminal.output.toPlainText()
    w.close()


def test_run_tests_without_tests_shows_card(qapp, tmp_path):
    w = MainWindow()
    w.set_folder(str(tmp_path))
    assert w.run_tests() is None
    assert "No tests" in w.card.text()
    w.close()


def test_format_on_save_and_recent_and_wrap(qapp, tmp_path):
    f = tmp_path / "s.json"
    f.write_text('{"a":1}')
    w = MainWindow()
    editor = w.open_path(f)
    assert str(f.resolve()) in w.settings.value("recent", [], type=list)
    w.act_format_on_save.setChecked(True)
    w.toggle_format_on_save()
    assert w.save(editor)
    assert f.read_text() == '{\n  "a": 1\n}\n'
    w.act_wrap.setChecked(True)
    w.toggle_wrap()
    from PyQt6.QtWidgets import QPlainTextEdit
    assert editor.lineWrapMode() == QPlainTextEdit.LineWrapMode.WidgetWidth
    w.fill_recent()
    assert w.recent_menu.actions()
    w.close()

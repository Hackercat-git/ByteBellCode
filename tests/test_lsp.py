"""Language server client: wire format, and a whole session against the fake server in tests/fake_lsp.py."""
import sys
from pathlib import Path

from PyQt6.QtCore import QEvent, Qt
from PyQt6.QtGui import QKeyEvent, QTextCursor

from bytebellcode import lsp
from bytebellcode.app import MainWindow
from bytebellcode.editor import CodeEditor
from PyQt6.QtWidgets import QApplication

from conftest import wait_for


def wait(condition, ms=8000):
    return wait_for(QApplication.instance(), condition, ms / 1000)

FAKE = [sys.executable, str(Path(__file__).parent / "fake_lsp.py")]


def test_message_framing_roundtrip_and_split_reads():
    data = lsp.encode({"id": 1, "result": "héllo"}) + lsp.encode({"id": 2})
    d = lsp.Decoder()
    assert d.feed(data[:10]) == []                       # not complete yet
    got = d.feed(data[10:])
    assert [m["id"] for m in got] == [1, 2] and got[0]["result"] == "héllo"


def test_uri_conversion(tmp_path):
    p = tmp_path / "a b.py"
    assert Path(lsp.uri_to_path(lsp.path_to_uri(p))) == p.resolve()
    assert lsp.uri_to_path("file:///C:/proj/x.py").replace("\\", "/") == "C:/proj/x.py"


def test_result_parsers():
    assert lsp.plain_snippet("print(${1:value})$0") == "print(value)"
    items = lsp.completion_items({"items": [{"label": "a"}, {"label": "b", "insertText": "bb"}]})
    assert items == [("a", "a", ""), ("b", "bb", "")]
    assert lsp.completion_items(None) == []
    assert lsp.locations({"uri": "file:///x.py", "range": {"start": {"line": 2, "character": 1}}})[0][1:] == (2, 1)
    assert lsp.hover_text({"contents": {"kind": "markdown", "value": "```python\nx: int\n```"}}) == "x: int"
    assert lsp.hover_text({"contents": ["a", {"value": "b"}]}) == "a\nb"


def test_find_server_returns_none_for_unknown_language():
    assert lsp.find_server("brainfuck") is None


def make_window(tmp_path, text):
    f = tmp_path / "m.py"
    f.write_text(text)
    w = MainWindow()
    w.settings.setValue("folder", str(tmp_path))
    w.lsp.argv_override["python"] = FAKE
    w.open_path(str(f))
    return w, w.current()


def test_errors_completion_definition_and_hover(qapp, tmp_path):
    w, e = make_window(tmp_path, "def hello_world():\n    BAD\n")
    assert wait(lambda: e.diagnostics, 8000), "no diagnostics from the language server"
    assert e.diagnostics[0]["line"] == 1 and e.diagnostics[0]["severity"] == "error"
    assert e.diagnostic_counts() == (1, 0)
    waves = [s for s in e.extraSelections() if s.format.underlineStyle() != s.format.UnderlineStyle.NoUnderline]
    assert waves and waves[0].cursor.selectedText() == "BAD"
    assert e.diagnostics_at(e.document().findBlockByNumber(1).position() + 5) == ["error: BAD is not allowed"]
    assert wait(lambda: w.lsp.status(e) == "python" or w.lsp.status(e), 3000)

    # typing a new error is reported after the change is sent
    e.moveCursor(QTextCursor.MoveOperation.End)
    e.insertPlainText("BAD\n")
    assert wait(lambda: e.diagnostic_counts()[0] == 2, 8000)
    e.undo()
    e.undo()
    assert wait(lambda: e.diagnostic_counts()[0] <= 1, 8000)

    # completion: "hel" matches hello_world and help_me (the snippet is turned into plain text)
    e.setPlainText("hel")
    e.document().setModified(False)
    e.moveCursor(QTextCursor.MoveOperation.End)
    e.complete()
    assert wait(lambda: e._lsp_texts, 8000)
    assert e._lsp_texts == {"hello_world": "hello_world", "help_me": "help_me(x)"}
    e.insert_completion("help_me")
    assert e.toPlainText() == "help_me(x)"

    # go to definition: the fake server answers "line 0, column 4" and the window jumps there
    seen = []
    w.lsp.jump.disconnect()
    w.lsp.jump.connect(lambda path, line, col: seen.append((Path(path).name, line, col)))
    assert e.go_to_definition()
    assert wait(lambda: seen, 8000)
    assert seen[0] == ("m.py", 0, 4)

    # hover text
    shown = []
    assert w.lsp.hover(e, shown.append)
    assert wait(lambda: shown, 8000) and shown[0] == "def f()"

    # switching the language server off clears the marks
    w.act_lsp.setChecked(False)
    w.toggle_lsp()
    assert e.diagnostics == []
    e.document().setModified(False)
    w.close()


def test_without_server_the_editor_works_as_before(qapp, tmp_path):
    f = tmp_path / "plain.py"
    f.write_text("value = 1\nval")
    w = MainWindow()
    w.lsp.argv_override.clear()
    w.lsp.server_for = lambda language: None
    w.open_path(str(f))
    e = w.current()
    assert e.lsp is None or w.lsp.client_for(e) is None
    e.moveCursor(QTextCursor.MoveOperation.End)
    assert e.complete() == ["value"]                    # the word completion of the editor itself
    assert not e.go_to_definition()
    e.document().setModified(False)
    w.close()


def test_f12_key_and_ctrl_i_are_wired(qapp):
    e = CodeEditor()
    called = []
    e.go_to_definition = lambda: called.append("def")
    e.show_info = lambda: called.append("info")
    e.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_F12, Qt.KeyboardModifier.NoModifier))
    e.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_I, Qt.KeyboardModifier.ControlModifier))
    assert called == ["def", "info"]
    e.close()

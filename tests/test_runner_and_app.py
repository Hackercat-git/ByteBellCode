import shutil
import sys

import pytest

from bytebellcode import runner
from bytebellcode.app import EXAMPLES, MainWindow
from conftest import wait_for


def run(qapp, path, stdin=None):
    r = runner.Runner()
    out, done = [], []
    r.output.connect(lambda t, err: out.append(t))
    r.finished.connect(lambda code, errs, stopped: done.append((code, errs, stopped)))
    r.start(path)
    if stdin is not None:
        r.send(stdin)
    assert wait_for(qapp, lambda: done), "runner did not finish"
    return "".join(out), done[0]


def test_run_python_ok(qapp, tmp_path):
    f = tmp_path / "ok.py"
    f.write_text("print('hi there')\n")
    out, (code, errs, stopped) = run(qapp, f)
    assert code == 0 and "hi there" in out and not stopped


def test_run_python_error_collects_stderr(qapp, tmp_path):
    f = tmp_path / "bad.py"
    f.write_text("x = 1\nprint(y)\n")
    out, (code, errs, _) = run(qapp, f)
    assert code != 0 and "NameError" in errs and "line 2" in errs


def test_run_python_with_input(qapp, tmp_path):
    f = tmp_path / "ask.py"
    f.write_text("n = input('name? ')\nprint('hello', n)\n")
    out, (code, _, _) = run(qapp, f, stdin="Milan")
    assert code == 0 and "hello Milan" in out


def test_stop(qapp, tmp_path):
    f = tmp_path / "loop.py"
    f.write_text("import time\nprint('start', flush=True)\ntime.sleep(60)\n")
    r = runner.Runner()
    done, out = [], []
    r.output.connect(lambda t, e: out.append(t))
    r.finished.connect(lambda *a: done.append(a))
    r.start(f)
    assert wait_for(qapp, lambda: "start" in "".join(out))
    r.stop()
    assert wait_for(qapp, lambda: done)
    assert done[0][2] is True


def test_missing_tool_detected(tmp_path):
    f = tmp_path / "a.go"
    f.write_text("package main")
    expected = None if shutil.which("go") else "go"
    assert runner.missing_tool(f) == expected
    assert runner.missing_tool(tmp_path / "a.py") is None
    assert runner.runnable(tmp_path / "a.py") and not runner.runnable(tmp_path / "a.txt")


@pytest.mark.skipif(shutil.which("gcc") is None, reason="gcc not installed")
def test_run_c_compiles_then_runs(qapp):
    out, (code, _, _) = run(qapp, EXAMPLES / "hello.c")
    assert code == 0 and "Hello from C!" in out


def test_app_runs_example_and_explains_error(qapp, tmp_path):
    w = MainWindow()
    w.settings.setValue("learn", True)
    w.act_learn.setChecked(True)
    w.open_path(EXAMPLES / "fix_me.py")
    editor = w.current()
    assert editor.language == "python"
    w.run_current()
    assert wait_for(qapp, lambda: w.act_run.isEnabled() and "errors" in w.output.toPlainText())
    assert not w.card.isHidden()
    assert "totl" in w.card.text()
    assert editor.error_line == 3
    w.close()


def test_app_run_ok_shows_done(qapp):
    w = MainWindow()
    w.open_path(EXAMPLES / "hello.py")
    w.run_current()
    assert wait_for(qapp, lambda: "What is your name?" in w.output.toPlainText())
    w.stdin.setText("Nik")
    w.send_input()
    assert wait_for(qapp, lambda: "Done" in w.output.toPlainText())
    assert "Hello, Nik" in w.output.toPlainText()
    w.close()


def test_app_untitled_unrunnable_and_tab_reuse(qapp, tmp_path):
    w = MainWindow()
    assert w.tabs.count() == 1
    f = tmp_path / "n.txt"
    f.write_text("hello")
    w.open_path(f)
    assert w.tabs.count() == 1            # empty untitled tab was replaced
    w.open_path(f)
    assert w.tabs.count() == 1            # same file is not opened twice
    w.run_current()
    assert "Cannot run" in w.output.toPlainText()
    w.close()


def test_python_executable_is_used():
    assert runner.build_steps("x.py", "/tmp")[0][0] == sys.executable


def test_session_restored_and_zoom_remembered(qapp, tmp_path):
    a = tmp_path / "a.py"
    b = tmp_path / "b.py"
    a.write_text("print(1)\n")
    b.write_text("print(2)\n")
    w = MainWindow()
    w.open_path(a)
    w.open_path(b)
    w.zoom(2)
    w.close()
    w2 = MainWindow()
    assert [w2.tabs.widget(i).path for i in range(w2.tabs.count())] == [str(a.resolve()), str(b.resolve())]
    assert w2.current().font_size() == 13
    w2.close()


def test_findbar_in_app(qapp):
    w = MainWindow()
    w.current().setPlainText("one two one")
    w.findbar.show_bar(True)
    assert not w.findbar.isHidden()
    w.findbar.find_field.setText("one")
    assert w.findbar.status.text() == "2 matches"
    w.findbar.replace_field.setText("1")
    w.findbar.replace_all()
    assert w.current().toPlainText() == "1 two 1"
    w.findbar.close_bar()
    assert w.findbar.isHidden()
    w.current().document().setModified(False)   # otherwise close() asks to save and blocks the test
    w.close()

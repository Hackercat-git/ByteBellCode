import shutil
import subprocess

import pytest

from bytebellcode import gitpanel, secrets_scan, tools
from bytebellcode.app import MainWindow
from bytebellcode.editor import CodeEditor
from bytebellcode.searchpanel import search_files
from bytebellcode.terminal import TerminalPanel
from conftest import wait_for

needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")


# ---- tools ---------------------------------------------------------------------------------------------

def test_encoders_roundtrip():
    for enc, dec in (("b64e", "b64d"), ("hexe", "hexd"), ("urle", "urld"), ("bine", "bind")):
        text = "Hello, wereld! é"
        assert tools.apply(dec, tools.apply(enc, text)) == text
    assert tools.apply("rot13", tools.apply("rot13", "Secret")) == "Secret"
    assert tools.apply("caesar", "abc xyz", "3") == "def abc"
    assert tools.apply("xord", tools.apply("xore", "flag{x}", "k"), "k") == "flag{x}"
    assert tools.apply("md5", "") == "d41d8cd98f00b204e9800998ecf8427e"
    assert tools.apply("sha256", "abc").startswith("ba7816bf")


def test_tool_errors_are_readable():
    with pytest.raises(tools.ToolError):
        tools.apply("hexd", "zz")
    with pytest.raises(tools.ToolError):
        tools.apply("xore", "a", "")
    with pytest.raises(tools.ToolError):
        tools.apply("bind", "102")
    assert tools.apply("b64d", "SGVsbG8") == "Hello"          # missing padding is fixed


def test_hexdump_format():
    dump = tools.hexdump(b"ABC\x00\xff" + bytes(range(32, 44)))
    first = dump.splitlines()[0]
    assert first.startswith("00000000  41 42 43 00 ff 20") and first.endswith("|ABC.. !\"#$%&'()*|")
    assert len(dump.splitlines()) == 2


# ---- secrets -------------------------------------------------------------------------------------------

def test_secret_filenames():
    risky = secrets_scan.risky_filenames(["a/.env", "b/key.pem", "c/main.py", "d/.env.example", "e/my_credentials.json"])
    assert risky == ["a/.env", "b/key.pem", "e/my_credentials.json"]


def test_secret_text_detection():
    text = 'x = 1\npassword = "hunter2hunter2"\nnote = "password = \\"example123\\""\nk = "AKIAABCDEFGHIJKLMNOP"\n'
    hits = secrets_scan.scan_text(text)
    assert (2, "password in code") in hits and (4, "AWS access key") in hits
    assert not secrets_scan.scan_text('password = "changeme123"\nprint("hello")\n')


def test_saving_a_secret_warns(qapp, tmp_path):
    w = MainWindow()
    ed = w.open_path(tmp_path / "x.py") if (tmp_path / "x.py").write_text("a = 1\n") else None
    ed.insertPlainText('token = "ghp_' + "a" * 36 + '"\n')
    w.save(ed)
    assert "secret" in w.card.text().lower() and not w.card.isHidden()
    w.close()


# ---- search --------------------------------------------------------------------------------------------

def test_search_files(tmp_path):
    (tmp_path / "a.py").write_text("hello\nWorld hello\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.txt").write_text("nothing\nHELLO there\n")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "skip.js").write_text("hello\n")
    (tmp_path / "bin.dat").write_bytes(b"\0\0hello")
    found = [(p.name, n) for p, n, _t in search_files(tmp_path, "hello")]
    assert found == [("a.py", 1), ("a.py", 2), ("b.txt", 2)]
    assert [(p.name, n) for p, n, _t in search_files(tmp_path, "hello", case=True)] == [("a.py", 1), ("a.py", 2)]
    assert [n for _p, n, _t in search_files(tmp_path, r"^wor", regex=True)] == [2]
    assert list(search_files(tmp_path, "([unclosed", regex=True)) == []
    assert len(list(search_files(tmp_path, "hello", limit=1))) == 1


def test_search_panel_in_app(qapp, tmp_path):
    (tmp_path / "a.py").write_text("needle here\n")
    w = MainWindow()
    w.set_folder(str(tmp_path))
    w.search_panel.query.setText("needle")
    w.search_panel.start()
    assert wait_for(qapp, lambda: w.search_panel.results.count() == 1 and "1 results" in w.search_panel.status.text())
    w.search_panel.open_result(w.search_panel.results.item(0))
    assert w.current().path.endswith("a.py") and w.current().textCursor().blockNumber() == 0
    w.close()


# ---- git -----------------------------------------------------------------------------------------------

@pytest.fixture()
def repo(tmp_path):
    folder = tmp_path / "proj"
    folder.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(folder)], check=True)
    for k, v in (("user.name", "Test"), ("user.email", "t@example.com"), ("commit.gpgsign", "false")):
        subprocess.run(["git", "-C", str(folder), "config", k, v], check=True)
    return folder


@needs_git
def test_git_status_stage_commit(repo):
    (repo / "a.py").write_text("print(1)\n")
    assert gitpanel.find_repo(repo / "a.py") == repo.resolve()
    assert gitpanel.status(repo) == [("?", "?", "a.py")]
    assert gitpanel.stage(repo, ["a.py"]) and gitpanel.staged_files(repo) == ["a.py"]
    ok, text = gitpanel.commit(repo, "Eerste versie")
    assert ok, text
    assert gitpanel.status(repo) == [] and gitpanel.branch(repo) == "main"
    log = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%B"], capture_output=True, text=True).stdout.strip()
    assert log == "Eerste versie"                       # exactly the typed message, nothing appended
    (repo / "a.py").write_text("print(2)\n")
    assert gitpanel.status(repo) == [(" ", "M", "a.py")]
    assert "+print(2)" in gitpanel.diff(repo, "a.py")
    assert gitpanel.commit(repo, "  ")[0] is False


@needs_git
def test_git_panel_blocks_secret_commit_until_confirmed(qapp, repo, monkeypatch):
    from PyQt6.QtWidgets import QMessageBox
    w = MainWindow()
    (repo / ".env").write_text("A=1\n")
    w.git_panel.set_repo(repo)
    assert w.git_panel.files.count() == 1
    w.git_panel.files.selectAll()
    w.git_panel.change(gitpanel.stage)
    w.git_panel.message.setText("Add env")
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: QMessageBox.StandardButton.No))
    assert w.git_panel.do_commit() is False and gitpanel.staged_files(repo) == [".env"]
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes))
    assert w.git_panel.do_commit() is True
    w.close()


@needs_git
def test_unstage_before_first_commit(repo):
    (repo / "a.py").write_text("x\n")
    gitpanel.stage(repo, ["a.py"])
    assert gitpanel.unstage(repo, ["a.py"]) and gitpanel.staged_files(repo) == []


# ---- terminal ------------------------------------------------------------------------------------------

def test_terminal_runs_commands_and_cd(qapp, tmp_path):
    (tmp_path / "inner").mkdir()
    t = TerminalPanel(tmp_path)
    t.input.setText("echo terminal-works")
    t.submit()
    assert wait_for(qapp, lambda: "terminal-works" in t.output.toPlainText() and t.proc is None)
    t.input.setText("cd inner")
    t.submit()
    assert t.cwd == str((tmp_path / "inner").resolve())
    t.input.setText("cd nowhere")
    t.submit()
    assert "No such folder" in t.output.toPlainText()
    t.input.setText("exit 3")
    t.submit()
    assert wait_for(qapp, lambda: "exit code 3" in t.output.toPlainText())


# ---- completion, hex view ------------------------------------------------------------------------------

def test_completion_uses_keywords_and_words(qapp):
    e = CodeEditor("x.py")
    e.setPlainText("total_amount = 1\ntotal_price = 2\nret")
    c = e.textCursor()
    c.movePosition(c.MoveOperation.End)
    e.setTextCursor(c)
    assert e.completions() == ["return"]
    e.complete()                                                 # single match: inserted straight away
    assert e.toPlainText().endswith("\nreturn")
    e.insertPlainText("\ntot")
    assert e.completions() == ["total_amount", "total_price"]
    e.insert_completion("total_price")
    assert e.toPlainText().endswith("\ntotal_price")


def test_hex_view_tab(qapp, tmp_path):
    f = tmp_path / "blob.bin"
    f.write_bytes(bytes(range(40)))
    w = MainWindow()
    ed = w.open_hex(str(f))
    assert ed.isReadOnly() and "00000000  00 01 02" in ed.toPlainText()
    assert w.tabs.tabText(w.tabs.indexOf(ed)) == "blob.bin (hex)"
    w.close()

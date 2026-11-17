import io
import json
import sys
import time
from pathlib import Path

import pytest
from PyQt6.QtWidgets import QApplication

from bytebellcode import ctfdecode, dap, disasm, docs, exercises, hexview, history, lessons, remote, updater
from bytebellcode.app import MainWindow
from bytebellcode.editor import CodeEditor
from conftest import wait_for

HERE = Path(__file__).parent


# ---------------------------------------------------------------- local history
def test_history_keeps_copies_and_skips_duplicates(tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x")
    assert history.snapshot(f, "one", now=1000) is not None
    assert history.snapshot(f, "one", now=1001) is None            # same text again: nothing new
    assert history.snapshot(f, "two", now=1002) is not None
    found = history.versions(f)
    assert [history.read(p) for _t, p in found] == ["two", "one"]
    assert "+1 -1" in history.label(found[0][0], "two", "one")


def test_history_prunes_and_skips_big(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "MAX", 3)
    f = tmp_path / "a.txt"
    for i in range(6):
        history.snapshot(f, f"v{i}", now=1000 + i)
    assert [history.read(p) for _t, p in history.versions(f)] == ["v5", "v4", "v3"]
    assert history.snapshot(f, "x" * (history.MAX_SIZE + 1)) is None


# ---------------------------------------------------------------- decoder
def test_decoders_roundtrip():
    for kind in ("base64", "base32", "hex", "binary", "url", "rot13", "reverse"):
        assert ctfdecode.decode(kind, ctfdecode.encode(kind, "Hello, flag{abc}!")) == "Hello, flag{abc}!"


def test_detect_finds_nested_flag():
    secret = "flag{layers_of_onion}"
    text = ctfdecode.encode("base64", ctfdecode.encode("hex", secret))
    found = ctfdecode.detect(text)
    assert found and found[0][1] == secret and found[0][2] and found[0][0] == "base64 > hex"


def test_detect_rot_and_xor():
    assert any(r[1] == "flag{caesar}" for r in ctfdecode.detect(ctfdecode.rot("flag{caesar}", 7)))
    xored = ctfdecode.xor_single(b"flag{k}", 0x41).hex()
    assert any(r[1] == "flag{k}" and "xor" in r[0] for r in ctfdecode.detect(xored))
    assert ctfdecode.detect("") == []


def test_morse_and_errors():
    assert ctfdecode.decode("morse", "... --- ...") == "SOS"
    with pytest.raises(ValueError):
        ctfdecode.decode("hex", "zz")
    with pytest.raises(ValueError):
        ctfdecode.decode("binary", "0101")


def test_decoder_panel(qapp):
    panel = ctfdecode.DecoderPanel()
    panel.input.setPlainText("aGVsbG8=")
    panel.method.setCurrentText("base64")
    panel.do_decode()
    assert panel.output.toPlainText() == "hello"
    panel.method.setCurrentText("hex")
    panel.input.setPlainText("nothex")
    panel.do_decode()
    assert panel.status.text()
    panel.input.setPlainText(ctfdecode.encode("base64", "flag{x1}"))
    panel.do_auto()
    assert "FLAG" in panel.output.toPlainText()
    panel.input.setPlainText("abc")
    panel.key.setText("0x01")
    panel.do_xor()
    assert panel.output.toPlainText() == "`cb"


# ---------------------------------------------------------------- hex
def test_dump_parse_and_patch():
    data = bytes(range(40)) + b"Hello"
    lines = hexview.dump(data)
    assert lines[0].startswith("00000000  00 01 02") and lines[0].endswith("|................|")
    assert hexview.parse_dump("\n".join(lines)) == data
    with pytest.raises(ValueError):
        hexview.parse_dump("\n".join([lines[0], lines[2]]))      # a gap
    assert hexview.patch(b"abcd", 1, b"ZZ") == b"aZZd"
    with pytest.raises(ValueError):
        hexview.patch(b"abcd", 3, b"ZZ")


def test_patterns_find_strings():
    assert hexview.parse_pattern("48 65 6c") == b"Hel"
    assert hexview.parse_pattern("0x4865") == b"He"
    assert hexview.parse_pattern('"Hi there"') == b"Hi there"
    assert hexview.find_all(b"abcabc", b"bc") == [1, 4]
    assert hexview.strings(b"\x00\x01hello world\x00ab\x00flag{x}", 4) == [(2, "hello world"), (17, "flag{x}")]


def test_hex_panel_edit_and_save(qapp, tmp_path):
    f = tmp_path / "blob.bin"
    f.write_bytes(bytes(range(32)))
    panel = hexview.HexPanel()
    panel.open_file(f)
    assert panel.info.text() == "32 bytes"
    panel.search.setText("05 06")
    assert panel.find_next() == 5
    panel.goto.setText("0x10")
    assert panel.go()
    panel.goto.setText("999")
    assert not panel.go()
    panel.view.setPlainText(panel.view.toPlainText().replace("00 01 02", "ff 01 02", 1))
    assert panel.save()
    assert f.read_bytes()[:3] == b"\xff\x01\x02"
    panel.view.setPlainText("garbage")
    assert not panel.apply_edits()


# ---------------------------------------------------------------- disassembly
SAMPLE = """
0000000000001139 <main>:
    1139:\tpush   rbp
    113a:\tcall   1030 <gets@plt>
    113f:\tcall   1040 <puts@plt>
0000000000001150 <helper>:
    1150:\tret
"""


def test_disasm_helpers():
    assert disasm.functions(SAMPLE + "0000000000001020 <puts@plt-0x10>:\n") == ["main", "helper"]
    assert "ret" not in disasm.section(SAMPLE, "main") and "gets@plt" in disasm.section(SAMPLE, "main")
    assert disasm.calls(SAMPLE) == ["gets@plt", "puts@plt"]
    cmd = disasm.command(("objdump", "/usr/bin/objdump"), "/bin/ls", "main")
    assert cmd[:3] == ["/usr/bin/objdump", "-d", "--no-show-raw-insn"] and "--disassemble=main" in cmd and cmd[-1] == "/bin/ls"
    assert disasm.command(("r2", "/x/r2"), "p", None)[:2] == ["/x/r2", "-q"]


def test_disasm_without_tool(monkeypatch):
    monkeypatch.setattr(disasm, "find_tool", lambda which=None: None)
    with pytest.raises(FileNotFoundError):
        disasm.run("x")


# ---------------------------------------------------------------- docs
def test_docs_python_and_static():
    title, text = docs.lookup("len", "python")
    assert "len(" in text
    assert docs.lookup("os.path.join", "python")[1].startswith("os.path.join")
    assert "keyword" in docs.lookup("while", "python")[1]
    assert docs.lookup("nope_not_a_thing", "python") is None
    assert "buffer overflow" in docs.lookup("strcpy", "c")[1]
    assert docs.lookup("console.log", "js")[0] == "console.log"
    assert docs.lookup("Math.map", "javascript")[0] == "map"
    assert docs.lookup("", "c") is None
    assert docs.word_at("x = os.path.join(a)", 9) == "os.path.join"
    assert docs.word_at("", 0) == ""


def test_docs_user_entries(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "c.json").write_text(json.dumps({"mything": "my own text"}))
    assert docs.lookup("mything", "c") == ("mything", "my own text")


# ---------------------------------------------------------------- lessons
SOLUTIONS = {
    "print": 'print("I am learning to code")\n',
    "variables": 'apples = 7\nprint(f"I have {apples} apples")\n',
    "input": "n = int(input())\nprint(n * 3)\n",
    "if": 'n = int(input())\nprint("big" if n >= 100 else "small")\n',
    "loops": "for i in range(5, 0, -1):\n    print(i)\n",
    "lists": "nums = []\nfor _ in range(3):\n    nums.append(int(input()))\nprint(sum(nums))\n",
    "functions": "def square(x):\n    return x * x\n\nprint(square(9))\n",
}


def test_every_lesson_has_a_working_solution(tmp_path):
    assert set(SOLUTIONS) <= set(lessons.BY_ID)                      # the later lessons are covered in test_v09
    for lesson in (lessons.BY_ID[i] for i in SOLUTIONS):
        path = exercises.prepare(lesson.exercise, tmp_path)
        ok_before, _ = exercises.check(lesson.exercise, path)
        assert not ok_before, lesson.id                              # the starter is not already the answer
        path.write_text(SOLUTIONS[lesson.id], encoding="utf-8")
        ok, results = exercises.check(lesson.exercise, path)
        assert ok, (lesson.id, results)


def test_lessons_unlock_in_order():
    assert lessons.unlocked([]) == [0]
    assert lessons.unlocked(["print"]) == [0, 1]
    assert lessons.unlocked(["print", "variables", "input"]) == [0, 1, 2, 3]


def test_lessons_dialog(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(lessons, "lesson_dir", lambda: tmp_path)
    win = MainWindow()
    dialog = lessons.LessonsDialog(win)
    assert dialog.list.count() == len(lessons.COURSE)
    dialog.list.setCurrentRow(2)
    assert not dialog.check_button.isEnabled()                      # locked
    dialog.list.setCurrentRow(0)
    path = dialog.open_exercise()
    Path(path).write_text(SOLUTIONS["print"], encoding="utf-8")
    win.current().load(path)
    assert dialog.check_answer() is True
    assert "print" in win.settings.value("lessons_done", [], type=list)
    assert dialog.next_button.isEnabled()
    dialog.go_next()
    assert dialog.check_button.isEnabled()
    win.close()


# ---------------------------------------------------------------- DAP
def test_dap_framing():
    raw = dap.encode({"seq": 1, "type": "request", "command": "initialize"})
    assert raw.startswith(b"Content-Length: ") and dap.read_message(io.BytesIO(raw))["command"] == "initialize"
    assert dap.read_message(io.BytesIO(b"")) is None
    assert dap.read_message(io.BytesIO(b"Content-Length: 50\r\n\r\n{}")) is None


def test_dap_languages_and_launch():
    assert dap.language_of("a.PY") == "python" and dap.language_of("x.c") == "c" and dap.language_of("x.txt") is None
    assert dap.launch_arguments("python", "/p/a.py")["type"] == "python"
    assert dap.launch_arguments("c", "/p/a.out")["program"].endswith("a.out")
    assert "debugpy" in dap.install_hint("python")


def test_dap_session_with_fake_adapter(qapp, tmp_path):
    program = tmp_path / "prog.py"
    program.write_text("a = 1\nb = 2\n")
    session = dap.DapSession([sys.executable, str(HERE / "fake_dap.py")])
    stops, variables, output, ended = [], [], [], []
    session.stopped.connect(lambda p, n, r: stops.append((p, n, r)))
    session.variables_ready.connect(variables.append)
    session.output.connect(output.append)
    session.ended.connect(lambda: ended.append(1))
    assert session.debug("python", program, {str(program): {2}})
    assert wait_for(qapp, lambda: stops and variables)
    assert stops[0] == (str(program), 2, "breakpoint") and variables[0] == [("x", "41")]
    assert any("hello from adapter" in o for o in output)
    stops.clear()
    session.step_over()
    assert wait_for(qapp, lambda: stops)
    session.resume()
    assert wait_for(qapp, lambda: ended)
    session.stop()
    wait_for(qapp, lambda: False, 0.5)
    assert len(ended) == 1                                           # the event and the closing pipe say it only once


def test_dap_finds_versioned_lldb(monkeypatch):
    monkeypatch.setattr(dap.shutil, "which", lambda name: "/usr/bin/lldb-dap-19" if name == "lldb-dap-19" else None)
    assert dap.find_adapter("c") == ["/usr/bin/lldb-dap-19"]
    monkeypatch.setattr(dap.shutil, "which", lambda name: None)
    assert dap.find_adapter("rust") is None


def test_dap_missing_adapter_and_bad_command():
    assert dap.find_adapter("cobol") is None
    session = dap.DapSession(["definitely-not-a-program-xyz"])
    errors = []
    session.failed.connect(errors.append)
    assert not session.start() and errors


def test_window_debug_with_adapter(qapp, tmp_path):
    program = tmp_path / "prog.py"
    program.write_text("a = 1\nb = 2\n")
    win = MainWindow()
    editor = win.open_path(program)
    editor.breakpoints.add(2)
    assert win.debug_dap(editor, adapter=[sys.executable, str(HERE / "fake_dap.py")])
    assert wait_for(qapp, lambda: win.variables.topLevelItemCount() == 1)
    assert win.variables.topLevelItem(0).text(1) == "41"
    assert win.act_step_over.isEnabled()
    win.debug_command("c")                                         # the step buttons talk to the adapter now
    assert wait_for(qapp, lambda: not win.dap.running)
    win.dap_stop()
    win.close()


def test_window_debug_without_adapter_says_so(qapp, tmp_path, monkeypatch):
    f = tmp_path / "a.c"
    f.write_text("int main(void){return 0;}\n")
    monkeypatch.setattr(dap, "compile_native", lambda p, d: (tmp_path / "a.out", ""))
    monkeypatch.setattr(dap, "find_adapter", lambda language, python=None: None)
    win = MainWindow()
    editor = win.open_path(f)
    assert win.debug_dap(editor) is False
    assert "No debugger found" in win.card.text()
    win.close()


# ---------------------------------------------------------------- remote
def test_remote_names_and_urls():
    assert remote.split_host("me@box:2222") == ("me@box", "2222")
    assert remote.split_host("box") == ("box", None)
    with pytest.raises(remote.RemoteError):
        remote.split_host("bad host; rm -rf /")
    assert remote.url("me@box", "/a/b.py") == "ssh://me@box/a/b.py"
    assert remote.parse_url("ssh://me@box:22/home/me/a.py") == ("me@box:22", "/home/me/a.py")
    assert remote.parse_url("/local/file") is None
    assert "box" in str(remote.cache_path("me@box", "/a/b.py"))


def test_remote_listing_read_write(monkeypatch):
    calls = []

    def fake_ssh(host, command, timeout=20, input_bytes=None):
        calls.append((host, command, input_bytes))
        if "ls -1Ap" in command:
            return b"/home/me\nsub/\nz.txt\na.py\n.hidden/\n"
        return b"print(1)\n"
    monkeypatch.setattr(remote, "_ssh", fake_ssh)
    cwd, entries = remote.listing("me@box", ".")
    assert cwd == "/home/me" and entries[0][1] and entries[-1][0] == "z.txt"
    assert remote.read("me@box", "/home/me/a b.py") == "print(1)\n"
    assert "'/home/me/a b.py'" in calls[-1][1]                      # quoted: a space or ; cannot break out
    remote.write("me@box", "/x/a.py", "a\r\nb")
    assert calls[-1][2] == b"a\nb" and "mv" in calls[-1][1]


def test_remote_save_uploads(qapp, tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(remote, "available", lambda: True)
    monkeypatch.setattr(remote, "read", lambda host, path, limit=0: "x = 1\n")
    monkeypatch.setattr(remote, "write", lambda host, path, text: sent.append((host, path, text)))
    monkeypatch.setattr(remote, "cache_path", lambda host, path: tmp_path / "cache" / "r.py")
    win = MainWindow()
    editor = win.open_remote("me@box", "/srv/r.py")
    assert editor is not None and editor.remote == ("me@box", "/srv/r.py")
    editor.insertPlainText("# edit\n")
    assert win.save(editor)
    assert sent and sent[0][:2] == ("me@box", "/srv/r.py") and "# edit" in sent[0][2]
    win.close()


def test_remote_failure_is_reported(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(remote, "available", lambda: True)

    def boom(*a, **k):
        raise remote.RemoteError("Permission denied")
    monkeypatch.setattr(remote, "read", boom)
    win = MainWindow()
    assert win.open_remote("me@box", "/etc/shadow") is None
    assert "Permission denied" in win.card.text()
    win.close()


# ---------------------------------------------------------------- updates
def test_version_compare():
    assert updater.parse("v0.8.1") == (0, 8, 1) and updater.parse("") == (0,)
    assert updater.is_newer("v0.10.0", "0.9.9") and not updater.is_newer("0.7.0", "0.7.0") and not updater.is_newer("v0.6", "0.7.0")
    assert updater.due(0, now=10**9) and not updater.due(100, now=200)


class _Reply:
    def __init__(self, data):
        self.data = data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return json.dumps(self.data).encode()


def test_update_check_results():
    newer = updater.check(lambda req, timeout=0: _Reply({"tag_name": "v99.0.0", "html_url": "https://example/x"}))
    assert newer == ("newer", "v99.0.0", "https://example/x")
    assert updater.check(lambda req, timeout=0: _Reply({"tag_name": "v0.0.1"}))[0] == "current"

    def offline(req, timeout=0):
        import urllib.error
        raise urllib.error.URLError("no network")
    assert updater.check(offline)[0] == "unknown"


def test_update_message_card(qapp):
    win = MainWindow()
    win._update_result("newer", "v9.9.9", "https://example/rel")
    assert "9.9.9" in win.card.text() and "https://example/rel" in win.card.text()
    win._update_result("unknown", "offline", "https://example/")
    assert "offline" in win.card.text()
    assert win.check_updates() is False                              # off by default: no automatic check
    win.close()


# ---------------------------------------------------------------- window integration
def test_save_keeps_history_and_restores(qapp, tmp_path):
    f = tmp_path / "h.py"
    f.write_text("a = 1\n")
    win = MainWindow()
    editor = win.open_path(f)
    editor.insertPlainText("# two\n")
    assert win.save(editor)
    editor.insertPlainText("# three\n")
    assert win.save(editor)
    versions = history.versions(f)
    assert len(versions) == 2
    from bytebellcode.features08 import HistoryDialog
    dialog = HistoryDialog(win, editor)
    dialog.list.setCurrentRow(1)
    dialog.restore()
    assert editor.toPlainText() == history.read(versions[1][1])
    editor.document().setModified(False)
    win.close()


def test_docs_action_and_hex_dock(qapp, tmp_path):
    f = tmp_path / "d.py"
    f.write_text("print(len([1]))\n")
    win = MainWindow()
    editor = win.open_path(f)
    assert win.show_docs("len")[0] == "len"
    assert "len(" in win.card.text()
    assert win.show_docs("zzz_unknown") is None
    b = tmp_path / "b.bin"
    b.write_bytes(b"\x7fELF" + bytes(20))
    assert win.open_hex_editor(str(b)) == str(b) and "7f 45 4c 46" in win.hex_panel.view.toPlainText()
    assert editor is not None
    for act in (win.act_local_history, win.act_docs, win.act_hex_editor, win.act_disasm, win.act_lessons, win.act_dap, win.act_remote, win.act_update):
        assert act.text()
    win.close()


def test_show_disassembly_without_tool(qapp, monkeypatch):
    monkeypatch.setattr(disasm, "find_tool", lambda which=None: None)
    win = MainWindow()
    assert win.show_disassembly("x") is None and "No disassembler" in win.card.text()
    win.close()


def test_codeeditor_remote_attribute_default(qapp):
    assert getattr(CodeEditor(), "remote", None) is None
    assert QApplication.instance() is not None
    assert time.time() > 0

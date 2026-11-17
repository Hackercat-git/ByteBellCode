"""0.7 features: templates, project symbols, plugins, what's new, ELF info, CTF notes, secrets in history, Git hunks,
rename and quick fixes (against the fake server), themes, JS/Bash exercises, session cursors."""
import ast
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest
from PyQt6.QtGui import QTextCursor
from PyQt6.QtWidgets import QApplication

from bytebellcode import ctfnotes, elfinfo, exercises, gitpanel, lsp, plugins, secrets_scan, symbols, templates, theme, whatsnew
from bytebellcode.app import MainWindow
from conftest import wait_for

FAKE = [sys.executable, str(Path(__file__).parent / "fake_lsp.py")]
HAVE_GIT = shutil.which("git") is not None


def wait(condition, ms=8000):
    return wait_for(QApplication.instance(), condition, ms / 1000)


def close(w):
    for i in range(w.tabs.count()):
        w.tabs.widget(i).document().setModified(False)
    w.close()


# ---------------------------------------------------------------- templates
def test_every_template_is_valid_and_python_files_compile(tmp_path):
    for t in templates.TEMPLATES:
        main = templates.create(t, tmp_path / t.id, "My Project")
        assert main.is_file() and main.parent.name == "My-Project", t.id
        for rel in t.files:
            text = (main.parent / rel).read_text(encoding="utf-8")
            assert "@NAME@" not in text, (t.id, rel)
            if rel.endswith(".py"):
                ast.parse(text)
    assert templates.BY_ID["node-script"].files["package.json"].count("@NAME@") == 1


def test_template_refuses_a_folder_with_files_and_bad_names(tmp_path):
    t = templates.BY_ID["python-cli"]
    templates.create(t, tmp_path, "demo")
    with pytest.raises(FileExistsError):
        templates.create(t, tmp_path, "demo")
    with pytest.raises(ValueError):
        templates.create(t, tmp_path, "  ../  ")
    assert templates.safe_name("a/b c") == "a-b-c" and templates.safe_name("..") == ""


def test_new_project_creates_opens_and_sets_folder(qapp, tmp_path):
    w = MainWindow()
    main = w.new_project("python-cli", "hello app", str(tmp_path))
    assert main == tmp_path / "hello-app" / "main.py"
    assert w.current().path == str(main.resolve())
    assert Path(w.settings.value("folder")) == main.parent
    close(w)


# ---------------------------------------------------------------- symbols
def test_project_symbols_and_search(tmp_path):
    (tmp_path / "a.py").write_text("def alpha():\n    pass\n\nclass Beta:\n    def gamma(self):\n        pass\n")
    (tmp_path / "b.js").write_text("function delta() {}\nconst eps = () => 1;\n")
    (tmp_path / "node_modules").mkdir()
    (tmp_path / "node_modules" / "x.js").write_text("function hidden() {}\n")
    entries = symbols.project_symbols(tmp_path)
    names = [label.split("   ")[0] for label, _ in entries]
    assert names == ["alpha", "Beta", "gamma", "delta", "eps"]
    assert entries[0][1] == (str(tmp_path / "a.py"), 1)
    assert [e[0].split("   ")[0] for e in symbols.search(entries, "gam")] == ["gamma"]


def test_goto_symbol_opens_the_file_at_the_line(qapp, tmp_path):
    (tmp_path / "m.py").write_text("x = 1\n\n\ndef target():\n    pass\n")
    w = MainWindow()
    w.settings.setValue("folder", str(tmp_path))
    chosen = w.goto_symbol(pick=lambda entries: next(v for label, v in entries if label.startswith("target")))
    assert chosen[1] == 4
    assert w.current().textCursor().blockNumber() == 3
    close(w)


# ---------------------------------------------------------------- plugins
def test_plugins_load_and_a_broken_one_is_reported(qapp, tmp_path):
    folder = tmp_path / "plugins"
    folder.mkdir()
    (folder / "good.py").write_text("def register(api):\n    api.add_command('Hello', lambda: api.message('hi'))\n")
    (folder / "broken.py").write_text("raise RuntimeError('boom')\n")
    (folder / "noreg.py").write_text("x = 1\n")
    (folder / "_private.py").write_text("raise SystemExit\n")
    w = MainWindow()                                    # BYTEBELLCODE_SETTINGS_DIR/plugins is tmp_path/plugins
    assert [t for t, _ in plugins.load_all(w, folder)[0]] == ["good: Hello"]
    problems = dict(w.plugin_problems)
    assert "boom" in problems["broken.py"] and "register" in problems["noreg.py"]
    good = next(a for a in w.plugins_menu.actions() if a.text() == "good: Hello")
    good.trigger()
    assert w.statusBar().currentMessage() == "hi"
    close(w)


def test_example_plugin_can_be_added_and_works(qapp, tmp_path):
    w = MainWindow()
    w.add_example_plugin()
    assert (tmp_path / "plugins" / "shout.py").is_file()
    e = w.current()
    e.document().setModified(False)
    w2_titles = [a.text() for a in w.plugins_menu.actions()]
    assert "shout: Upper-case selection" in w2_titles
    e.setPlainText("abc")
    c = e.textCursor()
    c.select(QTextCursor.SelectionType.Document)
    e.setTextCursor(c)
    next(a for a in w.plugins_menu.actions() if a.text().startswith("shout")).trigger()
    assert e.toPlainText() == "ABC"
    close(w)


# ---------------------------------------------------------------- what's new
def test_whatsnew_versions_and_card(qapp):
    assert whatsnew.newer("0.6.0", "0.7.0") and not whatsnew.newer("0.7.0", "0.7.0") and whatsnew.newer("", "0.1.0")
    assert whatsnew.newer("0.9.0", "0.10.0")
    assert "Ctrl+T" in whatsnew.text("0.7.0") and "Nieuw project" in whatsnew.text("0.7.0", dutch=True)
    w = MainWindow()
    assert w.show_whatsnew() is True
    assert "0.7.0" in w.card.text() or "What" in w.card.text()
    assert w.show_whatsnew() is False                    # only once per version
    close(w)


# ---------------------------------------------------------------- ELF info
def fake_elf(pie=True, nx=True, relro="full", canary=True):
    """A tiny but valid-looking ELF64 with program headers, a dynamic section and a symbol table."""
    ehsize, phentsize, shentsize = 64, 56, 64
    phs = [(0x6474E551, 6 if nx else 7), (0x6474E552, 4), (2, 6)]
    if relro == "partial":
        dyn = struct.pack("<qQ", 0, 0)
    else:
        dyn = struct.pack("<qQ", 30, 8) + struct.pack("<qQ", 0, 0)           # DT_FLAGS = BIND_NOW
    if relro == "none":
        phs.pop(1)
    ph_off = ehsize
    dyn_off = ph_off + phentsize * len(phs)
    str_data = b"\0" + (b"__stack_chk_fail\0" if canary else b"other\0") + b"gets\0"
    str_off = dyn_off + len(dyn)
    sym = struct.pack("<IBBHQQ", 0, 0, 0, 0, 0, 0) + struct.pack("<IBBHQQ", 1, 0x12, 0, 0, 0, 0)
    gets_index = 1 + len(b"__stack_chk_fail\0" if canary else b"other\0")
    sym += struct.pack("<IBBHQQ", gets_index, 0x12, 0, 0, 0, 0)
    sym_off = str_off + len(str_data)
    sh_off = sym_off + len(sym)
    body = bytearray()
    for p_type, flags in phs:
        off, size = (dyn_off, len(dyn)) if p_type == 2 else (0, 0)
        body += struct.pack("<IIQQQQQQ", p_type, flags, off, 0, 0, size, size, 8)
    body += dyn + str_data + sym
    sections = [(0, 0, 0, 0, 0, 0), (2, sym_off, len(sym), 2, 24, 0), (3, str_off, len(str_data), 0, 0, 0)]
    for s_type, off, size, link, ent, _ in sections:
        body += struct.pack("<IIQQQQIIQQ", 0, s_type, 0, 0, off, size, link, 0, 8, ent)
    ident = b"\x7fELF" + bytes([2, 1, 1, 0]) + bytes(8)
    header = ident + struct.pack("<HHIQQQIHHHHHH", 3 if pie else 2, 62, 1, 0, ph_off, sh_off, 0, ehsize, phentsize, len(phs),
                                 shentsize, len(sections), 0)
    return header + bytes(body)


def test_elf_info_reads_protections():
    info = elfinfo.analyse(fake_elf())
    assert (info["bits"], info["machine"], info["pie"], info["nx"], info["relro"], info["canary"]) == (64, "x86-64", True, True, "full", True)
    assert info["dangerous"] == ["gets"]
    weak = elfinfo.analyse(fake_elf(pie=False, nx=False, relro="none", canary=False))
    assert (weak["pie"], weak["nx"], weak["relro"], weak["canary"]) == (False, False, "none", False)
    assert elfinfo.analyse(fake_elf(relro="partial"))["relro"] == "partial"
    assert "NX (no exec) : yes" in elfinfo.report(info)
    with pytest.raises(elfinfo.NotElf):
        elfinfo.analyse(b"MZ" + bytes(100))


def test_elf_info_tab(qapp, tmp_path):
    f = tmp_path / "chal"
    f.write_bytes(fake_elf())
    w = MainWindow()
    tab = w.show_elf_info(str(f))
    assert "PIE" in tab.toPlainText() and "chal (ELF)" in w.tab_title(tab)
    close(w)


@pytest.mark.skipif(not Path("/bin/ls").exists(), reason="no ELF program here")
def test_elf_info_on_a_real_program():
    info = elfinfo.analyse_file(str(Path("/bin/ls").resolve()))
    assert info["bits"] in (32, 64) and info["relro"] in ("none", "partial", "full")


# ---------------------------------------------------------------- CTF notes
def test_ctf_notes_store_and_summary(tmp_path):
    items = [ctfnotes.new_challenge("warmup", "web"), ctfnotes.new_challenge("rop", "pwn")]
    items[0].update(status="solved", points=100, flag="flag{x}")
    ctfnotes.save(tmp_path, items)
    assert ctfnotes.load(tmp_path)[0]["flag"] == "flag{x}"
    assert ctfnotes.summary(ctfnotes.load(tmp_path)) == (1, 2, 100)
    assert ctfnotes.FILE in (tmp_path / ".gitignore").read_text().splitlines()
    ctfnotes.save(tmp_path, items)                                           # not added twice
    assert (tmp_path / ".gitignore").read_text().count(ctfnotes.FILE) == 1
    assert ctfnotes.load(tmp_path / "nothing") == []


def test_ctf_panel_add_edit_remove(qapp, tmp_path):
    w = MainWindow()
    w.set_folder(str(tmp_path))
    p = w.ctf_panel
    p.add("first")
    assert p.list.count() == 1
    p.status.setCurrentText("solved")
    p.points.setValue(50)
    p.points.editingFinished.emit()
    p.flag.setText("flag{a}")
    p.flag.editingFinished.emit()
    data = ctfnotes.load(tmp_path)
    assert data[0]["status"] == "solved" and data[0]["points"] == 50 and data[0]["flag"] == "flag{a}"
    assert "1 of 1 solved" in p.total.text()
    p.remove()
    assert ctfnotes.load(tmp_path) == [] and p.list.count() == 0
    close(w)


# ---------------------------------------------------------------- git: history scan and hunks
def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path):
    if not HAVE_GIT:
        pytest.skip("git not installed")
    r = tmp_path / "repo"
    r.mkdir()
    git(r, "init", "-q")
    return r


def test_secret_in_history_is_found_even_after_removal(repo):
    (repo / "config.py").write_text('KEY = "AKIAABCDEFGHIJKLMNOP"\n')
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "oops")
    (repo / "config.py").write_text("KEY = None\n")
    git(repo, "commit", "-qam", "removed")
    hits = secrets_scan.scan_history(repo)
    assert any(path == "config.py" and "AWS" in what for _commit, path, what in hits)
    assert secrets_scan.scan_history(repo / "missing") == []


def test_hunk_parsing_and_line_numbers():
    diff = ("diff --git a/f b/f\n--- a/f\n+++ b/f\n@@ -1,3 +1,3 @@\n a\n-b\n+B\n c\n@@ -10,2 +10,3 @@\n x\n+new\n y\n")
    header, hunks = gitpanel.parse_diff(diff)
    assert len(header) == 3 and [h["new"] for h in hunks] == [(1, 3), (10, 3)]
    assert gitpanel.new_line_at(diff, 4) == 1 and gitpanel.new_line_at(diff, 6) == 2 and gitpanel.new_line_at(diff, 10) == 11 and gitpanel.new_line_at(diff, 11) == 12
    assert gitpanel.new_line_at(diff, 0) is None
    assert gitpanel.hunk_at(hunks, 11) is hunks[1] and gitpanel.hunk_at(hunks, 5) is None


def test_stage_and_unstage_one_change(repo):
    f = repo / "f.txt"
    f.write_text("".join(f"line {i}\n" for i in range(1, 31)))
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "base")
    text = f.read_text().replace("line 2\n", "line TWO\n").replace("line 28\n", "line 28 changed\n")
    f.write_text(text)
    assert gitpanel.change_hunk(repo, "f.txt", 28, staging=True)[0]
    staged = git(repo, "diff", "--cached")
    assert "line 28 changed" in staged and "line TWO" not in staged
    assert "line TWO" in git(repo, "diff")                                    # the other change is still unstaged
    assert gitpanel.change_hunk(repo, "f.txt", 28, staging=False)[0]
    assert git(repo, "diff", "--cached").strip() == ""
    assert not gitpanel.change_hunk(repo, "f.txt", 15, staging=True)[0]       # no change there


def test_panel_button_stages_the_change_under_the_cursor(qapp, repo):
    f = repo / "f.txt"
    f.write_text("".join(f"line {i}\n" for i in range(1, 31)))
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "base")
    f.write_text(f.read_text().replace("line 28\n", "line 28 changed\n").replace("line 2\n", "line TWO\n"))
    w = MainWindow()
    panel = w.git_panel
    panel.set_repo(str(repo))
    panel.files.setCurrentRow(0)
    lines = panel.diff_view.toPlainText().splitlines()
    row = next(i for i, line in enumerate(lines) if line.startswith("+line 28"))
    cursor = panel.diff_view.textCursor()
    cursor.setPosition(panel.diff_view.document().findBlockByNumber(row).position())
    panel.diff_view.setTextCursor(cursor)
    assert panel.change_one(True)
    assert "line 28 changed" in git(repo, "diff", "--cached") and "line TWO" not in git(repo, "diff", "--cached")
    close(w)


# ---------------------------------------------------------------- LSP: edits, rename, quick fixes
def test_text_edits_and_workspace_edits():
    text = "def hello_world():\n    BAD\n"
    assert lsp.apply_text_edits(text, [(0, 4, 0, 15, "hi")]) == "def hi():\n    BAD\n"
    assert lsp.apply_text_edits(text, [(1, 4, 1, 7, "ok"), (0, 4, 0, 15, "f")]) == "def f():\n    ok\n"
    assert lsp.apply_text_edits("a😀b", [(0, 3, 0, 4, "X")]) == "a😀X"          # UTF-16: the emoji counts as two
    edit = {"changes": {"file:///x.py": [{"range": {"start": {"line": 0, "character": 1}, "end": {"line": 0, "character": 2}}, "newText": "z"}]},
            "documentChanges": [{"textDocument": {"uri": "file:///y.py"}, "edits": [
                {"range": {"start": {"line": 3, "character": 0}, "end": {"line": 3, "character": 0}}, "newText": "q"}]}]}
    got = lsp.edit_changes(edit)
    assert sorted(Path(p).name for p in got) == ["x.py", "y.py"] and lsp.edit_changes(None) == {}
    assert lsp.code_actions([{"title": "a", "edit": {"changes": {}}}, {"title": "cmd", "command": {}}, "x"])[0][0] == "a"


def test_rename_and_quick_fix_through_a_server(qapp, tmp_path):
    f = tmp_path / "m.py"
    f.write_text("def hello_world():\n    BAD\n")
    w = MainWindow()
    w.settings.setValue("folder", str(tmp_path))
    w.lsp.argv_override["python"] = FAKE
    e = w.open_path(str(f))
    assert wait(lambda: e.diagnostics, 8000)
    cursor = e.textCursor()
    cursor.setPosition(6)
    e.setTextCursor(cursor)
    assert w.rename_symbol("greet")
    assert wait(lambda: e.toPlainText().startswith("def greet():"), 8000), e.toPlainText()
    e.undo()                                                                 # the rename is one undo step
    assert e.toPlainText().startswith("def hello_world():")
    cursor = e.textCursor()
    cursor.setPosition(e.document().findBlockByNumber(1).position() + 5)
    e.setTextCursor(cursor)
    assert w.quick_fix()
    assert wait(lambda: getattr(w, "fix_menu", None) is not None, 8000)
    titles = [a.text() for a in w.fix_menu.actions()]
    assert titles == ["Remove BAD"]                                          # the command-only action is left out
    w.fix_menu.actions()[0].trigger()
    assert "pass" in e.toPlainText().splitlines()[1]
    close(w)


def test_rename_without_a_server_says_so(qapp, tmp_path):
    f = tmp_path / "plain.py"
    f.write_text("x = 1\n")
    w = MainWindow()
    w.lsp.server_for = lambda language: None
    w.open_path(str(f))
    assert not w.rename_symbol("y") and not w.quick_fix()
    assert "language server" in w.statusBar().currentMessage()
    close(w)


# ---------------------------------------------------------------- themes, exercises, session
def test_themes_switch_and_persist(qapp):
    w = MainWindow()
    try:
        w.set_theme("contrast")
        assert theme.MODE == "contrast" and "#FFFF00" in theme.stylesheet()
        assert w.settings.value("theme") == "contrast" and w.theme_actions["contrast"].isChecked()
        w.set_theme("warm")
        assert theme.BG == "#1C1814" and not w.act_light.isChecked()
        w.act_light.setChecked(True)
        w.toggle_light()
        assert theme.MODE == "light" and w.theme_actions["light"].isChecked()
    finally:
        theme.set_mode("dark")
        qapp.setStyleSheet(theme.stylesheet())
    close(w)


JS_SOLUTIONS = {
    "js-hello": "console.log('Hello, world!');\n",
    "js-sum": "const l = require('fs').readFileSync(0, 'utf8').split('\\n');\nconsole.log(Number(l[0]) + Number(l[1]));\n",
    "js-count": "for (let i = 1; i <= 5; i++) console.log(i);\n",
    "js-reverse": "const l = require('fs').readFileSync(0, 'utf8').split('\\n');\nconsole.log(l[0].split('').reverse().join(''));\n",
}
SH_SOLUTIONS = {
    "sh-hello": "echo 'Hello, world!'\n",
    "sh-sum": "read a\nread b\necho $((a + b))\n",
    "sh-count": "for i in 1 2 3 4 5; do echo $i; done\n",
}


def test_every_js_and_bash_exercise_is_covered():
    other = {e.id for e in exercises.EXERCISES if e.lang in ("javascript", "bash")}
    assert other == set(JS_SOLUTIONS) | set(SH_SOLUTIONS)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_js_exercises_solutions_pass_and_starters_fail(tmp_path):
    node = exercises.interpreter(exercises.BY_ID["js-hello"])
    for ex_id, code in JS_SOLUTIONS.items():
        ex = exercises.BY_ID[ex_id]
        path = exercises.prepare(ex, tmp_path / "start")
        assert not exercises.check(ex, path, node)[0], ex_id
        solved = tmp_path / f"{ex_id}.js"
        solved.write_text(code)
        assert exercises.check(ex, solved, node)[0], ex_id


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash not installed")
def test_bash_exercises_solutions_pass(tmp_path):
    bash = exercises.interpreter(exercises.BY_ID["sh-hello"])
    for ex_id, code in SH_SOLUTIONS.items():
        ex = exercises.BY_ID[ex_id]
        solved = tmp_path / f"{ex_id}.sh"
        solved.write_text("#!/usr/bin/env bash\n" + code, newline="\n")
        assert exercises.check(ex, solved, bash)[0], ex_id
        assert exercises.prepare(ex, tmp_path / "s").suffix == ".sh"


def test_session_remembers_the_cursor_position(qapp, tmp_path):
    f = tmp_path / "long.py"
    f.write_text("".join(f"x{i} = {i}\n" for i in range(100)))
    w = MainWindow()
    e = w.open_path(str(f))
    cursor = e.textCursor()
    cursor.setPosition(200)
    e.setTextCursor(cursor)
    w.save_session()
    settings = w.settings
    settings.sync()
    close(w)
    w2 = MainWindow()
    assert w2.current().path == str(f.resolve()) and w2.current().textCursor().position() == 200
    close(w2)


def test_accessible_names(qapp):
    w = MainWindow()
    assert w.tree.accessibleName() == "File tree" and w.output.accessibleName() == "Program output"
    assert w.current().accessibleName() == "Code editor"
    close(w)

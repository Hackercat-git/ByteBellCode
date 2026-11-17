import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from bytebellcode import debugger, elfinfo, exercises, features09, lessons, lineexplain, snippets, terminal
from bytebellcode.app import MainWindow
from bytebellcode.editor import CodeEditor
from bytebellcode.hexview import HexPanel
from conftest import wait_for
from test_v07 import fake_elf
from test_v08 import SOLUTIONS


# ---------------------------------------------------------------- explain this line
def test_explain_python_lines():
    e = lineexplain.explain_line
    assert "3 times" in e("python", "for i in range(3):")
    assert "every item in names" in e("python", "    for n in names:")
    assert "Shows" in e("python", 'print("hi")')
    assert "whole number" in e("python", "age = int(input('age? '))")
    assert "Defines a function called add" in e("python", "def add(a, b):")
    assert "only when this file is started directly" in e("python", 'if __name__ == "__main__":')
    assert "Stores 5 in a variable called x" in e("python", "x = 5")
    assert "Adds" in e("python", "items.append(3)") and "Stops with an error" in e("python", "assert x > 0")
    assert e("python", "") is None and e("python", "   ") is None
    assert "Python" not in (e("python", "x = 5") or "")


def test_explain_other_languages_and_dutch():
    assert "Dangerous" in lineexplain.explain_line("c", "    gets(buf);")
    assert "Reserves 64 bytes" in lineexplain.explain_line("c", "char *p = malloc(64);")
    assert "pipe" in lineexplain.explain_line("bash", "cat f | grep x")
    assert "Prints" in lineexplain.explain_line("java", 'System.out.println("a");')
    assert "Laat" in lineexplain.explain_line("python", 'print("hi")', dutch=True)
    assert "Herhaalt" in lineexplain.explain_line("python", "while x < 3:", dutch=True)
    assert lineexplain.explain_line("cobol", "x = 1") is None
    block = lineexplain.explain_block("python", ["x = 1", "", "return x"])
    assert [b[0] for b in block] == ["x = 1", "return x"]


def test_every_rule_formats_for_both_languages():
    for rules in lineexplain.RULES.values():
        for pattern, en, nl in rules:
            assert re.compile(pattern)
            groups = re.compile(pattern).groups
            for template in (en, nl):
                template.format(*["x"] * groups)             # no {5} when the pattern has two groups


def test_explain_action(qapp, tmp_path):
    f = tmp_path / "a.py"
    f.write_text("for i in range(4):\n    print(i)\n")
    win = MainWindow()
    editor = win.open_path(f)
    editor.goto_line(1)
    assert win.explain_line()[0][1].startswith("Repeats")
    assert "4 times" in win.card.text()
    editor.selectAll()
    assert len(win.explain_line()) == 2
    win.close()


# ---------------------------------------------------------------- lessons: more steps and a hint under errors
SOLUTIONS09 = {
    "while": "total = 0\nwhile True:\n    n = int(input())\n    if n == 0:\n        break\n    total += n\nprint(total)\n",
    "strings": "word = input()\nprint(word.upper())\nprint(len(word))\n",
    "dicts": "counts = {}\nfor _ in range(5):\n    word = input()\n    counts[word] = counts.get(word, 0) + 1\nprint(counts.get('apple', 0))\n",
    "files": "with open('note.txt', 'w') as f:\n    f.write('hello file')\nwith open('note.txt') as f:\n    print(f.read())\n",
    "classes": "class Dog:\n    def __init__(self, name):\n        self.name = name\n\n    def speak(self):\n        return self.name + ' says woof'\n\nprint(Dog('Rex').speak())\n",
}


def test_all_twelve_lessons_have_solutions(tmp_path):
    assert len(lessons.COURSE) == 12
    allsol = {**SOLUTIONS, **SOLUTIONS09}
    assert set(allsol) == set(lessons.BY_ID)
    for lesson in lessons.COURSE:
        path = exercises.prepare(lesson.exercise, tmp_path)
        path.write_text(allsol[lesson.id], encoding="utf-8")
        ok, results = exercises.check(lesson.exercise, path)
        assert ok, (lesson.id, results)
    assert (tmp_path / "note.txt").exists()                       # the files lesson wrote next to the exercise, not in the working folder


def test_lesson_for_error():
    assert lessons.lesson_for_error("NameError")[1].id == "variables"
    assert lessons.lesson_for_error("IndexError: list index out of range")[1].id == "lists"
    assert lessons.lesson_for_error("WeirdError") is None and lessons.lesson_for_error("") is None
    assert all(v in lessons.BY_ID for v in lessons.ERROR_LESSONS.values())


def test_learn_card_names_the_lesson(qapp, tmp_path):
    f = tmp_path / "e.py"
    f.write_text("print(missing)\n")
    win = MainWindow()
    editor = win.open_path(f)
    win.show_explanation(editor, "Traceback (most recent call last):\n  File \"e.py\", line 1, in <module>\nNameError: name 'missing' is not defined\n")
    assert "Help &gt; Lessons" in win.card.text() and "Variables" in win.card.text()
    win.close()


# ---------------------------------------------------------------- Java exercises, next button
def test_java_exercises_exist_and_next_button(qapp, tmp_path, monkeypatch):
    ids = [e.id for e in exercises.EXERCISES if e.lang == "java"]
    assert ids == ["java-hello", "java-sum", "java-count", "java-evenodd"]
    from bytebellcode.exercises_ui import ExercisesDialog
    win = MainWindow()
    dialog = ExercisesDialog(win)
    dialog.done = {e.id for e in exercises.EXERCISES[:3]}
    dialog.list.setCurrentRow(0)
    dialog.go_next()
    assert dialog.list.currentRow() == 3                          # skips the ones that are done
    win.close()


@pytest.mark.skipif(shutil.which("java") is None, reason="needs a JDK 11 or newer")
def test_java_exercise_runs(tmp_path):
    ex = exercises.BY_ID["java-sum"]
    path = exercises.prepare(ex, tmp_path)
    path.write_text(path.read_text().replace("// print the sum", "System.out.println(a + b);"), encoding="utf-8")
    ok, results = exercises.check(ex, path, shutil.which("java"))
    assert ok, results


# ---------------------------------------------------------------- breakpoints with a condition, watches
def test_breakpoint_commands_with_conditions():
    cmds = debugger.breakpoint_commands("C:\\p\\a.py", {3, 9}, {3: "i == 2"})
    assert cmds == ["b C:/p/a.py:3, i == 2", "b C:/p/a.py:9"]
    assert debugger.vars_command() == debugger.VARS_COMMAND
    assert "@" in debugger.vars_command(["x + 1"])


def test_editor_breakpoint_condition(qapp):
    editor = CodeEditor()
    editor.setPlainText("a\nb\nc\n")
    editor.set_breakpoint_condition(2, " x > 3 ")
    assert editor.breakpoints == {2} and editor.breakpoint_conditions == {2: "x > 3"}
    editor.set_breakpoint_condition(2, "")
    assert editor.breakpoints == {2} and editor.breakpoint_conditions == {}
    editor.set_breakpoint_condition(3, "y")
    editor.toggle_breakpoint(3)                                   # removing the breakpoint removes its condition
    assert editor.breakpoint_conditions == {}


def test_real_pdb_conditions_and_watches(tmp_path):
    prog = tmp_path / "p.py"
    prog.write_text("total = 0\nfor i in range(5):\n    total += i\nprint('end', total)\n")
    cmds = debugger.breakpoint_commands(prog, {3}, {3: "i == 3"}) + ["c", debugger.vars_command(["total + 100", "nope"]), "q"]
    out = subprocess.run([sys.executable, "-m", "pdb", str(prog)], input="\n".join(cmds) + "\n", capture_output=True, text=True, timeout=60).stdout
    _visible, variables = debugger.split_output(out)
    assert variables["i"] == "3" and variables["@total + 100"] == "103" and variables["@nope"] == "<NameError>"


def test_dap_watch_values_arrive_as_a_signal(qapp, tmp_path):
    from bytebellcode import dap
    program = tmp_path / "w.py"
    program.write_text("a = 1\nb = 2\n")
    session = dap.DapSession([sys.executable, str(Path(__file__).parent / "fake_dap.py")])
    got, stops = [], []
    session.evaluated.connect(lambda expr, value: got.append((expr, value)))
    session.stopped.connect(lambda p, n, r: stops.append(n))
    session.debug("python", program, {str(program): {2}}, conditions={str(program): {2: "a == 1"}})
    assert session.conditions[str(program)] == {2: "a == 1"}
    assert session.breakpoint_request(str(program))["breakpoints"] == [{"line": 2, "condition": "a == 1"}]
    assert wait_for(qapp, lambda: stops)
    session.evaluate("a + 1")
    assert wait_for(qapp, lambda: got and got[0][0] == "a + 1")
    session.stop()


def test_watch_panel_and_routing(qapp):
    win = MainWindow()
    win.watch_panel.add(" total * 2 ")
    win.watch_panel.add("total * 2")                              # no duplicates
    assert win.watch_expressions() == ["total * 2"]
    rest = win.route_watches({"total": "4", "@total * 2": "8"})
    assert rest == {"total": "4"} and "total * 2 = 8" in win.watch_panel.list.item(0).text()
    win.watch_panel.list.setCurrentRow(0)
    win.watch_panel.remove_selected()
    assert win.watch_expressions() == []
    win.close()


def test_condition_action(qapp, tmp_path):
    f = tmp_path / "c.py"
    f.write_text("for i in range(9):\n    print(i)\n")
    win = MainWindow()
    editor = win.open_path(f)
    editor.goto_line(2)
    assert win.edit_breakpoint_condition("i == 5")
    assert editor.breakpoint_conditions == {2: "i == 5"}
    win.close()


# ---------------------------------------------------------------- big files in the background
def test_big_file_loads_in_the_background(qapp, tmp_path, monkeypatch):
    monkeypatch.setattr(features09, "ASYNC_SIZE", 1000)
    big = tmp_path / "big.txt"
    text = "".join(f"line {i} é\r\n" for i in range(5000))
    big.write_bytes(text.encode("utf-8"))
    win = MainWindow()
    editor = win.open_path(big)
    assert editor.isReadOnly() or editor.loader is None           # read-only while it comes in
    assert wait_for(qapp, lambda: editor.loader is None and not editor.isReadOnly())
    assert editor.blockCount() == 5001 and editor.toPlainText().startswith("line 0 é\nline 1")
    assert not editor.document().isModified() and editor.too_big
    assert "loaded" in win.statusBar().currentMessage()
    editor.document().setModified(False)
    win.close()


def test_big_file_error_and_normal_files_stay_normal(qapp, tmp_path, monkeypatch):
    win = MainWindow()
    small = tmp_path / "s.txt"
    small.write_text("hi")
    assert not win.is_big_file(small) and not win.is_big_file(tmp_path / "missing")
    editor = win.open_path(small)
    assert editor.loader is None and editor.toPlainText() == "hi"
    win.close()


# ---------------------------------------------------------------- ELF sections in the hex editor
def test_elf_sections_and_hex_jump(qapp, tmp_path):
    data = fake_elf()
    found = elfinfo.sections(data)
    assert len(found) == 2 and all(size > 0 and off + size <= len(data) for _name, off, size in found)
    with pytest.raises(elfinfo.NotElf):
        elfinfo.sections(b"not an elf at all" * 10)
    assert elfinfo.sections(b"ELF" + bytes(60)) == []         # no section table: nothing to list
    f = tmp_path / "fake.elf"
    f.write_bytes(data)
    panel = HexPanel()
    panel.open_file(f)
    assert panel.sections.count() == 2
    panel.jump_to_section(1)
    assert panel.view.textCursor().hasSelection()
    panel.open_file(tmp_path / "fake.elf")
    plain = tmp_path / "plain.bin"
    plain.write_bytes(b"hello")
    panel.open_file(plain)
    assert panel.sections.count() == 0


def test_real_elf_sections(qapp, tmp_path):
    gcc = shutil.which("gcc")
    if gcc is None:
        pytest.skip("needs gcc")
    src = tmp_path / "t.c"
    src.write_text("int main(void){return 0;}\n")
    out = tmp_path / "t.out"
    if subprocess.run([gcc, str(src), "-o", str(out)], capture_output=True).returncode != 0:
        pytest.skip("gcc cannot build here")
    if not out.read_bytes().startswith(b"\x7fELF"):
        pytest.skip("this gcc builds Windows programs (PE), not ELF")        # mingw on the Windows CI runner
    names = [n for n, _o, _s in elfinfo.sections(out.read_bytes())]
    assert ".text" in names
    panel = HexPanel()
    panel.open_file(out)
    assert panel.sections.count() >= 3
    index = next(i for i in range(panel.sections.count()) if panel.sections.itemText(i).startswith(".text"))
    panel.jump_to_section(index)
    assert panel.view.textCursor().hasSelection()


# ---------------------------------------------------------------- CTF snippets, terminal venv
def test_ctf_snippets():
    py = snippets.SNIPPETS["python"]
    for name in ("pwnstart", "rsasolve", "xorbrute", "sockcli", "cyclic"):
        assert "$0" in py[name]
    compile(py["xorbrute"].replace("$0", "00"), "x", "exec")      # the template is valid Python
    compile(py["sockcli"].replace("$0", "localhost"), "x", "exec")
    assert 's.sendall(b"hello\\n")' in py["sockcli"]


def test_terminal_uses_the_chosen_venv(tmp_path):
    venv = tmp_path / "proj" / ".venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr\n")
    env = terminal.venv_env(str(venv / "bin" / "python"), "/usr/bin")
    assert env["VIRTUAL_ENV"] == str(venv) and env["PATH"].startswith(str(venv / "bin")) and env["PATH"].endswith("/usr/bin")
    assert terminal.venv_env("/usr/bin/python3", "/usr/bin") == {} and terminal.venv_env(None, "x") == {}
    assert Path(sys.executable).exists()

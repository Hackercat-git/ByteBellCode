"""`ByteBellCode.exe --selftest result.txt`: checks that a built (frozen) copy has every module and can do its basic jobs.
Used by the Windows workflow; handy after any packaging change because a windowed exe prints nothing."""
import importlib
import sys
import tempfile
from pathlib import Path

MODULES = ["ai", "app", "debugger", "editor", "exercises", "exercises_ui", "explain", "explain_more", "findbar", "formatter", "gitbase", "gitpanel",
           "highlight", "i18n", "lsp", "outline", "palette", "runner", "searchpanel", "snippets", "secrets_scan", "terminal", "testrun", "theme", "tools", "tools_ui", "venvs",
           "ctfnotes", "elfinfo", "features", "plugins", "symbols", "templates", "templates_ui", "whatsnew",
           "ctfdecode", "dap", "disasm", "docs", "features08", "hexview", "history", "lessons", "remote", "updater",
           "debugui", "features09", "lineexplain"]


def run():
    """List of (name, ok, detail)."""
    results = []

    def check(name, fn):
        try:
            detail = fn()
            results.append((name, True, str(detail or "")))
        except Exception as e:  # noqa: BLE001 - a self-test reports every kind of failure
            results.append((name, False, f"{type(e).__name__}: {e}"))

    for mod in MODULES:
        check("import " + mod, lambda mod=mod: importlib.import_module("bytebellcode." + mod).__name__)

    def tools_ok():
        from . import tools
        assert tools.apply("b64d", tools.apply("b64e", "abc")) == "abc"
        return "base64 roundtrip"

    def explain_ok():
        from .explain import explain
        r = explain("python", "Traceback (most recent call last):\n  File \"a.py\", line 2, in <module>\nNameError: name 'x' is not defined")
        assert r and r.line == 2
        return r.title

    def examples_ok():
        folder = Path(__file__).parent / "examples"
        assert (folder / "fix_me.py").exists() and (folder / "hello.py").exists()
        assert (Path(__file__).parent / "assets" / "icon.png").exists()
        return "examples and icon found"

    def python_ok():
        from . import runner
        found = runner.find_python()
        assert found, "no Python 3 found (needed to run .py files)"
        return found

    def exercise_ok():
        from . import exercises, runner
        python = runner.find_python()
        assert python
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "hello.py"
            path.write_text("print('Hello, world!')\n", encoding="utf-8")
            ok, _ = exercises.check(exercises.BY_ID["hello"], path, python)
        assert ok
        return "exercise check ran a real Python"

    check("tools", tools_ok)
    check("explain", explain_ok)
    check("resources", examples_ok)
    check("python", python_ok)
    check("exercise", exercise_ok)
    return results


def main(out_path):
    results = run()
    lines = [("ok   " if ok else "FAIL ") + name + (": " + detail if detail else "") for name, ok, detail in results]
    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if all(ok for _n, ok, _d in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "selftest.txt"))

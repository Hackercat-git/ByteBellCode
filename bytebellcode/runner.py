"""Run the current file with the right tool and stream the output. Chained steps (compile, then run) are supported."""
import os
import shutil
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal

# extension -> (display name, [argv templates]); {file} = the script, {out} = compiled program, {dir} = its folder
_PY = [[sys.executable, "-u", "{file}"]]
LANGS = {
    ".py": ("Python", _PY),
    ".js": ("JavaScript", [["node", "{file}"]]),
    ".mjs": ("JavaScript", [["node", "{file}"]]),
    ".sh": ("Bash", [["bash", "{file}"]]),
    ".java": ("Java", [["java", "{file}"]]),
    ".c": ("C", [["gcc", "{file}", "-o", "{out}"], ["{out}"]]),
    ".cpp": ("C++", [["g++", "{file}", "-o", "{out}"], ["{out}"]]),
    ".go": ("Go", [["go", "run", "{file}"]]),
}

INSTALL_HINTS = {
    "node": "sudo pacman -S nodejs", "java": "sudo pacman -S jdk-openjdk", "gcc": "sudo pacman -S gcc",
    "g++": "sudo pacman -S gcc", "go": "sudo pacman -S go", "bash": "sudo pacman -S bash",
}


def runnable(path):
    return Path(str(path)).suffix.lower() in LANGS


def language_name(path):
    spec = LANGS.get(Path(str(path)).suffix.lower())
    return spec[0] if spec else None


def missing_tool(path):
    """Name of the first tool that is needed but not installed, or None."""
    spec = LANGS.get(Path(str(path)).suffix.lower())
    if not spec:
        return None
    for step in spec[1]:
        tool = step[0]
        if tool.startswith("{"):
            continue
        if not (os.path.isabs(tool) and os.path.exists(tool)) and shutil.which(tool) is None:
            return tool
    return None


def build_steps(path, out_dir):
    """The argv lists to run, with placeholders filled in."""
    spec = LANGS[Path(str(path)).suffix.lower()]
    p = Path(str(path)).resolve()
    exe = str(Path(out_dir) / ("bbc-program.exe" if os.name == "nt" else "bbc-program"))
    steps = []
    for step in spec[1]:
        steps.append([a.replace("{file}", str(p)).replace("{out}", exe).replace("{dir}", str(p.parent)) for a in step])
    return steps


class Runner(QObject):
    """Runs a file. Signals: output(text, is_error), finished(exit_code, stderr_text, was_stopped)."""
    output = pyqtSignal(str, bool)
    finished = pyqtSignal(int, str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.proc = None
        self.steps = []
        self.errors = ""
        self.stopped = False
        self.tmp = None
        self.cwd = None

    def is_running(self):
        return self.proc is not None

    def start(self, path):
        if self.proc is not None:
            return
        self.tmp = tempfile.mkdtemp(prefix="bytebellcode-")
        self.steps = build_steps(path, self.tmp)
        self.cwd = str(Path(str(path)).resolve().parent)
        self.errors = ""
        self.stopped = False
        self._next()

    def _next(self):
        argv = self.steps.pop(0)
        self.output.emit("> " + " ".join(argv) + "\n", False)
        proc = QProcess(self)
        proc.setWorkingDirectory(self.cwd)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        env.insert("PYTHONIOENCODING", "utf-8")
        proc.setProcessEnvironment(env)
        proc.readyReadStandardOutput.connect(lambda: self._read(proc, False))
        proc.readyReadStandardError.connect(lambda: self._read(proc, True))
        proc.finished.connect(lambda code, _status: self._step_done(code))
        proc.errorOccurred.connect(self._failed_to_start)
        self.proc = proc
        proc.start(argv[0], argv[1:])

    def _read(self, proc, is_err):
        data = bytes(proc.readAllStandardError() if is_err else proc.readAllStandardOutput()).decode("utf-8", "replace")
        if data:
            if is_err:
                self.errors += data
            self.output.emit(data, is_err)

    def _failed_to_start(self, error):
        if error == QProcess.ProcessError.FailedToStart and self.proc is not None:
            self.errors += "Could not start the program.\n"
            self.output.emit("Could not start the program.\n", True)
            self._finish(127)

    def _step_done(self, code):
        if self.proc is None:
            return
        self._read(self.proc, False)
        self._read(self.proc, True)
        if code == 0 and self.steps and not self.stopped:
            self.proc.deleteLater()
            self.proc = None
            self._next()
        else:
            self._finish(code)

    def _finish(self, code):
        proc, self.proc = self.proc, None
        if proc is not None:
            proc.deleteLater()
        if self.tmp:
            shutil.rmtree(self.tmp, ignore_errors=True)
            self.tmp = None
        self.steps = []
        self.finished.emit(code, self.errors, self.stopped)

    def send(self, text):
        """Type a line to the running program (for input())."""
        if self.proc is not None:
            self.proc.write((text + "\n").encode("utf-8"))

    def stop(self):
        if self.proc is not None:
            self.stopped = True
            self.proc.kill()

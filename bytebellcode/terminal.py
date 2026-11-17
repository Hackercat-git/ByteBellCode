"""A small terminal: type a command, see its output. Each command runs in the shell of the system (cmd on Windows,
sh elsewhere), in the current folder; `cd` changes that folder. Programs that need a full screen (vim, top) do not work here."""
import os
import shutil
import sys
from pathlib import Path

from PyQt6.QtCore import QProcess, QProcessEnvironment, Qt
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from . import runner
from .i18n import tr


def venv_env(python, path_now):
    """Environment changes that make the terminal use a virtual environment: VIRTUAL_ENV and its bin/Scripts folder first in PATH.
    {} when python is not inside a venv (the system Python needs no change)."""
    if not python:
        return {}
    bindir = Path(python).parent
    root = bindir.parent
    if not (root / "pyvenv.cfg").is_file():
        return {}
    return {"VIRTUAL_ENV": str(root), "PATH": str(bindir) + os.pathsep + path_now}


def shell_command(text):
    """(program, arguments) that runs one command line in the system shell."""
    if os.name == "nt":
        return "cmd.exe", ["/d", "/c", text]
    return (shutil.which("sh") or "/bin/sh"), ["-c", text]


class TerminalPanel(QWidget):
    def __init__(self, cwd=None):
        super().__init__()
        self.cwd = str(Path(cwd or Path.home()))
        self.proc = None
        self.history, self.history_pos = [], 0
        self.prompt = QLabel()
        self.prompt.setObjectName("sub")
        self.output = QPlainTextEdit()
        self.output.setProperty("code", True)
        self.output.setReadOnly(True)
        self.input = QLineEdit()
        self.input.setPlaceholderText(tr("Type a command and press Enter"))
        self.stop_button = QPushButton(tr("Stop"))
        self.stop_button.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.prompt)
        row.addWidget(self.input, 1)
        row.addWidget(self.stop_button)
        box = QVBoxLayout(self)
        box.addWidget(self.output, 1)
        box.addLayout(row)
        self.input.returnPressed.connect(self.submit)
        self.stop_button.clicked.connect(self.stop)
        self.input.installEventFilter(self)
        self._update_prompt()

    def _update_prompt(self):
        self.prompt.setText(Path(self.cwd).name or self.cwd)
        self.prompt.setToolTip(self.cwd)

    def set_cwd(self, folder):
        if folder and Path(folder).is_dir():
            self.cwd = str(Path(folder).resolve())
            self._update_prompt()

    def eventFilter(self, obj, event):          # Up/Down walk through earlier commands
        if obj is self.input and event.type() == event.Type.KeyPress and self.history:
            if event.key() == Qt.Key.Key_Up:
                self.history_pos = max(0, self.history_pos - 1)
                self.input.setText(self.history[self.history_pos])
                return True
            if event.key() == Qt.Key.Key_Down:
                self.history_pos = min(len(self.history), self.history_pos + 1)
                self.input.setText(self.history[self.history_pos] if self.history_pos < len(self.history) else "")
                return True
        return super().eventFilter(obj, event)

    def write(self, text):
        self.output.moveCursor(self.output.textCursor().MoveOperation.End)
        self.output.insertPlainText(text)
        self.output.ensureCursorVisible()

    def submit(self):
        text = self.input.text()
        self.input.clear()
        if self.proc is not None:                 # a command is running: the text is its input
            self.write(text + "\n")
            self.proc.write((text + "\n").encode("utf-8"))
            return
        if not text.strip():
            return
        self.history.append(text)
        self.history_pos = len(self.history)
        self.write(f"{Path(self.cwd).name or self.cwd}> {text}\n")
        self.run_command(text.strip())

    def run_command(self, text):
        words = text.split(None, 1)
        if words[0].lower() == "cd":
            target = words[1].strip().strip('"') if len(words) > 1 else str(Path.home())
            new = Path(os.path.expanduser(target))
            new = new if new.is_absolute() else Path(self.cwd) / new
            if new.is_dir():
                self.set_cwd(str(new))
            else:
                self.write(tr("No such folder: {name}").format(name=target) + "\n")
            return
        if words[0].lower() in ("clear", "cls"):
            self.output.clear()
            return
        program, args = shell_command(text)
        proc = QProcess(self)
        proc.setWorkingDirectory(self.cwd)
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")
        for key, value in venv_env(runner.find_python(), env.value("PATH", os.environ.get("PATH", ""))).items():
            env.insert(key, value)                    # the Python chosen in Run > Choose Python (a project venv) is also the terminal's
        proc.setProcessEnvironment(env)
        proc.readyReadStandardOutput.connect(lambda: self.write(bytes(proc.readAllStandardOutput()).decode(
            "utf-8" if sys.platform != "win32" else "mbcs", "replace")))
        proc.finished.connect(lambda code, _s: self._done(code))
        proc.errorOccurred.connect(lambda err: self._done(127) if err == QProcess.ProcessError.FailedToStart else None)
        self.proc = proc
        self.stop_button.setEnabled(True)
        if os.name == "nt":
            # cmd has its own quoting rules: hand it the line unchanged inside one pair of quotes (/s removes exactly that pair),
            # otherwise a command that starts with a quoted path ("C:\Program Files\x.exe" ...) is not found
            proc.setProgram(program)
            proc.setNativeArguments('/d /s /c "' + text + '"')
            proc.start()
        else:
            proc.start(program, args)

    def _done(self, code):
        if self.proc is None:
            return
        proc, self.proc = self.proc, None
        proc.deleteLater()
        self.stop_button.setEnabled(False)
        if code:
            self.write(f"[{tr('exit code')} {code}]\n")

    def stop(self):
        if self.proc is not None:
            runner.kill_tree(self.proc)

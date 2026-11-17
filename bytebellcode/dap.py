"""Debug Adapter Protocol client: one debugger interface for Python (debugpy), JavaScript (js-debug / node inspector adapter) and
C/C++/Rust (lldb-dap, gdb --interpreter=dap). We talk JSON with Content-Length headers to the adapter over stdio.

DapSession wraps the conversation: launch, breakpoints, continue/next/step in/out, stack, variables. Messages arrive on a reader
thread and are handed to Qt through signals, so the window never blocks. Only adapters that are installed can be used (find_adapter)."""
import itertools
import json
import shutil
import subprocess
import sys
import threading
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal

from .i18n import tr


def encode(message):
    body = json.dumps(message, separators=(",", ":")).encode("utf-8")
    return b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body


def read_message(stream):
    """One DAP message from a binary stream, or None at the end."""
    length = None
    while True:
        line = stream.readline()
        if not line:
            return None
        line = line.strip()
        if not line:
            break
        if line.lower().startswith(b"content-length:"):
            length = int(line.split(b":", 1)[1])
    if length is None:
        return None
    body = stream.read(length)
    if len(body) < length:
        return None
    return json.loads(body.decode("utf-8"))


# language -> how to start an adapter: a list of candidate commands (first that exists wins)
ADAPTERS = {
    "python": [[sys.executable, "-m", "debugpy.adapter"]],
    "c": [["lldb-dap"], ["lldb-vscode"], ["gdb", "--interpreter=dap"]],
    "cpp": [["lldb-dap"], ["lldb-vscode"], ["gdb", "--interpreter=dap"]],
    "rust": [["lldb-dap"], ["lldb-vscode"], ["gdb", "--interpreter=dap"]],
    "javascript": [["js-debug-adapter"], ["node-debug-adapter"]],
}
LANGUAGE_OF = {".py": "python", ".c": "c", ".cc": "cpp", ".cpp": "cpp", ".rs": "rust", ".js": "javascript", ".mjs": "javascript"}


def language_of(path):
    return LANGUAGE_OF.get(Path(path).suffix.lower())


def _python_has_debugpy(python):
    try:
        return subprocess.run([python, "-c", "import debugpy"], capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def find_adapter(language, python=None):
    """argv of an installed adapter for the language, or None."""
    if language == "python":
        python = python or sys.executable
        return [python, "-m", "debugpy.adapter"] if _python_has_debugpy(python) else None
    for argv in ADAPTERS.get(language, []):
        for name in [argv[0]] + ([f"{argv[0]}-{v}" for v in range(30, 13, -1)] if argv[0].startswith("lldb-") else []):
            exe = shutil.which(name)              # Debian and Ubuntu only ship the versioned name, like lldb-dap-19
            if exe:
                return [exe, *argv[1:]]
    return None


def install_hint(language):
    return {"python": "pip install debugpy", "javascript": "npm install -g @vscode/js-debug  (or use the Python debugger)",
            }.get(language, "install lldb (it comes with lldb-dap) or gdb 14+")


def launch_arguments(language, path, cwd=None, args=None):
    """The 'launch' request body for a language."""
    base = {"name": "ByteBell Code", "request": "launch", "cwd": str(cwd or Path(path).parent), "args": list(args or []),
            "stopOnEntry": False}
    if language == "python":
        return {**base, "type": "python", "program": str(path), "console": "internalConsole", "justMyCode": True}
    if language == "javascript":
        return {**base, "type": "pwa-node", "program": str(path)}
    return {**base, "type": "lldb", "program": str(path)}          # native programs: the path of the compiled binary


class DapSession(QObject):
    stopped = pyqtSignal(str, int, str)        # file, line, reason
    output = pyqtSignal(str)
    variables_ready = pyqtSignal(list)         # [(name, value)]
    evaluated = pyqtSignal(str, str)           # watch expression, its value (or the error)
    ended = pyqtSignal()
    failed = pyqtSignal(str)

    def __init__(self, argv, parent=None):
        super().__init__(parent)
        self.argv = argv
        self.proc = None
        self.seq = itertools.count(1)
        self.pending = {}                      # seq -> callback(response)
        self.lock = threading.Lock()
        self.thread_id = 1
        self.frame_id = None
        self.running = False
        self.breakpoints = {}                  # path -> [lines]
        self.conditions = {}                   # path -> {line: expression}
        self._events = []
        self._ended = False

    # ---- transport
    def start(self):
        try:
            self.proc = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         creationflags=0x08000000 if sys.platform == "win32" else 0)
        except OSError as e:
            self.failed.emit(str(e))
            return False
        self.running = True
        threading.Thread(target=self._reader, daemon=True).start()
        return True

    def _reader(self):
        try:
            while True:
                message = read_message(self.proc.stdout)
                if message is None:
                    break
                self._handle(message)
        except (OSError, ValueError):
            pass
        self._finish()

    def _finish(self):
        """Tell the window once that the session is over (the adapter's 'terminated' event and the closing pipe both say so)."""
        if not self._ended:
            self._ended = True
            self.running = False
            self.ended.emit()

    def send(self, command, arguments=None, callback=None):
        seq = next(self.seq)
        if callback is not None:
            with self.lock:
                self.pending[seq] = callback
        try:
            self.proc.stdin.write(encode({"seq": seq, "type": "request", "command": command, "arguments": arguments or {}}))
            self.proc.stdin.flush()
        except (OSError, AttributeError, ValueError):
            self.running = False
        return seq

    def _handle(self, message):
        kind = message.get("type")
        if kind == "response":
            with self.lock:
                callback = self.pending.pop(message.get("request_seq"), None)
            if callback:
                callback(message)
        elif kind == "event":
            self._event(message.get("event"), message.get("body") or {})
        elif kind == "request" and message.get("command") == "runInTerminal":     # adapters may ask us to start the program
            args = message.get("body", message.get("arguments", {})).get("args", [])
            try:
                subprocess.Popen(args)
            except OSError:
                pass

    def _event(self, name, body):
        if name == "initialized":
            self._send_breakpoints()
            self.send("configurationDone")
        elif name == "stopped":
            self.thread_id = body.get("threadId", self.thread_id) or 1
            reason = body.get("reason", "")
            self.send("stackTrace", {"threadId": self.thread_id, "levels": 1}, lambda r: self._on_stack(r, reason))
        elif name == "output":
            if body.get("category") in (None, "stdout", "stderr", "console"):
                self.output.emit(body.get("output", ""))
        elif name in ("terminated", "exited"):
            self._finish()

    def _on_stack(self, response, reason):
        frames = (response.get("body") or {}).get("stackFrames") or []
        if not frames:
            return
        top = frames[0]
        self.frame_id = top.get("id")
        path = (top.get("source") or {}).get("path", "")
        self.stopped.emit(path, int(top.get("line", 0)), reason)
        self.send("scopes", {"frameId": self.frame_id}, self._on_scopes)

    def _on_scopes(self, response):
        scopes = (response.get("body") or {}).get("scopes") or []
        if not scopes:
            self.variables_ready.emit([])
            return
        self.send("variables", {"variablesReference": scopes[0]["variablesReference"]}, self._on_variables)

    def _on_variables(self, response):
        items = (response.get("body") or {}).get("variables") or []
        # debugpy adds groups ("special variables", "function variables") without a value: not useful in the list
        self.variables_ready.emit([(v.get("name", ""), v.get("value", "")) for v in items
                                   if not (v.get("value", "") == "" and str(v.get("name", "")).endswith(" variables"))])

    # ---- the conversation
    def debug(self, language, path, breakpoints=None, cwd=None, args=None, conditions=None):
        """initialize + launch; the adapter then says 'initialized' and we send the breakpoints.
        conditions: {path: {line: 'x > 3'}}, a breakpoint that only stops when its expression is true."""
        if not self.start():
            return False
        self.breakpoints = {str(k): sorted(v) for k, v in (breakpoints or {}).items()}
        self.conditions = {str(k): dict(v) for k, v in (conditions or {}).items()}
        self.send("initialize", {"clientID": "bytebellcode", "adapterID": language, "linesStartAt1": True, "columnsStartAt1": True,
                                 "pathFormat": "path", "supportsRunInTerminalRequest": False})
        self.send("launch", launch_arguments(language, path, cwd, args))
        return True

    def _send_breakpoints(self):
        for path in self.breakpoints:
            self.send("setBreakpoints", self.breakpoint_request(path))

    def breakpoint_request(self, path):
        conditions = self.conditions.get(path, {})
        return {"source": {"path": path},
                "breakpoints": [({"line": n, "condition": conditions[n]} if conditions.get(n) else {"line": n}) for n in self.breakpoints[path]]}

    def set_breakpoints(self, path, lines, conditions=None):
        self.breakpoints[str(path)] = sorted(lines)
        self.conditions[str(path)] = dict(conditions or {})
        if self.running:
            self.send("setBreakpoints", self.breakpoint_request(str(path)))

    def resume(self):
        self.send("continue", {"threadId": self.thread_id})

    def step_over(self):
        self.send("next", {"threadId": self.thread_id})

    def step_in(self):
        self.send("stepIn", {"threadId": self.thread_id})

    def step_out(self):
        self.send("stepOut", {"threadId": self.thread_id})

    def evaluate(self, expression, callback=None):
        """Value of an expression in the stopped frame. The answer arrives as the 'evaluated' signal (and in callback, on the reader thread)."""
        def done(response):
            result = (response.get("body") or {}).get("result", response.get("message", ""))
            self.evaluated.emit(expression, str(result))
            if callback is not None:
                callback(result)
        self.send("evaluate", {"expression": expression, "frameId": self.frame_id, "context": "watch"}, done)

    def stop(self):
        if self.proc is None:
            return
        try:
            self.send("disconnect", {"terminateDebuggee": True})
            self.proc.stdin.close()
        except (OSError, ValueError):
            pass
        try:
            self.proc.wait(timeout=3)
        except (subprocess.TimeoutExpired, OSError):
            self.proc.kill()
        self.running = False


def explain_missing(language):
    return tr("No debugger found for {lang}. Install one with: {hint}").format(lang=language, hint=install_hint(language))


def compile_native(path, out_dir):
    """Compile a C/C++ file with debug info (-g -O0) for the debugger. Returns (binary path, error text)."""
    path = Path(path)
    compiler = next((shutil.which(c) for c in (("g++", "clang++", "c++") if path.suffix.lower() in (".cc", ".cpp") else ("gcc", "clang", "cc"))
                     if shutil.which(c)), None)
    if compiler is None:
        return None, tr("No C compiler found (install gcc or clang).")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    binary = out_dir / (path.stem + (".exe" if sys.platform == "win32" else ""))
    run = subprocess.run([compiler, "-g", "-O0", str(path), "-o", str(binary)], capture_output=True, text=True,
                         creationflags=0x08000000 if sys.platform == "win32" else 0)
    if run.returncode != 0:
        return None, (run.stderr or run.stdout).strip()
    return binary, ""

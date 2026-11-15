"""Run the current file with the right tool and stream the output. Chained steps (compile, then run) are supported."""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PyQt6.QtCore import QObject, QProcess, QProcessEnvironment, pyqtSignal

# extension -> (display name, [argv templates]); {file} = the script, {out} = compiled program, {dir} = its folder,
# {python} and {bash} = the interpreter found by find_python() / find_bash()
LANGS = {
    ".py": ("Python", [["{python}", "-u", "{file}"]]),
    ".js": ("JavaScript", [["node", "{file}"]]),
    ".mjs": ("JavaScript", [["node", "{file}"]]),
    ".sh": ("Bash", [["{bash}", "{file}"]]),
    ".java": ("Java", [["java", "{file}"]]),
    ".c": ("C", [["gcc", "{file}", "-o", "{out}"], ["{out}"]]),
    ".cpp": ("C++", [["g++", "{file}", "-o", "{out}"], ["{out}"]]),
    ".go": ("Go", [["go", "run", "{file}"]]),
    ".rs": ("Rust", [["rustc", "{file}", "-o", "{out}"], ["{out}"]]),
    ".php": ("PHP", [["php", "{file}"]]),
    ".rb": ("Ruby", [["ruby", "{file}"]]),
    ".pl": ("Perl", [["perl", "{file}"]]),
    ".lua": ("Lua", [["lua", "{file}"]]),
    ".r": ("R", [["Rscript", "{file}"]]),
    ".jl": ("Julia", [["julia", "{file}"]]),
    ".ts": ("TypeScript", [["npx", "--yes", "tsx", "{file}"]]),
    ".cs": ("C#", [["dotnet", "run", "{file}"]]),
    ".dart": ("Dart", [["dart", "run", "{file}"]]),
    ".bat": ("Batch", [["cmd", "/c", "{file}"]]),
    ".cmd": ("Batch", [["cmd", "/c", "{file}"]]),
    ".ps1": ("PowerShell", [["{pwsh}", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "{file}"]]),
}

_HINTS_ARCH = {"python": "sudo pacman -S python", "node": "sudo pacman -S nodejs", "java": "sudo pacman -S jdk-openjdk",
               "gcc": "sudo pacman -S gcc", "g++": "sudo pacman -S gcc", "go": "sudo pacman -S go",
               "bash": "sudo pacman -S bash",
    "rustc": "sudo pacman -S rust",
    "php": "sudo pacman -S php",
    "ruby": "sudo pacman -S ruby",
    "perl": "sudo pacman -S perl",
    "lua": "sudo pacman -S lua",
    "Rscript": "sudo pacman -S r",
    "julia": "sudo pacman -S julia",
    "npx": "sudo pacman -S nodejs npm",
    "dotnet": "sudo pacman -S dotnet-sdk",
    "dart": "yay -S dart",
    "pwsh": "yay -S powershell-bin",
    "cmd": "Batch files only run on Windows"}
_HINTS_WINDOWS = {"python": "winget install Python.Python.3.12", "node": "winget install OpenJS.NodeJS.LTS",
                  "java": "winget install EclipseAdoptium.Temurin.21.JDK",
                  "gcc": "winget install BrechtSanders.WinLibs.POSIX.UCRT",
                  "g++": "winget install BrechtSanders.WinLibs.POSIX.UCRT", "go": "winget install GoLang.Go",
                  "bash": "winget install Git.Git   (it includes Git Bash)",
    "rustc": "winget install Rustlang.Rustup",
    "php": "winget install PHP.PHP.8.3",
    "ruby": "winget install RubyInstallerTeam.Ruby.3.3",
    "perl": "winget install StrawberryPerl.StrawberryPerl",
    "lua": "winget install DEVCOM.Lua",
    "Rscript": "winget install RProject.R",
    "julia": "winget install Julialang.Julia",
    "npx": "winget install OpenJS.NodeJS.LTS",
    "dotnet": "winget install Microsoft.DotNet.SDK.9",
    "dart": "winget install Google.DartSDK",
    "pwsh": "winget install Microsoft.PowerShell"}
_HINTS_MAC = {"python": "brew install python", "node": "brew install node", "java": "brew install openjdk",
              "gcc": "xcode-select --install", "g++": "xcode-select --install", "go": "brew install go",
              "bash": "brew install bash",
    "rustc": "brew install rust",
    "php": "brew install php",
    "ruby": "brew install ruby",
    "perl": "brew install perl",
    "lua": "brew install lua",
    "Rscript": "brew install r",
    "julia": "brew install julia",
    "npx": "brew install node",
    "dotnet": "brew install dotnet",
    "dart": "brew install dart",
    "pwsh": "brew install powershell",
    "cmd": "Batch files only run on Windows"}


WINGET_IDS = {"python": "Python.Python.3.12", "node": "OpenJS.NodeJS.LTS", "java": "EclipseAdoptium.Temurin.21.JDK",
              "gcc": "BrechtSanders.WinLibs.POSIX.UCRT", "g++": "BrechtSanders.WinLibs.POSIX.UCRT", "go": "GoLang.Go",
              "bash": "Git.Git",
    "rustc": "Rustlang.Rustup",
    "php": "PHP.PHP.8.3",
    "ruby": "RubyInstallerTeam.Ruby.3.3",
    "perl": "StrawberryPerl.StrawberryPerl",
    "lua": "DEVCOM.Lua",
    "Rscript": "RProject.R",
    "julia": "Julialang.Julia",
    "npx": "OpenJS.NodeJS.LTS",
    "dotnet": "Microsoft.DotNet.SDK.9",
    "dart": "Google.DartSDK",
    "pwsh": "Microsoft.PowerShell"}


def can_auto_install(tool):
    """True when the tool can be installed with one click: Windows with winget (Linux and Mac need a password in a terminal)."""
    return os.name == "nt" and tool in WINGET_IDS and shutil.which("winget") is not None


def install_command(tool):
    """The command that installs a tool: a full winget line on Windows, otherwise the same text as install_hint()."""
    if os.name == "nt" and tool in WINGET_IDS:
        return f"winget install --id {WINGET_IDS[tool]} -e --accept-source-agreements --accept-package-agreements"
    return install_hint(tool)


def refresh_path():
    """Windows: a program installed after ByteBell Code started is not on our PATH yet. Read the current PATH from the registry."""
    if os.name != "nt":
        return False
    try:
        import winreg
        parts = []
        for root, sub in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                          (winreg.HKEY_CURRENT_USER, "Environment")):
            try:
                with winreg.OpenKey(root, sub) as key:
                    parts.append(os.path.expandvars(winreg.QueryValueEx(key, "Path")[0]))
            except OSError:
                continue
        fresh = ";".join(p for p in parts if p)
        if fresh:
            known = set(os.environ.get("PATH", "").lower().split(";"))
            extra = [p for p in fresh.split(";") if p and p.lower() not in known]
            os.environ["PATH"] = os.environ.get("PATH", "") + (";" + ";".join(extra) if extra else "")
            return bool(extra)
    except ImportError:
        pass
    return False


def install_hint(tool):
    """The command that installs a missing tool on this operating system."""
    table = _HINTS_WINDOWS if os.name == "nt" else _HINTS_MAC if sys.platform == "darwin" else _HINTS_ARCH
    return table.get(tool, "your package manager")


# ---- finding interpreters. A frozen .exe cannot use sys.executable (that is the editor itself), and on Windows
# "python" may be the Microsoft Store stub, so every candidate is asked to prove it is Python 3.
_cache = {}
_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _ask_python(argv):
    try:
        out = subprocess.run(argv + ["-c", "import sys; print(sys.version_info[0]); print(sys.executable)"],
                             capture_output=True, text=True, timeout=10, creationflags=_NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = out.stdout.strip().splitlines()
    if out.returncode == 0 and len(lines) >= 2 and lines[0] == "3" and os.path.exists(lines[1]):
        return lines[1]
    return None


def set_python(path):
    """Use this interpreter for running, debugging, tests and pip (a venv or another Python). None = automatic."""
    _cache.pop("python", None)
    _cache["python_choice"] = path or None


def chosen_python():
    return _cache.get("python_choice")


def find_python():
    """Path of a working Python 3, or None."""
    choice = _cache.get("python_choice")
    if choice and os.path.exists(choice):
        return choice
    if "python" in _cache:
        return _cache["python"]
    candidates = []
    if not getattr(sys, "frozen", False):
        candidates.append([sys.executable])
    for name in ("python3", "python"):
        found = shutil.which(name)
        if found:
            candidates.append([found])
    if os.name == "nt" and shutil.which("py"):
        candidates.append([shutil.which("py"), "-3"])
    result = None
    for argv in candidates:
        result = _ask_python(argv)
        if result:
            break
    _cache["python"] = result
    return result


def find_bash():
    """Path of a bash that can run a script, or None. On Windows: Git Bash (not the WSL launcher in System32)."""
    if "bash" in _cache:
        return _cache["bash"]
    result = None
    if os.name == "nt":
        roots = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", ""),
                 os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs")]
        for root in roots:
            candidate = os.path.join(root, "Git", "bin", "bash.exe")
            if root and os.path.exists(candidate):
                result = candidate
                break
        if result is None:
            found = shutil.which("bash")
            if found and "system32" not in found.lower():
                result = found
    else:
        result = shutil.which("bash")
    _cache["bash"] = result
    return result


def find_pwsh():
    """PowerShell 7 (pwsh) if installed; on Windows the built-in Windows PowerShell is good enough."""
    if "pwsh" in _cache:
        return _cache["pwsh"]
    result = shutil.which("pwsh") or (shutil.which("powershell") if os.name == "nt" else None)
    _cache["pwsh"] = result
    return result


def forget_tools():
    """Forget the cached lookups (after installing something, and in tests)."""
    choice = _cache.get("python_choice")
    _cache.clear()
    if choice:
        _cache["python_choice"] = choice


def resolve(tool):
    """Full path of a tool, or None when it is not installed."""
    if tool == "{python}":
        return find_python()
    if tool == "{bash}":
        return find_bash()
    if tool == "{pwsh}":
        return find_pwsh()
    if tool.startswith("{"):
        return tool
    if os.path.isabs(tool):
        return tool if os.path.exists(tool) else None
    return shutil.which(tool)


def runnable(path):
    return Path(str(path)).suffix.lower() in LANGS


def language_name(path):
    spec = LANGS.get(Path(str(path)).suffix.lower())
    return spec[0] if spec else None


def missing_tool(path):
    """Name of the first tool that is needed but not installed (python, bash, node, ...), or None."""
    spec = LANGS.get(Path(str(path)).suffix.lower())
    if not spec:
        return None
    for step in spec[1]:
        tool = step[0]
        if tool == "{out}":
            continue
        if resolve(tool) is None:
            return tool.strip("{}")
    return None


def build_steps(path, out_dir):
    """The argv lists to run, with placeholders filled in."""
    spec = LANGS[Path(str(path)).suffix.lower()]
    p = Path(str(path)).resolve()
    exe = str(Path(out_dir) / ("bbc-program.exe" if os.name == "nt" else "bbc-program"))
    steps = []
    for step in spec[1]:
        is_bash = step[0] == "{bash}"
        file_arg = p.as_posix() if is_bash else str(p)   # Git Bash eats backslashes in Windows paths
        argv = []
        for a in step:
            if a == "{python}":
                a = find_python() or sys.executable
            elif a == "{bash}":
                a = find_bash() or "bash"
            elif a == "{pwsh}":
                a = find_pwsh() or "pwsh"
            else:
                a = a.replace("{file}", file_arg).replace("{out}", exe).replace("{dir}", str(p.parent))
            argv.append(a)
        steps.append(argv)
    return steps


def split_args(text):
    """Split a typed argument line into a list, honouring quotes. Bad quoting falls back to plain spaces."""
    text = (text or "").strip()
    if not text:
        return []
    try:
        parts = shlex.split(text, posix=(os.name != "nt"))
    except ValueError:
        return text.split()
    return [p[1:-1] if len(p) > 1 and p[0] == p[-1] and p[0] in "\"'" else p for p in parts]


def kill_tree(proc):
    """Stop the program and everything it started (on Windows kill() only ends the direct child)."""
    if os.name == "nt" and proc.processId():
        try:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.processId())], capture_output=True, timeout=10,
                           creationflags=_NO_WINDOW)
            return
        except (OSError, subprocess.SubprocessError):
            pass
    proc.kill()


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

    def start(self, path, debug=False, args=""):
        """Run a file. debug=True (Python only) starts it under pdb, waiting at the first line.
        args: command-line arguments for the program, as typed ("--fast \\"two words\\"")."""
        if self.proc is not None:
            return
        self.tmp = tempfile.mkdtemp(prefix="bytebellcode-")
        extra = split_args(args)
        if debug:
            python = find_python() or sys.executable
            self.steps = [[python, "-u", "-m", "pdb", str(Path(str(path)).resolve())]]
        else:
            self.steps = build_steps(path, self.tmp)
        if extra:
            self.steps[-1] = self.steps[-1] + extra     # the arguments belong to the last step: the program itself
        self.cwd = str(Path(str(path)).resolve().parent)
        self.errors = ""
        self.stopped = False
        self._next()

    def _next(self):
        argv = self.steps.pop(0)
        shown = [Path(a).name if os.path.isabs(a) else a for a in argv]      # file names only: the full paths are noise
        self.output.emit("> " + " ".join(shown) + "\n", False)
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
            kill_tree(self.proc)

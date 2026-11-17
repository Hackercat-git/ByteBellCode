"""Disassembly: shows the machine code of a program with objdump (or llvm-objdump, or radare2 when installed).
No disassembler of our own: this only finds the tool, runs it and tidies the output."""
import re
import shutil
import subprocess

TOOLS = ["objdump", "llvm-objdump", "rizin", "r2", "radare2"]
SYMBOL = re.compile(r"^([0-9a-f]+) <([^>]+)>:$")


def find_tool(which=None):
    """(name, path) of the first disassembler on PATH, or None. which: tools to prefer in this order."""
    for name in which or TOOLS:
        path = shutil.which(name)
        if path:
            return name, path
    return None


def command(tool, path, function=None, intel=True):
    name, exe = tool
    if name in ("objdump", "llvm-objdump"):
        args = [exe, "-d", "--no-show-raw-insn"]
        if intel:
            args += ["-M", "intel"] if name == "objdump" else ["--x86-asm-syntax=intel"]
        if function:
            args += [f"--disassemble={function}"]
        return args + [str(path)]
    script = f"pdf @ {function}" if function else "pd 400"
    return [exe, "-q", "-c", f"aa; {script}", str(path)]


def run(path, function=None, intel=True, tool=None, timeout=60):
    """Disassembly text; raises FileNotFoundError when no tool is installed."""
    tool = tool or find_tool()
    if tool is None:
        raise FileNotFoundError("objdump")
    result = subprocess.run(command(tool, path, function, intel), capture_output=True, timeout=timeout, text=True,
                            encoding="utf-8", errors="replace")
    if result.returncode != 0 and not result.stdout:
        raise RuntimeError(result.stderr.strip() or f"exit {result.returncode}")
    return result.stdout


def functions(text):
    """Names of the functions in objdump output, in order."""
    return [m.group(2) for m in (SYMBOL.match(line) for line in text.split("\n")) if m and "-0x" not in m.group(2)]


def section(text, function):
    """Only the lines of one function from objdump output."""
    out, inside = [], False
    for line in text.split("\n"):
        m = SYMBOL.match(line)
        if m:
            inside = m.group(2) == function
        if inside:
            out.append(line)
    return "\n".join(out)


def calls(text):
    """The names called in a disassembly: ['puts@plt', 'gets@plt', ...]."""
    return re.findall(r"call[q]?\s+[0-9a-f]+\s+<([^>]+)>", text)

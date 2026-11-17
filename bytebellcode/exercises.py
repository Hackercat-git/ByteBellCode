"""Small Python exercises with an automatic check. Pure logic, no Qt: the dialog is in exercises_ui.py.

Each exercise: a starter file, and test cases (input typed to the program, expected output). A solution passes when
its output matches for every case (trailing spaces and blank lines at the end are ignored)."""
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Exercise:
    id: str
    title: str
    title_nl: str
    text: str
    text_nl: str
    starter: str
    cases: list = field(default_factory=list)   # [(stdin text, expected stdout text), ...]
    lang: str = "python"                        # python, javascript or bash


EXERCISES = [
    Exercise("hello", "Say hello", "Zeg hallo",
             "Make the program print exactly: Hello, world!",
             "Laat het programma precies dit afdrukken: Hello, world!",
             "# Print the text Hello, world!\n", [("", "Hello, world!")]),
    Exercise("sum", "Add two numbers", "Twee getallen optellen",
             "Read two whole numbers (one per line) and print their sum.\nExample: 3 and 4 gives 7.",
             "Lees twee gehele getallen (een per regel) en druk de som af.\nVoorbeeld: 3 en 4 geeft 7.",
             "a = int(input())\nb = int(input())\n# print the sum\n",
             [("3\n4\n", "7"), ("10\n-2\n", "8"), ("0\n0\n", "0")]),
    Exercise("count", "Count to ten", "Tel tot tien",
             "Print the numbers 1 to 10, each on its own line.",
             "Druk de getallen 1 tot en met 10 af, elk op een eigen regel.",
             "# hint: for i in range(1, 11):\n", [("", "\n".join(str(i) for i in range(1, 11)))]),
    Exercise("evenodd", "Even or odd", "Even of oneven",
             "Read a whole number. Print even if it is even, otherwise odd.",
             "Lees een geheel getal. Druk even af als het even is, anders odd.",
             "n = int(input())\n# hint: n % 2 gives the remainder of n divided by 2\n",
             [("4\n", "even"), ("7\n", "odd"), ("0\n", "even")]),
    Exercise("max3", "Biggest of three", "Grootste van drie",
             "Read three whole numbers (one per line) and print the biggest.",
             "Lees drie gehele getallen (een per regel) en druk het grootste af.",
             "a = int(input())\nb = int(input())\nc = int(input())\n",
             [("1\n5\n3\n", "5"), ("9\n2\n4\n", "9"), ("-1\n-5\n-3\n", "-1")]),
    Exercise("reverse", "Reverse a word", "Een woord omdraaien",
             "Read a word and print it backwards. Example: cat gives tac.",
             "Lees een woord en druk het achterstevoren af. Voorbeeld: kat geeft tak.",
             "word = input()\n# hint: word[::-1]\n", [("cat\n", "tac"), ("python\n", "nohtyp"), ("a\n", "a")]),
    Exercise("vowels", "Count the vowels", "Tel de klinkers",
             "Read a sentence and print how many vowels (a, e, i, o, u) it has. Capitals count too.",
             "Lees een zin en druk af hoeveel klinkers (a, e, i, o, u) hij heeft. Hoofdletters tellen mee.",
             "text = input()\n", [("hello\n", "2"), ("Python\n", "1"), ("AEIOU xyz\n", "5")]),
    Exercise("factorial", "Factorial", "Faculteit",
             "Read a number n and print n! (1 * 2 * ... * n). 0! is 1. Example: 5 gives 120.",
             "Lees een getal n en druk n! af (1 * 2 * ... * n). 0! is 1. Voorbeeld: 5 geeft 120.",
             "n = int(input())\n", [("5\n", "120"), ("0\n", "1"), ("1\n", "1"), ("10\n", "3628800")]),
    Exercise("fizzbuzz", "FizzBuzz", "FizzBuzz",
             "Print 1 to 15. For multiples of 3 print Fizz, of 5 print Buzz, of both print FizzBuzz.",
             "Druk 1 tot en met 15 af. Bij veelvouden van 3 Fizz, van 5 Buzz, van beide FizzBuzz.",
             "# hint: check 15 first\n",
             [("", "\n".join("FizzBuzz" if i % 15 == 0 else "Fizz" if i % 3 == 0 else "Buzz" if i % 5 == 0 else str(i)
                              for i in range(1, 16)))]),
    Exercise("findbug", "Find the bug", "Vind de fout",
             "This program should print the sum of 1 to 5 (15), but it prints something else. Fix it.",
             "Dit programma moet de som van 1 tot en met 5 (15) afdrukken, maar doet iets anders. Repareer het.",
             "total = 0\nfor i in range(1, 5):\n    total = total + i\nprint(total)\n", [("", "15")]),
]

JS_READ = "const lines = require('fs').readFileSync(0, 'utf8').split('\\n');   // lines[0] is the first line typed\n"

EXERCISES += [
    Exercise("js-hello", "JavaScript: say hello", "JavaScript: zeg hallo",
             "Make the program print exactly: Hello, world!",
             "Laat het programma precies dit afdrukken: Hello, world!",
             "// hint: console.log(\"...\");\n", [("", "Hello, world!")], "javascript"),
    Exercise("js-sum", "JavaScript: add two numbers", "JavaScript: twee getallen optellen",
             "Read two whole numbers (one per line) and print their sum.",
             "Lees twee gehele getallen (een per regel) en druk de som af.",
             JS_READ + "const a = Number(lines[0]);\nconst b = Number(lines[1]);\n// print the sum\n",
             [("3\n4\n", "7"), ("10\n-2\n", "8")], "javascript"),
    Exercise("js-count", "JavaScript: count to five", "JavaScript: tel tot vijf",
             "Print the numbers 1 to 5, each on its own line.",
             "Druk de getallen 1 tot en met 5 af, elk op een eigen regel.",
             "// hint: for (let i = 1; i <= 5; i++) { ... }\n", [("", "1\n2\n3\n4\n5")], "javascript"),
    Exercise("js-reverse", "JavaScript: reverse a word", "JavaScript: een woord omdraaien",
             "Read a word and print it backwards. Example: cat gives tac.",
             "Lees een woord en druk het achterstevoren af. Voorbeeld: kat geeft tak.",
             JS_READ + "const word = lines[0];\n// hint: word.split('').reverse().join('')\n",
             [("cat\n", "tac"), ("node\n", "edon")], "javascript"),
    Exercise("sh-hello", "Bash: say hello", "Bash: zeg hallo",
             "Make the script print exactly: Hello, world!",
             "Laat het script precies dit afdrukken: Hello, world!",
             "#!/usr/bin/env bash\n# hint: echo \"...\"\n", [("", "Hello, world!")], "bash"),
    Exercise("sh-sum", "Bash: add two numbers", "Bash: twee getallen optellen",
             "Read two whole numbers (one per line) and print their sum.",
             "Lees twee gehele getallen (een per regel) en druk de som af.",
             "#!/usr/bin/env bash\nread a\nread b\n# hint: echo $((a + b))\n",
             [("3\n4\n", "7"), ("10\n-2\n", "8")], "bash"),
    Exercise("sh-count", "Bash: count to five", "Bash: tel tot vijf",
             "Print the numbers 1 to 5, each on its own line.",
             "Druk de getallen 1 tot en met 5 af, elk op een eigen regel.",
             "#!/usr/bin/env bash\n# hint: for i in 1 2 3 4 5; do ... done\n", [("", "1\n2\n3\n4\n5")], "bash"),
    Exercise("java-hello", "Java: say hello", "Java: zeg hallo",
             "Make the program print exactly: Hello, world!",
             "Laat het programma precies dit afdrukken: Hello, world!",
             "public class Main {\n    public static void main(String[] args) {\n        // hint: System.out.println(\"...\");\n    }\n}\n",
             [("", "Hello, world!")], "java"),
    Exercise("java-sum", "Java: add two numbers", "Java: twee getallen optellen",
             "Read two whole numbers (one per line) and print their sum.",
             "Lees twee gehele getallen (een per regel) en druk de som af.",
             "import java.util.Scanner;\n\npublic class Main {\n    public static void main(String[] args) {\n"
             "        Scanner in = new Scanner(System.in);\n        int a = in.nextInt();\n        int b = in.nextInt();\n        // print the sum\n    }\n}\n",
             [("3\n4\n", "7"), ("10\n-2\n", "8")], "java"),
    Exercise("java-count", "Java: count to five", "Java: tel tot vijf",
             "Print the numbers 1 to 5, each on its own line.",
             "Druk de getallen 1 tot en met 5 af, elk op een eigen regel.",
             "public class Main {\n    public static void main(String[] args) {\n        // hint: for (int i = 1; i <= 5; i++) { ... }\n    }\n}\n",
             [("", "1\n2\n3\n4\n5")], "java"),
    Exercise("java-evenodd", "Java: even or odd", "Java: even of oneven",
             "Read a whole number. Print even if it is even, otherwise odd.",
             "Lees een geheel getal. Druk even af als het even is, anders odd.",
             "import java.util.Scanner;\n\npublic class Main {\n    public static void main(String[] args) {\n"
             "        int n = new Scanner(System.in).nextInt();\n        // hint: n % 2 is the remainder\n    }\n}\n",
             [("4\n", "even"), ("7\n", "odd")], "java"),
]

EXTENSIONS = {"python": ".py", "javascript": ".js", "bash": ".sh", "java": ".java"}
TOOL_NAMES = {"python": "python", "javascript": "node", "bash": "bash", "java": "java"}

BY_ID = {e.id: e for e in EXERCISES}


def interpreter(exercise):
    """Full path of the program that runs this exercise (python, node or bash), or None when it is not installed."""
    if exercise.lang == "python":
        return None                       # the caller knows the Python to use (runner.find_python)
    if exercise.lang == "bash":
        return find_bash()
    return shutil.which(TOOL_NAMES[exercise.lang])


def find_bash():
    """bash on this computer. On Windows the WSL launcher in System32 is skipped (it cannot read Windows paths); Git Bash is used."""
    import os
    found = shutil.which("bash")
    if os.name != "nt":
        return found
    for candidate in (os.path.join(os.environ.get("ProgramFiles", ""), "Git", "bin", "bash.exe"),
                      os.path.join(os.environ.get("ProgramFiles(x86)", ""), "Git", "bin", "bash.exe"),
                      os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Git", "bin", "bash.exe")):
        if os.path.isfile(candidate):
            return candidate
    if found and "system32" not in found.lower() and "windowsapps" not in found.lower():
        return found
    return None


def normalize(text):
    return "\n".join(line.rstrip() for line in text.strip().splitlines())


def prepare(exercise, base_dir):
    """Create the starter file (never overwrites the learner's work) and return its path."""
    folder = Path(base_dir)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{exercise.id}{EXTENSIONS.get(exercise.lang, '.py')}"
    if not path.exists():
        path.write_text(exercise.starter, encoding="utf-8", newline="\n")
    return path


def check(exercise, path, python=None, timeout=8):
    """Run the learner's file for every test case. Returns (passed, results); results = list of dicts with
    ok, input, expected, got, error."""
    python = python or sys.executable
    flags = ["-u"] if exercise.lang == "python" else []
    if exercise.lang == "java":
        timeout = max(timeout, 30)             # java compiles the file first (needs a JDK, version 11 or newer)
    results = []
    for stdin, expected in exercise.cases:
        item = {"ok": False, "input": stdin, "expected": expected, "got": "", "error": ""}
        try:
            run = subprocess.run([python, *flags, str(path)], input=stdin.encode("utf-8"), capture_output=True,
                                 timeout=timeout, cwd=str(Path(path).resolve().parent),     # files a lesson writes land next to the exercise
                                 creationflags=0x08000000 if sys.platform == "win32" else 0)
            out, err = run.stdout.decode("utf-8", "replace"), run.stderr.decode("utf-8", "replace")   # bytes: no \r\n on Windows
            item["got"] = out
            item["error"] = err.strip()
            item["ok"] = run.returncode == 0 and normalize(out) == normalize(expected)
        except subprocess.TimeoutExpired:
            item["error"] = "timeout"
        except OSError as e:
            item["error"] = str(e)
        results.append(item)
    return all(r["ok"] for r in results), results

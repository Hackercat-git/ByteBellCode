"""Offline docs: F1 on a word shows what it is. Python comes from the running interpreter (pydoc), other languages from a small
built-in docset below. Nothing is downloaded. Add your own entries in <app data>/docs/<language>.json ({"word": "text"})."""
import builtins
import inspect
import json
import keyword
import os
import re
from pathlib import Path

MAX_LINES = 30

BUILTIN = {
    "javascript": {
        "const": "const x = 1;  Declares a name that cannot be assigned again. The value itself can still change (objects, arrays).",
        "let": "let x = 1;  Declares a variable that lives inside the nearest { } block.",
        "var": "var x = 1;  Old-style variable that lives in the whole function. Prefer let or const.",
        "function": "function name(a, b) { return a + b; }  Declares a function.",
        "=>": "(a, b) => a + b  Arrow function: a short way to write a function.",
        "async": "async function f() { await g(); }  A function that can wait for promises with await.",
        "await": "await promise  Waits (inside an async function) until the promise has a result.",
        "console.log": "console.log(a, b)  Prints values to the console.",
        "map": "array.map(f)  A new array with f applied to every item.",
        "filter": "array.filter(f)  A new array with the items for which f returns true.",
        "reduce": "array.reduce((acc, x) => ..., start)  Combines all items into one value.",
        "forEach": "array.forEach(f)  Calls f for every item. Returns nothing.",
        "JSON.parse": "JSON.parse(text)  Turns JSON text into a value. Throws on invalid JSON.",
        "JSON.stringify": "JSON.stringify(value)  Turns a value into JSON text.",
        "require": "const fs = require('fs');  Loads a Node module (CommonJS).",
        "import": "import x from 'mod';  Loads a module (ES modules).",
    },
    "c": {
        "printf": 'printf("%d\\n", n);  Prints formatted text. %d int, %s string, %c char, %f double, %x hex, %p pointer. #include <stdio.h>',
        "scanf": 'scanf("%d", &n);  Reads formatted input. Needs the address (&) of the variable. Check the return value.',
        "malloc": "void *p = malloc(size);  Reserves size bytes on the heap. Returns NULL when it fails. Free it with free(p).",
        "free": "free(p);  Gives memory from malloc back. Freeing twice or using it afterwards is a bug (use after free).",
        "strcpy": "strcpy(dst, src);  Copies a string including the \\0. No size check: a classic buffer overflow. Use strncpy or snprintf.",
        "gets": "gets(buf);  Never use: it cannot know the size of buf. Removed from C11. Use fgets(buf, size, stdin).",
        "sizeof": "sizeof(x)  The size of a type or variable in bytes.",
        "struct": "struct point { int x, y; };  Groups variables under one name.",
        "pointer": "int *p = &x;  p holds the address of x. *p is the value at that address.",
        "NULL": "NULL  A pointer that points to nothing. Check for it before using *p.",
        "include": "#include <stdio.h>  Pastes the contents of a header file here.",
        "main": "int main(void) { ... return 0; }  Where the program starts. The return value is the exit code.",
    },
    "bash": {
        "if": 'if [ "$a" = "$b" ]; then ...; fi  Runs commands when the test succeeds. Spaces inside [ ] matter.',
        "for": 'for f in *.txt; do echo "$f"; done  Repeats for every item.',
        "while": "while read line; do ...; done < file  Repeats while the command succeeds.",
        "echo": 'echo "text"  Prints text.',
        "grep": "grep pattern file  Prints the lines that match. -i ignore case, -r search folders, -n line numbers.",
        "cat": "cat file  Prints a file.",
        "chmod": "chmod +x file  Makes a file executable.",
        "export": "export NAME=value  Makes a variable visible to programs you start.",
        "$?": "$?  Exit code of the last command (0 means it worked).",
        "$1": "$1  The first argument of the script. $@ is all of them, $# is the count.",
        "set": "set -euo pipefail  Stop at errors, unset variables and failed pipes. Makes scripts safer.",
        "|": "a | b  Sends the output of a into b.",
    },
    "java": {
        "class": "public class Name { ... }  A class: the blueprint of objects. The file must be Name.java.",
        "static": "static  Belongs to the class, not to one object. main is static.",
        "public": "public  Visible everywhere. private: only in this class.",
        "void": "void  The method returns nothing.",
        "System.out.println": "System.out.println(x);  Prints x and a newline.",
        "String": "String s = \"text\";  Text. Compare with s.equals(t), not ==.",
        "ArrayList": "ArrayList<Integer> list = new ArrayList<>();  A list that grows. list.add(x), list.get(i), list.size().",
        "main": "public static void main(String[] args)  Where the program starts.",
    },
    "python": {},
}
ALIASES = {"js": "javascript", "typescript": "javascript", "jsx": "javascript", "tsx": "javascript", "cpp": "c", "shell": "bash",
           "sh": "bash"}


def user_docs(language):
    folder = os.environ.get("BYTEBELLCODE_SETTINGS_DIR")
    if folder:
        base = Path(folder)
    else:
        from PyQt6.QtCore import QStandardPaths
        base = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation) or Path.home() / ".bytebellcode")
    try:
        data = json.loads((base / "docs" / f"{language}.json").read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def python_doc(word):
    """Docs for a Python keyword, built-in or module attribute like 'os.path.join'. None if unknown."""
    if keyword.iskeyword(word):
        try:
            import pydoc
            text = pydoc.help.keywords.get(word, "")
            return f"{word}  (Python keyword; see the Python language reference: {text.split()[0] if text else word})"
        except Exception:
            return f"{word}  (Python keyword)"
    obj = getattr(builtins, word, None)
    if obj is None and re.fullmatch(r"[A-Za-z_][\w.]*", word) and "." in word:
        import importlib
        parts = word.split(".")
        for i in range(len(parts) - 1, 0, -1):
            try:
                obj = importlib.import_module(".".join(parts[:i]))
            except Exception:
                continue
            try:
                for p in parts[i:]:
                    obj = getattr(obj, p)
            except AttributeError:
                obj = None
            break
    if obj is None:
        return None
    try:
        sig = str(inspect.signature(obj))
    except (TypeError, ValueError):
        sig = ""
    text = inspect.getdoc(obj) or ""
    return (f"{word}{sig}\n\n" + "\n".join(text.split("\n")[:MAX_LINES])).strip()


def lookup(word, language):
    """(title, text) for a word in a language, or None. Your own docs win over the built-in ones."""
    word = (word or "").strip()
    language = ALIASES.get(language, language)
    if not word:
        return None
    mine = user_docs(language)
    if word in mine:
        return word, str(mine[word])
    if language == "python":
        text = python_doc(word)
        if text is None and "." in word:
            text = python_doc(word.rsplit(".", 1)[-1])
        return (word, text) if text else None
    table = BUILTIN.get(language, {})
    if word in table:
        return word, table[word]
    tail = word.rsplit(".", 1)[-1]
    if tail in table:
        return tail, table[tail]
    return None


def word_at(text, column):
    """The word (letters, digits, _ and dots) around a column in a line; '' if none."""
    if not text:
        return ""
    column = max(0, min(column, len(text)))
    i = column
    while i > 0 and (text[i - 1].isalnum() or text[i - 1] in "_."):
        i -= 1
    j = column
    while j < len(text) and (text[j].isalnum() or text[j] == "_" or (text[j] == "." and j + 1 < len(text) and text[j + 1].isalnum())):
        j += 1
    return text[i:j].strip(".")

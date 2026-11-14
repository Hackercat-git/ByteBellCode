"""Syntax highlighting with plain regular expressions: no extra dependencies, good enough for v0.1."""
import re
from pathlib import Path

from PyQt6.QtGui import QColor, QFont, QSyntaxHighlighter, QTextCharFormat

from . import theme

_PY_KW = ["False", "None", "True", "and", "as", "assert", "async", "await", "break", "class", "continue", "def", "del", "elif", "else", "except", "finally", "for", "from", "global", "if", "import", "in", "is", "lambda", "nonlocal", "not", "or", "pass", "raise", "return", "try", "while", "with", "yield", "self", "print"]
_JS_KW = ["async", "await", "break", "case", "catch", "class", "const", "continue", "debugger", "default", "delete", "do", "else", "export", "extends", "false", "finally", "for", "function", "if", "import", "in", "instanceof", "let", "new", "null", "of", "return", "static", "super", "switch", "this", "throw", "true", "try", "typeof", "undefined", "var", "void", "while", "with", "yield", "console"]
_JAVA_KW = ["abstract", "assert", "boolean", "break", "byte", "case", "catch", "char", "class", "const", "continue", "default", "do", "double", "else", "enum", "extends", "final", "finally", "float", "for", "if", "implements", "import", "instanceof", "int", "interface", "long", "new", "null", "package", "private", "protected", "public", "return", "short", "static", "super", "switch", "this", "throw", "throws", "true", "false", "try", "void", "while", "String", "System"]
_C_KW = ["auto", "break", "case", "char", "const", "continue", "default", "do", "double", "else", "enum", "extern", "float", "for", "goto", "if", "inline", "int", "long", "register", "return", "short", "signed", "sizeof", "static", "struct", "switch", "typedef", "union", "unsigned", "void", "volatile", "while", "class", "namespace", "new", "delete", "template", "using", "public", "private", "protected", "bool", "true", "false", "nullptr", "include", "define", "printf", "scanf"]
_SH_KW = ["if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done", "case", "esac", "in", "function", "select", "return", "exit", "export", "local", "echo", "read", "cd", "set", "unset", "source", "true", "false"]

_STR = [r'"(?:\\.|[^"\\])*"', r"'(?:\\.|[^'\\])*'"]
_NUM = r"\b(?:0[xX][0-9a-fA-F]+|\d+\.?\d*(?:[eE][+-]?\d+)?)\b"


def _kw(words):
    return r"\b(?:" + "|".join(words) + r")\b"


LANGUAGES = {
    "python": {"ext": [".py", ".pyw"], "keywords": _PY_KW, "line": r"#[^\n]*", "strings": _STR,
               "blocks": [('"""', '"""'), ("'''", "'''")],
               "extra": [(r"\b(?:def|class)\s+(\w+)", "function", 1), (r"^\s*@[\w.]+", "decorator", 0)]},
    "javascript": {"ext": [".js", ".mjs", ".ts", ".jsx", ".tsx"], "keywords": _JS_KW, "line": r"//[^\n]*",
                   "strings": _STR + [r"`(?:\\.|[^`\\])*`"], "blocks": [("/*", "*/")],
                   "extra": [(r"\bfunction\s+(\w+)", "function", 1)]},
    "java": {"ext": [".java"], "keywords": _JAVA_KW, "line": r"//[^\n]*", "strings": _STR, "blocks": [("/*", "*/")],
             "extra": [(r"^\s*@\w+", "decorator", 0)]},
    "c": {"ext": [".c", ".h", ".cpp", ".cc", ".hpp", ".cs"], "keywords": _C_KW, "line": r"//[^\n]*", "strings": _STR,
          "blocks": [("/*", "*/")], "extra": [(r"^\s*#\s*\w+", "decorator", 0)]},
    "bash": {"ext": [".sh", ".bash"], "keywords": _SH_KW, "line": r"#[^\n]*", "strings": _STR, "blocks": [],
             "extra": [(r"\$\{?\w+\}?", "function", 0)]},
    "json": {"ext": [".json"], "keywords": ["true", "false", "null"], "line": None, "strings": _STR[:1], "blocks": [],
             "extra": []},
}

_BY_EXT = {ext: name for name, spec in LANGUAGES.items() for ext in spec["ext"]}


def language_for(path):
    """Language name for a file path, or None for plain text."""
    if not path:
        return None
    p = Path(str(path))
    if p.name in ("Makefile", "Dockerfile"):
        return None
    return _BY_EXT.get(p.suffix.lower())


def _fmt(name):
    f = QTextCharFormat()
    f.setForeground(QColor(theme.SYNTAX[name]))
    if name == "keyword":
        f.setFontWeight(QFont.Weight.DemiBold)
    if name == "comment":
        f.setFontItalic(True)
    return f


class Highlighter(QSyntaxHighlighter):
    def __init__(self, document, language=None):
        super().__init__(document)
        self.formats = {n: _fmt(n) for n in theme.SYNTAX}
        self.language = None
        self.rules = []
        self.blocks = []
        self.set_language(language)

    def refresh_colors(self):
        """Pick up a new theme (dark/light) and repaint."""
        self.formats = {n: _fmt(n) for n in theme.SYNTAX}
        self.rehighlight()

    def set_language(self, language):
        self.language = language if language in LANGUAGES else None
        self.rules, self.blocks = [], []
        spec = LANGUAGES.get(self.language)
        if spec:
            self.blocks = spec["blocks"]
            self.rules.append((re.compile(_kw(spec["keywords"])), "keyword", 0))
            self.rules.append((re.compile(_NUM), "number", 0))
            for pattern, name, group in spec["extra"]:
                self.rules.append((re.compile(pattern, re.M), name, group))
            for s in spec["strings"]:
                self.rules.append((re.compile(s), "string", 0))
            if spec["line"]:
                self.rules.append((re.compile(spec["line"]), "comment", 0))
        self.rehighlight()

    def highlightBlock(self, text):
        if not self.language:
            self.setCurrentBlockState(0)
            return
        for rx, name, group in self.rules:
            for m in rx.finditer(text):
                start, end = m.start(group), m.end(group)
                if end > start:
                    self.setFormat(start, end - start, self.formats[name])
        self._multiline(text)

    def _multiline(self, text):
        fmt = self.formats["string"] if self.language == "python" else self.formats["comment"]
        prev = self.previousBlockState()
        cur = prev - 1 if prev > 0 else None
        pos = 0
        while pos <= len(text):
            if cur is None:
                best = None
                for i, (start, _end) in enumerate(self.blocks):
                    j = text.find(start, pos)
                    if j != -1 and (best is None or j < best[0]):
                        best = (j, i)
                if best is None:
                    break
                seg_start, cur = best
                search = seg_start + len(self.blocks[cur][0])
            else:
                seg_start, search = pos, pos
            end_token = self.blocks[cur][1]
            k = text.find(end_token, search)
            if k == -1:
                self.setFormat(seg_start, len(text) - seg_start, fmt)
                self.setCurrentBlockState(cur + 1)
                return
            end = k + len(end_token)
            self.setFormat(seg_start, end - seg_start, fmt)
            pos, cur = end, None
        self.setCurrentBlockState(0)

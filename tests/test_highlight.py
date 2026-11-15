from PyQt6.QtGui import QTextDocument

from bytebellcode.highlight import Highlighter, language_for


def spans(doc, block_no):
    """(start, length, colour) of the formatted ranges in one block."""
    block = doc.findBlockByNumber(block_no)
    return [(r.start, r.length, r.format.foreground().color().name()) for r in block.layout().formats()]


def colour_at(doc, block_no, pos):
    for start, length, colour in spans(doc, block_no):
        if start <= pos < start + length:
            return colour
    return None


def test_language_for():
    assert language_for("a/b/x.py") == "python"
    assert language_for("X.JS") == "javascript"
    assert language_for("main.c") == "c"
    assert language_for("notes.txt") is None
    assert language_for(None) is None


def test_python_keyword_string_comment(qapp):
    doc = QTextDocument()
    hl = Highlighter(doc, "python")
    doc.setPlainText('def go():\n    x = "hi"  # note\n')
    hl.rehighlight()   # Qt applies highlighting lazily; force it
    assert colour_at(doc, 0, 0) == "#00e5ff"      # def = keyword
    assert colour_at(doc, 0, 5) == "#82aaff"      # go = function name
    assert colour_at(doc, 1, 9) == "#a5d6a7"      # inside the string
    assert colour_at(doc, 1, 16) == "#6b7b84"     # comment
    del hl


def test_python_triple_quote_spans_lines(qapp):
    doc = QTextDocument()
    hl = Highlighter(doc, "python")
    doc.setPlainText('x = """a\nb\nc"""\ny = 1\n')
    hl.rehighlight()   # Qt applies highlighting lazily; force it
    assert colour_at(doc, 1, 0) == "#a5d6a7"
    assert colour_at(doc, 2, 1) == "#a5d6a7"
    assert colour_at(doc, 3, 0) is None            # back to normal after the closing quotes
    del hl


def test_c_block_comment(qapp):
    doc = QTextDocument()
    hl = Highlighter(doc, "c")
    doc.setPlainText("/* one\ntwo */ int x;\n")
    hl.rehighlight()   # Qt applies highlighting lazily; force it
    assert colour_at(doc, 0, 3) == "#6b7b84"
    assert colour_at(doc, 1, 1) == "#6b7b84"
    assert colour_at(doc, 1, 7) == "#00e5ff"       # int after the comment
    del hl


def test_plain_text_has_no_colours(qapp):
    doc = QTextDocument()
    hl = Highlighter(doc, None)
    doc.setPlainText("def if while\n")
    hl.rehighlight()   # Qt applies highlighting lazily; force it
    assert spans(doc, 0) == []
    del hl


def test_more_languages_have_highlighting():
    for name, lang in (("a.go", "go"), ("a.rs", "rust"), ("a.php", "php"), ("a.rb", "ruby"), ("a.lua", "lua"),
                       ("a.pl", "perl"), ("a.R", "r"), ("a.jl", "julia"), ("a.sql", "sql"), ("a.ps1", "powershell"),
                       ("a.bat", "batch")):
        assert language_for(name) == lang

from bytebellcode.explain import explain

NAME_ERROR = '''Traceback (most recent call last):
  File "/home/a/fix_me.py", line 3, in <module>
    print("Total is", totl)
NameError: name 'totl' is not defined
'''


def test_name_error_has_line_and_name():
    r = explain("python", NAME_ERROR)
    assert r.title == "NameError" and r.line == 3
    assert "'totl'" in r.text


def test_dutch():
    r = explain("python", NAME_ERROR, dutch=True)
    assert "kent de naam 'totl' niet" in r.text


def test_syntax_error_missing_colon():
    text = '  File "a.py", line 2\n    if x == 1\n             ^\nSyntaxError: expected \':\'\n'
    r = explain("python", text)
    assert r.line == 2 and "colon" in r.text


def test_zero_division_and_index():
    assert "zero" in explain("python", 'Traceback (most recent call last):\n  File "a.py", line 1, in <module>\nZeroDivisionError: division by zero').text
    assert "start at 0" in explain("python", 'Traceback (most recent call last):\n  File "a.py", line 4, in <module>\nIndexError: list index out of range').text


def test_module_not_found_gives_pip_hint():
    r = explain("python", 'Traceback (most recent call last):\n  File "a.py", line 1, in <module>\nModuleNotFoundError: No module named \'requests\'')
    assert "pip install requests" in r.text


def test_unknown_error_gets_generic_text():
    r = explain("python", 'Traceback (most recent call last):\n  File "a.py", line 9, in <module>\nOverflowError: nope')
    assert r.line == 9 and "OverflowError" in r.text


def test_plain_output_is_not_an_error():
    assert explain("python", "Hello world\n") is None
    assert explain("python", "") is None
    assert explain("bash", "anything") is None


def test_javascript():
    text = "/home/a/x.js:3\nconsole.log(foo);\n        ^\n\nReferenceError: foo is not defined\n    at Object.<anonymous>"
    r = explain("javascript", text)
    assert r.line == 3 and "'foo'" in r.text


def test_c_compiler():
    r = explain("c", "hello.c: In function 'main':\nhello.c:5:20: error: expected ';' before 'return'\n")
    assert r.line == 5 and "semicolon" in r.text
    r = explain("c", "hello.c:4:5: error: 'x' undeclared (first use in this function)\n")
    assert "'x'" in r.text

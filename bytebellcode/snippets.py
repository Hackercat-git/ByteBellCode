"""Snippets: type a short word and press Tab to get a ready-made block. $0 marks where the cursor ends up."""

SNIPPETS = {
    "python": {
        "def": "def $0():\n    pass",
        "class": "class $0:\n    def __init__(self):\n        pass",
        "for": "for i in range($0):\n    pass",
        "forin": "for item in $0:\n    pass",
        "if": "if $0:\n    pass",
        "ifelse": "if $0:\n    pass\nelse:\n    pass",
        "try": "try:\n    $0\nexcept Exception as error:\n    print(error)",
        "main": 'def main():\n    $0\n\n\nif __name__ == "__main__":\n    main()',
        "with": 'with open("$0") as f:\n    data = f.read()',
        "inp": 'name = input("$0")',
        'pwnstart': "from pwn import *\n\ncontext.binary = elf = ELF('./$0')\ncontext.log_level = 'info'\n\nio = process(elf.path)          # remote: io = remote('host', 1337)\n\nio.interactive()",
        'rsasolve': 'n = $0\ne = 65537\nc = 0\n# small e and a short message: the e-th root of c can be the message\nm = round(c ** (1 / e)) if e < 10 else None\nprint(m)',
        'xorbrute': 'data = bytes.fromhex("$0")\nfor key in range(256):\n    text = bytes(b ^ key for b in data)\n    if b"flag{" in text or all(32 <= c < 127 for c in text):\n        print(hex(key), text)',
        'sockcli': 'import socket\n\nwith socket.create_connection(("$0", 1337)) as s:\n    print(s.recv(4096).decode(errors="replace"))\n    s.sendall(b"hello\\n")\n    print(s.recv(4096).decode(errors="replace"))',
        'cyclic': 'from pwn import *\n\npayload = cyclic(200)\n# after the crash: cyclic_find(0x$0) gives the offset to the return address',
    },
    "javascript": {
        "fn": "function $0() {\n}",
        "for": "for (let i = 0; i < $0; i++) {\n}",
        "forof": "for (const item of $0) {\n}",
        "if": "if ($0) {\n}",
        "try": "try {\n  $0\n} catch (error) {\n  console.error(error);\n}",
        "log": "console.log($0);",
        "arrow": "const $0 = () => {\n};",
    },
    "java": {
        "main": "public class Main {\n    public static void main(String[] args) {\n        $0\n    }\n}",
        "for": "for (int i = 0; i < $0; i++) {\n}",
        "if": "if ($0) {\n}",
        "sout": "System.out.println($0);",
        "try": "try {\n    $0\n} catch (Exception e) {\n    e.printStackTrace();\n}",
    },
    "c": {
        "main": "#include <stdio.h>\n\nint main(void) {\n    $0\n    return 0;\n}",
        "for": "for (int i = 0; i < $0; i++) {\n}",
        "if": "if ($0) {\n}",
        "while": "while ($0) {\n}",
        "pf": 'printf("$0\\n");',
    },
    "go": {
        "main": 'package main\n\nimport "fmt"\n\nfunc main() {\n\t$0\n}',
        "for": "for i := 0; i < $0; i++ {\n}",
        "if": "if $0 {\n}",
        "iferr": "if err != nil {\n\t$0\n}",
        "pl": "fmt.Println($0)",
    },
    "rust": {
        "main": "fn main() {\n    $0\n}",
        "for": "for i in 0..$0 {\n}",
        "if": "if $0 {\n}",
        "pl": 'println!("$0");',
    },
    "php": {
        "php": "<?php\n\n$0",
        "for": "for ($i = 0; $i < $0; $i++) {\n}",
        "fe": "foreach ($0 as $item) {\n}",
        "if": "if ($0) {\n}",
    },
    "ruby": {
        "def": "def $0\nend",
        "each": "$0.each do |item|\nend",
        "if": "if $0\nend",
        "class": "class $0\n  def initialize\n  end\nend",
    },
    "bash": {
        "if": 'if [ $0 ]; then\n  :\nfi',
        "for": "for i in $0; do\n  :\ndone",
        "while": "while $0; do\n  :\ndone",
        "shebang": "#!/usr/bin/env bash\nset -euo pipefail\n$0",
    },
    "lua": {"for": "for i = 1, $0 do\nend", "fn": "function $0()\nend", "if": "if $0 then\nend"},
    "sql": {"sel": "SELECT $0 FROM table_name;", "ins": "INSERT INTO $0 (column) VALUES (value);",
            "upd": "UPDATE $0 SET column = value WHERE condition;"},
}


def names(language):
    return sorted(SNIPPETS.get(language, {}))


def expand(language, word):
    """(text, cursor offset from the start of the text) for a snippet word, or None."""
    body = SNIPPETS.get(language, {}).get(word)
    if body is None:
        return None
    offset = body.find("$0")
    if offset < 0:
        return body, len(body)
    return body.replace("$0", "", 1), offset

"""Project templates (File > New project...): a folder with a few starter files that run straight away.
Pure logic, no Qt: the dialog is in templates_ui.py."""
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Template:
    id: str
    title: str
    title_nl: str
    text: str
    text_nl: str
    files: dict = field(default_factory=dict)        # relative path -> content ("@NAME@" is replaced by the project name)
    main: str = ""                                   # the file to open after creating the project


GITIGNORE = ".env\n*.key\n*credentials*.json\n__pycache__/\n.venv/\nnode_modules/\n*.o\n"

TEMPLATES = [
    Template("python-cli", "Python program", "Python-programma",
             "A small program that asks for your name and says hello. Start here.",
             "Een klein programma dat naar je naam vraagt en hallo zegt. Begin hier.",
             {"main.py": 'def main():\n    name = input("What is your name? ")\n    print(f"Hello, {name}!")\n\n\nif __name__ == "__main__":\n    main()\n',
              "README.md": "# @NAME@\n\nRun `main.py` (F5).\n", ".gitignore": GITIGNORE}, "main.py"),
    Template("python-game", "Guess the number (game)", "Raad het getal (spel)",
             "A text game: the computer picks a number, you guess it. Good for learning loops and if.",
             "Een tekstspel: de computer kiest een getal en jij raadt het. Goed om lussen en if te leren.",
             {"game.py": 'import random\n\nsecret = random.randint(1, 100)\ntries = 0\nprint("I am thinking of a number from 1 to 100.")\nwhile True:\n    guess = int(input("Your guess: "))\n    tries += 1\n    if guess < secret:\n        print("Higher!")\n    elif guess > secret:\n        print("Lower!")\n    else:\n        print(f"Correct! You needed {tries} tries.")\n        break\n',
              "README.md": "# @NAME@\n\nRun `game.py`. Ideas: limit the tries, play again, a harder range.\n", ".gitignore": GITIGNORE}, "game.py"),
    Template("python-web", "Python web page", "Python-webpagina",
             "A tiny web server (only standard Python) that shows a page at http://localhost:8000.",
             "Een kleine webserver (alleen standaard Python) die een pagina toont op http://localhost:8000.",
             {"server.py": 'from http.server import BaseHTTPRequestHandler, HTTPServer\n\n\nclass Handler(BaseHTTPRequestHandler):\n    def do_GET(self):\n        body = "<h1>Hello from @NAME@</h1>".encode()\n        self.send_response(200)\n        self.send_header("Content-Type", "text/html; charset=utf-8")\n        self.end_headers()\n        self.wfile.write(body)\n\n\nprint("Open http://localhost:8000 (stop with Shift+F5)")\nHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()\n',
              "README.md": "# @NAME@\n\nRun `server.py`, then open http://localhost:8000.\n", ".gitignore": GITIGNORE}, "server.py"),
    Template("web-page", "Web page (HTML, CSS, JavaScript)", "Webpagina (HTML, CSS, JavaScript)",
             "A page with a style sheet and a script. Open index.html in your browser.",
             "Een pagina met stijlblad en script. Open index.html in je browser.",
             {"index.html": '<!doctype html>\n<html lang="en">\n<head>\n  <meta charset="utf-8">\n  <title>@NAME@</title>\n  <link rel="stylesheet" href="style.css">\n</head>\n<body>\n  <h1>@NAME@</h1>\n  <button id="go">Click me</button>\n  <p id="out"></p>\n  <script src="script.js"></script>\n</body>\n</html>\n',
              "style.css": "body { font-family: sans-serif; margin: 2rem; }\nbutton { padding: .5rem 1rem; }\n",
              "script.js": 'document.getElementById("go").addEventListener("click", () => {\n  document.getElementById("out").textContent = "Hello!";\n});\n',
              ".gitignore": GITIGNORE}, "index.html"),
    Template("node-script", "JavaScript (Node) program", "JavaScript-programma (Node)",
             "A Node.js script with a package.json.", "Een Node.js-script met een package.json.",
             {"index.js": 'const name = process.argv[2] || "world";\nconsole.log(`Hello, $@NAME@!`);\n',
              "package.json": '{\n  "name": "@NAME@",\n  "version": "0.1.0",\n  "main": "index.js",\n  "scripts": { "start": "node index.js", "test": "echo no tests yet" }\n}\n',
              ".gitignore": GITIGNORE}, "index.js"),
    Template("c-program", "C program", "C-programma", "A C file with main(). Needs gcc.", "Een C-bestand met main(). Heeft gcc nodig.",
             {"main.c": '#include <stdio.h>\n\nint main(void) {\n    printf("Hello from @NAME@\\n");\n    return 0;\n}\n', ".gitignore": GITIGNORE}, "main.c"),
    Template("java-program", "Java program", "Java-programma", "A Java class with main(). Needs a JDK.", "Een Java-klasse met main(). Heeft een JDK nodig.",
             {"Main.java": 'public class Main {\n    public static void main(String[] args) {\n        System.out.println("Hello from @NAME@");\n    }\n}\n', ".gitignore": GITIGNORE}, "Main.java"),
    Template("bash-script", "Bash script", "Bash-script", "A shell script that stops on errors.", "Een shell-script dat stopt bij fouten.",
             {"run.sh": '#!/usr/bin/env bash\nset -euo pipefail\n\necho "Hello from @NAME@"\n', ".gitignore": GITIGNORE}, "run.sh"),
    Template("ctf-pwn", "CTF: binary (pwntools)", "CTF: binary (pwntools)",
             "A solve script for a binary challenge. Needs: pip install pwntools.",
             "Een oplos-script voor een binary-opdracht. Heeft nodig: pip install pwntools.",
             {"solve.py": 'from pwn import *\n\ncontext.binary = elf = ELF("./challenge", checksec=False)   # put the challenge file next to this script\ncontext.log_level = "info"\n\n\ndef start():\n    if args.REMOTE:\n        return remote("host", 1337)                     # python solve.py REMOTE\n    return process(elf.path)\n\n\nio = start()\n# offset = cyclic_find(0x6161616c)                  # find the offset after a crash\n# payload = flat(b"A" * offset, elf.symbols["win"])\n# io.sendlineafter(b"> ", payload)\nio.interactive()\n',
              "NOTES.md": "# @NAME@\n\n- Category: pwn\n- Flag: \n\n## Notes\n", ".gitignore": GITIGNORE}, "solve.py"),
    Template("ctf-crypto", "CTF: crypto / decoding", "CTF: crypto / decoderen",
             "A script to try common decodings on a text. Tools > Security tools has more.",
             "Een script om veelvoorkomende decoderingen te proberen. Tools > Beveiligingstools heeft meer.",
             {"decode.py": 'import base64\nimport binascii\nimport codecs\n\ntext = "SGVsbG8gd29ybGQ="\n\ntries = {\n    "base64": lambda s: base64.b64decode(s),\n    "hex": lambda s: binascii.unhexlify(s),\n    "rot13": lambda s: codecs.decode(s, "rot13").encode(),\n}\nfor name, fn in tries.items():\n    try:\n        print(name, "->", fn(text))\n    except Exception as error:\n        print(name, "failed:", error)\n',
              "NOTES.md": "# @NAME@\n\n- Category: crypto\n- Flag: \n\n## Notes\n", ".gitignore": GITIGNORE}, "decode.py"),
]

BY_ID = {t.id: t for t in TEMPLATES}


def safe_name(name):
    """A folder name made of the words the user typed (no slashes, no dots at the start)."""
    cleaned = "".join(c if c.isalnum() or c in " -_" else "-" for c in name.strip()).strip(" -.")
    return cleaned.replace(" ", "-")


def create(template, parent, name):
    """Create parent/name with the template's files. Returns the path of the file to open.
    Refuses an existing folder that already has files in it (nothing is ever overwritten)."""
    folder_name = safe_name(name)
    if not folder_name:
        raise ValueError("empty name")
    folder = Path(parent) / folder_name
    if folder.exists() and any(folder.iterdir()):
        raise FileExistsError(str(folder))
    folder.mkdir(parents=True, exist_ok=True)
    for rel, content in template.files.items():
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content.replace("@NAME@", folder_name), encoding="utf-8", newline="\n")
    return folder / (template.main or next(iter(template.files)))

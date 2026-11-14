# ByteBell Code

A simple, friendly code editor made with Qt (PyQt6). Built for people who are learning to program, and fast enough
for everyday work. Everything runs on your own computer: no account, no server, no telemetry.

Part of ByteBellSoftware. It ships with [ByteBellOS](https://github.com/Hackercat-git/ByteBellOS) and runs on Linux and Windows.

## What it does (v0.2)
- Tabs (restored next time), file tree, line numbers, auto-indent, auto-close brackets and quotes, find/replace, go to line, text size, syntax colours (Python, JavaScript, Java, C/C++, Bash, JSON)
- **Run button (F5)** for Python, JavaScript (Node), Bash, Java, C, C++ and Go; type answers to `input()` in the box under the output
- **Learn mode**: when a program fails, an explanation in plain words (English or Dutch), the line is marked in red.
  Works offline, no AI needed. Covers common Python, JavaScript and C errors.
- Optional local AI (Ollama), off by default: the "Ask AI" button explains the error in more detail. Nothing leaves the computer.
- Dark ByteBell theme, accent follows ByteBellOS branding

## Run it
```bash
pip install PyQt6
python -m bytebellcode            # or: python -m bytebellcode some_file.py
```
Examples are in the Help menu (`hello.py`, `fix_me.py` with a mistake on purpose, and more).

## Windows
Build the Windows version (exe, portable zip, and an installer when Inno Setup is installed):
```powershell
packaging\windowsuild.ps1
```
Result in `dist\`: `ByteBellCode\ByteBellCode.exe`, `ByteBellCode-<version>-windows-portable.zip`, `ByteBellCode-Setup-<version>.exe`.
The GitHub workflow `windows.yml` does the same and smoke-tests the exe. To run files you need the language tools
(Python, Node.js, a JDK, MinGW...); when one is missing, ByteBell Code shows the `winget install ...` command.
The exe is not code-signed yet, so Windows SmartScreen may warn ("More info", "Run anyway").

Flags for scripts and tests: `--version`, `--run` (run the opened file at start), `--screenshot out.png` (save a picture and quit).

## Tests
```bash
pip install PyQt6 pytest
QT_QPA_PLATFORM=offscreen python -m pytest -q tests
```

## Roadmap
See [docs/roadmap.md](docs/roadmap.md). Order: A) beginner Learn mode (this version), B) developer features
(git panel, language server, search in files), C) security/CTF tools. macOS later.

## Licence
GPL-3.0-or-later.

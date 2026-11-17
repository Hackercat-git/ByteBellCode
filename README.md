# ByteBell Code

A simple, friendly code editor made with Qt (PyQt6). Built for people who are learning to program, and fast enough
for everyday work. Everything runs on your own computer: no account, no server, no telemetry.

Part of ByteBellSoftware. It ships with [ByteBellOS](https://github.com/Hackercat-git/ByteBellOS) and runs on Linux, Windows and macOS.

## What it does (v0.9)
**Learning**
- **Run button (F5)** for 19 file types: Python, JavaScript, TypeScript, Bash, Java, C, C++, C#, Go, Rust, PHP, Ruby, Perl, Lua, R, Julia, Dart, Batch and PowerShell (a button installs a missing compiler on Windows); type answers to `input()` in the box under the output
- **Learn mode**: when a program fails, an explanation in plain words (English or Dutch), the line is marked red and the wrong name
  gets a wavy underline. Works offline, no AI needed. Covers common Python, JavaScript, C, Java and Bash errors.
- **Exercises** (Help menu): 10 small Python assignments with an automatic check
- **Lessons** (Help > Lessons): a course of twelve short steps (print, variables, input, if, loops, lists, functions, while, text, dictionaries, files, classes); a step opens when the one before is done. Learn mode names the lesson that helps with an error
- **Explain this line** (Ctrl+Shift+E, 0.9): what a line of code does in plain words, offline; Python, JavaScript, C, Bash and Java
- Optional local AI (Ollama), off by default: the "Ask AI" button explains the error in more detail. Nothing leaves the computer.

**Editing**
- Tabs (restored next time), line numbers, auto-indent, auto-close brackets and quotes, comment toggle (Ctrl+/), word completion (Ctrl+Space)
- Find/replace (Ctrl+F, Ctrl+H), go to line (Ctrl+G), search in all files (Ctrl+Shift+F), text size (Ctrl +/-/0)
- Changed lines are marked in the gutter; files changed by other programs are reloaded; file tree with new/rename/move to trash
- Syntax colours for 17 languages (Python, JavaScript, Java, C/C++, Go, Rust, PHP, Ruby, Lua, Perl, R, Julia, SQL, PowerShell, Batch, Bash, JSON); dark and light theme
- Like the big IDEs: command palette (Ctrl+Shift+P), go to file (Ctrl+P), outline panel, snippets (type `for`, press Tab), format file (Ctrl+Alt+L), duplicate/move/delete line, replace in all files, code folding, bracket matching, word wrap, run arguments, run tests (F7), install Python packages, open recent, format on save
- **New project** (File menu): a folder with working starter files: Python, a game, a web page, Node, C, Java, Bash, and CTF (pwntools, crypto)
- **Go to symbol in project** (Ctrl+T), **rename** (F2) and **quick fixes** (Ctrl+.) when a language server runs; **stage single changes** in the Git panel
- **Exercises** for Python, JavaScript, Bash and Java (Help > Exercises, with a Next exercise button); **themes**: dark, light, high contrast, warm dark (View > Theme)
- **CTF**: ELF info like checksec (Tools), a notes panel for challenges and flags (View > CTF), scan the Git history for secrets (Tools)
- **Plugins** (Tools > Plugins): a `.py` file with `register(api)` in the plugins folder adds menu items; no store, nothing is downloaded
- **Language server** (0.6): when pyright, pylsp, typescript-language-server, gopls, rust-analyzer or clangd is installed you get errors and warnings while you type (wavy underline, hover for the message), completion (Ctrl+Space), go to definition (F12) and info (Ctrl+I). Switch off in the View menu; without a server nothing changes
- **Several cursors**: Alt+click, Ctrl+Shift+D (next match), Ctrl+Alt+Up/Down; **split view** (Ctrl+\); **Choose Python** in the Run menu (a `.venv` in the project is used by itself)
- The gutter shows what changed since the last commit: orange = changed, green = new, red = lines removed
- **Debug any language** (Alt+F6, 0.8): talks to a debug adapter: debugpy (Python), lldb-dap or gdb (C, C++, Rust), js-debug (JavaScript); breakpoints, step, variables
- **Breakpoint conditions** (Shift+F9) and a **Watch** panel (0.9); very big files open in the background
- **Local history** (Edit menu, 0.8): every save keeps a copy (50 per file) you can look at and restore; **F1** shows offline documentation for the word under the cursor
- **Remote files over SSH** (File menu, 0.8): open, edit and save a file on a server; uses your ssh keys, no password is stored
- **Update check** (Help menu): on request, or every week when you turn it on; it only reads a version number
- **Debugger for Python** (F6): click the gutter or press F9 for a breakpoint, step over (F10), into (F11), out (Shift+F11), continue (F8), variables panel

**Developer and security tools**
- Git panel (status, diff, stage, commit; no push button on purpose), terminal, hex view
- **Hex editor** (edit bytes, search, go to offset), **disassembly** (objdump or radare2) and a **Decoder** panel with *Try everything* for layered CTF encodings (0.8)
- Tools menu: base64, hex, ROT13, Caesar, XOR, URL, binary, MD5/SHA
- Warns when a saved file or a commit looks like it holds a secret (`.env`, keys, tokens)

## Run it
```bash
pip install PyQt6
python -m bytebellcode            # or: python -m bytebellcode some_file.py
```
Examples are in the Help menu (`hello.py`, `fix_me.py` with a mistake on purpose, and more).

## Windows
Build the Windows version (exe, portable zip, and an installer when Inno Setup is installed):
```powershell
packaging\windows\build.ps1
```
Result in `dist\`: `ByteBellCode\ByteBellCode.exe`, `ByteBellCode-<version>-windows-portable.zip`, `ByteBellCode-Setup-<version>.exe`.
The GitHub workflow `windows.yml` does the same and smoke-tests the exe. To run files you need the language tools
(Python, Node.js, a JDK, MinGW...); when one is missing, ByteBell Code shows the `winget install ...` command.
The exe is not code-signed yet, so Windows SmartScreen may warn ("More info", "Run anyway").

## macOS
On a Mac (Python 3.10 or newer, `brew install python`):
```bash
packaging/macos/build.sh          # makes dist/"ByteBell Code.app" and dist/ByteBellCode-<version>-macos-<arch>.dmg
```
The GitHub workflow `macos.yml` builds it for Apple Silicon and Intel. The app has an ad-hoc signature, not an Apple developer one:
the first time, right-click the app and choose Open. To run files you need the tools (Xcode command line tools, `brew install node` ...).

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

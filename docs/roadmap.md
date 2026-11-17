# Roadmap

## A. Beginners (done in 0.3)
- [x] Editor, tabs, file tree, run button, input box
- [x] Learn mode with plain-language errors (Python, JavaScript, C, Java, Bash) in English and Dutch, "did you mean", wavy underline under the wrong name
- [x] Optional local AI explanation
- [x] 10 Python exercises with automatic check (Help, Exercises)
- [x] Find and replace bar (Ctrl+F / Ctrl+H), go to line (Ctrl+G)
- [x] Session restore (open tabs), text size (Ctrl +/-/0)
- [x] Light theme (View menu)
- [x] Bracket and quote auto-close, comment toggle (Ctrl+/), word completion (Ctrl+Space)
- [x] Changed lines marked in the gutter, files changed by other programs are reloaded
- [x] File tree: new file/folder, rename, move to trash (nothing is deleted for good)
- [x] Exercises for JavaScript and Bash (0.7)
- [x] Guided lessons with a "next lesson" button (Help > Lessons, 0.8)
- [x] Local history, offline docs on F1 (0.8)
- [x] Exercises for Java, Next exercise button (0.9)
- [x] Project templates (File > New project, 0.7)
- [x] Explain this line, offline (Ctrl+Shift+E, 0.9)
- [x] Format file (Ctrl+Alt+L): ruff/black, prettier, gofmt, rustfmt, clang-format when installed; JSON built in; otherwise whitespace tidy
- [ ] Format on save

## B. Developers
- [x] Git panel: status, diff, stage/unstage, commit (no push button on purpose)
- [x] Search in all files (Ctrl+Shift+F)
- [x] Embedded terminal (command runner, `cd` works; no full-screen programs)
- [x] Command palette (Ctrl+Shift+P), go to file (Ctrl+P), outline panel, snippets (type `for`, press Tab)
- [x] Debugger for Python (pdb): breakpoints in the gutter (F9), Debug (F6), step over/into/out, continue, variables panel
- [x] Replace in all files, duplicate/move/delete line (Ctrl+D, Alt+Up/Down, Ctrl+Shift+K)
- [x] Run: Python, JavaScript, TypeScript, Bash, Java, C, C++, C#, Go, Rust, PHP, Ruby, Perl, Lua, R, Julia, Dart, Batch, PowerShell
- [x] Language server (LSP, 0.6): errors and warnings while you type, completion, go to definition (F12), info (Ctrl+I); uses pyright, pylsp, typescript-language-server, gopls, rust-analyzer, clangd... when installed (tried with pylsp)
- [x] Debugger for other languages (debug adapter protocol, 0.8): Alt+F6; needs debugpy, lldb-dap/gdb or js-debug installed
- [x] Go to symbol in project (Ctrl+T), rename (F2), quick fixes (Ctrl+.), stage single changes (0.7)
- [x] Code folding (click the arrow in the gutter, or Ctrl+Shift+[), matching bracket highlight, word wrap (Alt+Z)
- [x] Run arguments per file, Run tests (F7: pytest, npm, cargo, go, maven, gradle), install a Python package from the Run menu, Open recent, format on save
- [x] Multi-cursor (Alt+click, Ctrl+Shift+D next match, Ctrl+Alt+Up/Down), split view (Ctrl+\)
- [x] Python environment picker (Run > Choose Python, project venvs are found by themselves)
- [x] Gutter shows changes since the last commit (orange changed, green new, red removed)
- [x] Plugins: Python files with register(api) in the plugins folder (0.7)
- [x] Themes: high contrast, warm dark (0.7)

## C. Security / CTF
- [x] Hex view, base64/hex/rot13/Caesar/XOR/URL/binary/hash helpers (Tools menu)
- [x] Warning when a saved file or a commit looks like it holds a secret (.env, keys, tokens)
- [x] Notes per challenge (CTF panel), ELF info (checksec-like), secrets in Git history (0.7)
- [x] Hex editor, disassembly, decoder panel with "Try everything" (0.8)
- [x] CTF snippets: pwnstart, rsasolve, xorbrute, sockcli, cyclic (0.9)
- [ ] PassPy link for secrets

## Quality
- [x] ruff in CI, tests on Linux and Windows, crash log (`crash.log` in the app data folder)
- [x] Debugger moved out of `app.py` (0.9)
- [ ] Type hints, split `app.py` further
- [x] File loading in the background for very large files (0.9)

## Windows
- [x] PyInstaller build, portable zip, Inno Setup installer script, workflow with smoke test (exe tested on Windows 11)
- [x] Finds a real Python (not the Store stub), Git Bash, `winget` hints
- [x] Installer built and tried end to end (0.7)
- [ ] Code signing: `packaging/windows/sign.ps1` is ready, needs a certificate (.pfx) from a certificate authority

## Later
- [x] Remote files over SSH, update check, .deb and .rpm packages (0.8; the packages are built and installed in Debian and Fedora containers)
- [x] macOS build (0.6): `packaging/macos/build.sh` makes a .app and .dmg (tried on an Apple Silicon Mac); CI workflow for Apple Silicon and Intel; ad-hoc signed, no Apple developer signature yet
- [ ] Rewrite hot paths in C++ only if Python becomes too slow (measure first)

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
- [ ] More exercises for JavaScript and Java, a "next exercise" button
- [ ] Step-by-step explanation of what a line does (offline)
- [ ] Format on save for Python/JSON

## B. Developers
- [x] Git panel: status, diff, stage/unstage, commit (no push button on purpose)
- [x] Search in all files (Ctrl+Shift+F)
- [x] Embedded terminal (command runner, `cd` works; no full-screen programs)
- [ ] Language server (LSP): go to definition, hover docs (word completion exists)
- [ ] Code folding, multi-cursor, split view
- [ ] Python extensions

## C. Security / CTF
- [x] Hex view, base64/hex/rot13/Caesar/XOR/URL/binary/hash helpers (Tools menu)
- [x] Warning when a saved file or a commit looks like it holds a secret (.env, keys, tokens)
- [ ] Notes per challenge, snippet library
- [ ] PassPy link for secrets

## Quality
- [x] ruff in CI, tests on Linux and Windows, crash log (`crash.log` in the app data folder)
- [ ] Type hints, split `app.py` further
- [ ] File loading in the background for very large files

## Windows
- [x] PyInstaller build, portable zip, Inno Setup installer script, workflow with smoke test (exe tested on Windows 11)
- [x] Finds a real Python (not the Store stub), Git Bash, `winget` hints
- [ ] Code signing, installer built and tried end to end (needs Inno Setup)

## Later
- [ ] macOS build
- [ ] Rewrite hot paths in C++ only if Python becomes too slow (measure first)

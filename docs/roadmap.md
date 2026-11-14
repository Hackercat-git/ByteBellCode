# Roadmap

## A. Beginners (v0.1, done)
- [x] Editor, tabs, file tree, run button, input box
- [x] Learn mode with plain-language errors (Python, JavaScript, C) in English and Dutch
- [x] Optional local AI explanation
- [ ] Example projects with exercises ("fix the bug", "make it print 10 numbers")
- [x] Find and replace bar (Ctrl+F / Ctrl+H), go to line (Ctrl+G)
- [x] Session restore (open tabs), text size (Ctrl +/-/0)
- [ ] Light theme
- [x] Bracket and quote auto-close
- [ ] Format on save for Python/JSON

## B. Developers
- [ ] Git panel: status, diff, commit (Dutch/English messages, no attribution lines)
- [ ] Search in all files
- [ ] Language server (LSP): autocomplete, go to definition
- [ ] Embedded terminal, multi-cursor, split view
- [ ] Python extensions

## C. Security / CTF
- [ ] Hex view, base64/rot13/xor helpers
- [ ] Notes per challenge, snippet library
- [ ] Warning before committing `.env`, keys, tokens (PassPy link)

## Windows
- [x] PyInstaller build, portable zip, Inno Setup installer script, workflow with smoke test (exe tested on Windows 11)
- [x] Finds a real Python (not the Store stub), Git Bash, `winget` hints
- [ ] Code signing, installer built and tried end to end (needs Inno Setup)

## Later
- [ ] macOS build
- [ ] Rewrite hot paths in C++ only if Python becomes too slow (measure first)

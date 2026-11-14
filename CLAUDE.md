# ByteBell Code (voor Claude)

Eigen code-editor van ByteBellSoftware, PyQt6, cross-platform (Linux + Windows eerst, macOS later). Lokaal-eerst: geen server, geen account.

- Code: `bytebellcode/` (`app.py` hoofdvenster, `editor.py`, `highlight.py`, `runner.py`, `explain.py` = Learn mode, `ai.py` = optionele Ollama, `i18n.py` EN/NL, `theme.py`)
- Tests: `QT_QPA_PLATFORM=offscreen python -m pytest -q tests` (geen pytest-qt nodig; `wait_for` in `tests/conftest.py`)
- Taal UI: Engels standaard, Nederlands via `tr()` + `NL`-dict in `i18n.py`; Learn-mode teksten hebben EN+NL in `explain.py`
- Qt-highlighting is lui: in tests `rehighlight()` aanroepen
- Remote: `https://github.com/Hackercat-git/ByteBellCode.git` (private). Commits NL of EN, beschrijvend, geen attributie.
- Doelgroep volgorde: A beginners (Learn mode) → B developers → C security/CTF
- Een kopie van de bron staat in `ByteBellOS/packages/bytebell-code/` (vendored tot deze repo openbaar is); synchroniseren met `ByteBellOS/ci/sync-code.sh`.
- Windows: `packaging/windows/build.ps1` (PyInstaller, venv in `build/`), `packaging/launch.py` = entry, `packaging/make_icon.py` draws the icon. Gevroren exe kan `sys.executable` niet gebruiken: `runner.find_python()` zoekt een echte Python. Test exe zonder GUI: `ByteBellCode.exe bestand.py --run --screenshot uit.png`.
- Tests schrijven instellingen naar `BYTEBELLCODE_SETTINGS_DIR` (tmp), nooit naar het register.

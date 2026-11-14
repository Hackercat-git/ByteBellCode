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
- Nieuwe modules (0.3): `explain_more.py` (Java/Bash), `exercises.py`+`exercises_ui.py`, `gitpanel.py` (geen push, bewust), `searchpanel.py`, `terminal.py`, `tools.py`+`tools_ui.py`, `secrets_scan.py`, `selftest.py`. Elke `tr("...")` moet in `i18n.NL` staan (test dwingt dat af). Lint: `ruff check .`. Gefrozen exe testen: `ByteBellCode.exe --selftest uit.txt`.
- Tests die `setPlainText` gebruiken zetten `modified` op False; gebruik `insertPlainText` om typen na te bootsen, en zet `setModified(False)` voor `close()` (anders blokkeert een opslaan-dialoog).

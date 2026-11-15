"""Plugins: Python files in the plugins folder that add menu items. No store, no network: you put a file there yourself.

A plugin is a .py file with a function register(api). The api object has:
  api.add_command(title, callback)   adds an item to the Plugins menu (callback gets no arguments)
  api.window                         the main window
  api.editor()                       the current editor (or None); editor.toPlainText(), editor.insertPlainText(...)
  api.message(text)                  shows text in the status bar
A plugin that fails to load is skipped and reported; it never stops the editor. Only put files there that you trust:
a plugin runs with the same rights as the editor."""
import importlib.util
import traceback
from pathlib import Path


def plugin_dir():
    """BYTEBELLCODE_SETTINGS_DIR/plugins (tests), otherwise the app data folder of the user."""
    import os
    folder = os.environ.get("BYTEBELLCODE_SETTINGS_DIR")
    if folder:
        return Path(folder) / "plugins"
    from PyQt6.QtCore import QStandardPaths
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(base or Path.home() / ".bytebellcode") / "plugins"


class PluginApi:
    def __init__(self, window, name):
        self.window = window
        self.name = name
        self.commands = []

    def add_command(self, title, callback):
        self.commands.append((str(title), callback))

    def editor(self):
        return self.window.current()

    def message(self, text):
        self.window.statusBar().showMessage(str(text), 8000)


def load_all(window, folder):
    """Load every *.py in folder. Returns (commands, problems): commands = [(title, callback)], problems = [(file, text)]."""
    commands, problems = [], []
    folder = Path(folder)
    if not folder.is_dir():
        return commands, problems
    for path in sorted(folder.glob("*.py")):
        if path.name.startswith("_"):
            continue
        api = PluginApi(window, path.stem)
        try:
            spec = importlib.util.spec_from_file_location(f"bytebell_plugin_{path.stem}", path)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if not hasattr(module, "register"):
                problems.append((path.name, "no register(api) function"))
                continue
            module.register(api)
        except Exception:                                     # a broken plugin must not break the editor
            problems.append((path.name, traceback.format_exc().strip().splitlines()[-1]))
            continue
        commands.extend((f"{path.stem}: {title}", _safe(callback, window, path.name)) for title, callback in api.commands)
    return commands, problems


def _safe(callback, window, name):
    def run():
        try:
            callback()
        except Exception as e:
            window.statusBar().showMessage(f"{name}: {e}", 10000)
    return run


EXAMPLE = '''"""Example plugin: upper-cases the selected text. Copy to the plugins folder and restart."""


def register(api):
    def shout():
        editor = api.editor()
        if editor is None:
            return
        cursor = editor.textCursor()
        cursor.insertText(cursor.selectedText().upper())
        api.message("Done")

    api.add_command("Upper-case selection", shout)
'''

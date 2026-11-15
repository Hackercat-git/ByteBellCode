"""Features added in 0.7 as a mixin for the main window: new project, project symbols, rename and quick fixes,
themes, ELF info, secrets in Git history, plugins, CTF notes and the what's new card. Keeps app.py from growing further."""
import html
from pathlib import Path

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QAction, QActionGroup, QCursor, QDesktopServices, QTextCursor
from PyQt6.QtWidgets import QApplication, QFileDialog, QInputDialog, QMenu, QMessageBox

from . import __version__, elfinfo, palette, plugins, secrets_scan, symbols, templates, theme, whatsnew
from .ctfnotes import CtfPanel
from .editor import CodeEditor
from .gitpanel import find_repo
from .i18n import is_dutch, tr

THEMES = [("dark", "Dark"), ("light", "Light"), ("contrast", "High contrast"), ("warm", "Warm dark")]


def projects_folder():
    return Path.home() / "ByteBell Code" / "projects"


class FeaturesMixin:
    # ------------------------------------------------------------------ construction
    def _menu(self, title):
        """The top-level menu with this (untranslated) title."""
        for act in self.menuBar().actions():
            if act.menu() is not None and act.menu().title() == tr(title):
                return act.menu()
        return self.menuBar().addMenu(tr(title))

    def _build_features(self):
        a = self._action
        self.act_new_project = a(tr("New project..."), self.new_project, "Ctrl+Shift+N")
        self.act_symbol = a(tr("Go to symbol in project..."), self.goto_symbol, "Ctrl+T")
        self.act_rename = a(tr("Rename..."), self.rename_symbol, "F2")
        self.act_fix = a(tr("Quick fix..."), self.quick_fix, "Ctrl+.")
        self.act_elf = a(tr("ELF info..."), self.show_elf_info)
        self.act_history = a(tr("Scan Git history for secrets..."), self.scan_history)
        self.act_whatsnew = a(tr("What's new"), lambda: self.show_whatsnew(True))
        self.act_plugins_folder = a(tr("Open plugins folder"), self.open_plugins_folder)
        self.act_plugins_example = a(tr("Add example plugin"), self.add_example_plugin)
        self.act_plugins_reload = a(tr("Reload plugins"), self.load_plugins)

        file_menu = self._menu("File")
        file_menu.insertAction(self.act_open, self.act_new_project)
        edit_menu = self._menu("Edit")
        edit_menu.addSeparator()
        for act in (self.act_symbol, self.act_rename, self.act_fix):
            edit_menu.addAction(act)
        tools_menu = self._menu("Tools")
        tools_menu.addAction(self.act_elf)
        tools_menu.addAction(self.act_history)
        self.plugins_menu = tools_menu.addMenu(tr("Plugins"))
        self._menu("Help").addAction(self.act_whatsnew)

        view_menu = self._menu("View")
        self.theme_menu = view_menu.addMenu(tr("Theme"))
        group = QActionGroup(self)
        group.setExclusive(True)
        self.theme_actions = {}
        for key, label in THEMES:
            act = QAction(tr(label), self, checkable=True)
            act.setChecked(key == theme.MODE)
            act.triggered.connect(lambda _=False, k=key: self.set_theme(k))
            group.addAction(act)
            self.theme_menu.addAction(act)
            self.theme_actions[key] = act

        self.ctf_panel = CtfPanel(self)
        self.ctf_dock = self._tab_dock(tr("CTF"), self.ctf_panel)
        view_menu.addAction(self.ctf_dock.toggleViewAction())
        self.output_dock.raise_()
        self.load_plugins()
        self._accessible_names()

    def _accessible_names(self):
        for widget, name in ((self.tree, tr("File tree")), (self.tabs, tr("Open files")), (self.output, tr("Program output")),
                             (self.stdin, tr("Program input")), (self.outline, tr("Outline"))):
            widget.setAccessibleName(name)

    # ------------------------------------------------------------------ new project
    def new_project(self, template_id=None, name=None, parent=None):
        """File > New project...: make a folder from a template and open it. With arguments (tests, scripts) no dialog is shown."""
        if template_id is None:
            from .templates_ui import NewProjectDialog
            dialog = NewProjectDialog(self, str(projects_folder()))
            if not dialog.exec():
                return None
            template_id, name, parent = dialog.template_id, dialog.name, dialog.location
        template = templates.BY_ID[template_id]
        try:
            main = templates.create(template, parent or projects_folder(), name)
        except FileExistsError:
            QMessageBox.warning(self, "ByteBell Code", tr("That folder already exists and is not empty. Pick another name."))
            return None
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "ByteBell Code", tr("Could not create the project: {err}").format(err=e))
            return None
        self.set_folder(str(main.parent))
        self.open_path(main)
        self.statusBar().showMessage(tr("Project created in {folder}").format(folder=main.parent), 8000)
        return main

    # ------------------------------------------------------------------ symbols, rename, quick fix
    def goto_symbol(self, pick=None):
        folder = self.settings.value("folder", "")
        if not folder or not Path(folder).is_dir():
            return None
        entries = symbols.project_symbols(folder)
        if not entries:
            self.statusBar().showMessage(tr("No functions or classes found"), 5000)
            return None
        chosen = (pick or (lambda e: palette.pick(self, e, tr("Type a function or class name"))))(entries)
        if chosen:
            self.open_at(*chosen)
        return chosen

    def rename_symbol(self, new_name=None):
        editor = self.current()
        if editor is None:
            return False
        if self.lsp.client_for(editor) is None:
            self.statusBar().showMessage(tr("Renaming needs a language server (View > Language server)."), 6000)
            return False
        if new_name is None:
            cursor = editor.textCursor()
            cursor.select(QTextCursor.SelectionType.WordUnderCursor)
            new_name, ok = QInputDialog.getText(self, tr("Rename..."), tr("New name"), text=cursor.selectedText())
            if not ok or not new_name.strip():
                return False
        return self.lsp.rename(editor, new_name.strip())

    def quick_fix(self):
        editor = self.current()
        if editor is None or not self.lsp.quick_fixes(editor, lambda items: self._show_fixes(editor, items)):
            self.statusBar().showMessage(tr("Quick fixes need a language server (View > Language server)."), 6000)
            return False
        return True

    def _show_fixes(self, editor, items):
        if not items:
            self.statusBar().showMessage(tr("No quick fixes here."), 4000)
            return
        menu = QMenu(self)
        for title, edit in items:
            menu.addAction(title, lambda e=edit: self.lsp.apply_edit(e))
        self.fix_menu = menu                                   # kept so the menu stays alive (and tests can use it)
        menu.popup(editor.mapToGlobal(editor.cursorRect().bottomLeft()))

    # ------------------------------------------------------------------ themes
    def set_theme(self, name):
        theme.set_mode(name)
        self.settings.setValue("theme", theme.MODE)
        self.settings.setValue("light", theme.MODE == "light")
        QApplication.instance().setStyleSheet(theme.stylesheet())
        for i in range(self.tabs.count()):
            self.tabs.widget(i).refresh_theme()
        if self.split_view is not None:
            self.split_view.refresh_theme()
        for key, act in getattr(self, "theme_actions", {}).items():
            act.setChecked(key == theme.MODE)
        if hasattr(self, "act_light"):
            self.act_light.setChecked(theme.MODE == "light")

    # ------------------------------------------------------------------ security helpers
    def _show_text_tab(self, title, text):
        editor = CodeEditor()
        editor.setPlainText(text)
        editor.document().setModified(False)
        editor.setReadOnly(True)
        editor.display_name = title
        return self.add_editor(editor)

    def show_elf_info(self, path=None):
        """Tools > ELF info...: protections of a binary (PIE, NX, RELRO, canary), shown in a read-only tab."""
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, tr("ELF info..."), self.settings.value("folder", str(Path.home())))
        if not path:
            return None
        try:
            info = elfinfo.analyse_file(path)
        except elfinfo.NotElf:
            QMessageBox.information(self, "ByteBell Code", tr("This is not an ELF file (a Linux program)."))
            return None
        except OSError as e:
            QMessageBox.warning(self, "ByteBell Code", tr("Could not open {name}: {err}").format(name=Path(path).name, err=e))
            return None
        return self._show_text_tab(Path(path).name + " (ELF)", Path(path).name + "\n" + "-" * len(Path(path).name) + "\n"
                                   + elfinfo.report(info) + "\n")

    def scan_history(self, folder=None):
        """Tools > Scan Git history...: secrets that were once committed (they stay in the history even after deleting the file)."""
        folder = folder or self.settings.value("folder", "")
        repo = find_repo(folder) if folder else None
        if repo is None:
            self.statusBar().showMessage(tr("No Git folder"), 5000)
            return None
        QApplication.setOverrideCursor(QCursor(Qt.CursorShape.WaitCursor))
        try:
            hits = secrets_scan.scan_history(repo)
        finally:
            QApplication.restoreOverrideCursor()
        if hits:
            lines = [tr("Possible secrets in the history of {name}:").format(name=repo.name), ""]
            lines += [f"{commit}  {path}  ({what})" for commit, path, what in hits]
            lines += ["", tr("A secret that was committed once is public if the repository was ever shared. Change the password or key, "
                              "and remove it from the history (git filter-repo) if needed.")]
        else:
            lines = [tr("No secrets found in the last commits of {name}.").format(name=repo.name)]
        return self._show_text_tab(tr("Secrets in history"), "\n".join(lines) + "\n")

    # ------------------------------------------------------------------ plugins
    def load_plugins(self):
        self.plugins_menu.clear()
        folder = plugins.plugin_dir()
        commands, problems = plugins.load_all(self, folder)
        self.plugin_problems = problems
        for title, callback in commands:
            self.plugins_menu.addAction(title, callback)
        if not commands:
            empty = self.plugins_menu.addAction(tr("No plugins loaded"))
            empty.setEnabled(False)
        for name, why in problems:
            bad = self.plugins_menu.addAction(f"⚠ {name}: {why}")
            bad.setEnabled(False)
        self.plugins_menu.addSeparator()
        for act in (self.act_plugins_folder, self.act_plugins_example, self.act_plugins_reload):
            self.plugins_menu.addAction(act)
        return commands

    def open_plugins_folder(self):
        folder = plugins.plugin_dir()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def add_example_plugin(self):
        folder = plugins.plugin_dir()
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "shout.py"
        if not target.exists():
            target.write_text(plugins.EXAMPLE, encoding="utf-8", newline="\n")
        self.load_plugins()
        self.open_path(target)

    # ------------------------------------------------------------------ what's new
    def show_whatsnew(self, force=False):
        """Help > What's new (always), or once after an update (a card in the output panel, no dialog)."""
        seen = self.settings.value("seen_version", "", type=str)
        if not force and not whatsnew.newer(seen, __version__):
            return False
        body = whatsnew.text(__version__, is_dutch(), html=True)
        self.settings.setValue("seen_version", __version__)
        if not body:
            return False
        if force:
            box = QMessageBox(self)
            box.setWindowTitle("ByteBell Code " + __version__)
            box.setTextFormat(box.textFormat().RichText)
            box.setText("<b>" + html.escape(tr("What's new")) + "</b>" + body)
            box.exec()
        else:
            self.set_card("<b>" + html.escape(tr("What's new in {v}").format(v=__version__)) + "</b>" + body, "info", rich=True)
        return True

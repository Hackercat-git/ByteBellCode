"""ByteBell Code main window: tabs, file tree, run button, output panel and Learn mode."""
import html
import json
import os
import re
import sys
from pathlib import Path

from PyQt6.QtCore import QDir, QFile, QFileSystemWatcher, QSettings, QSortFilterProxyModel, Qt
from PyQt6.QtGui import QAction, QColor, QFileSystemModel, QKeySequence, QTextCharFormat
from PyQt6.QtWidgets import (QApplication, QDockWidget, QFileDialog, QInputDialog, QLabel, QLineEdit, QMainWindow,
                             QMenu, QMessageBox, QPlainTextEdit, QPushButton, QSplitter, QTabWidget, QToolBar, QTreeView, QTreeWidget,
                             QTreeWidgetItem, QVBoxLayout, QWidget)

from . import __version__, ai, debugger, explain, formatter, lsp, palette, runner, secrets_scan, testrun, theme, venvs
from .editor import DEFAULT_FONT, CodeEditor
from .features import FeaturesMixin
from .features08 import Features08Mixin
from .findbar import FindBar
from .gitpanel import GitPanel
from .i18n import is_dutch, tr
from .outline import OutlinePanel
from .searchpanel import SearchPanel
from .terminal import TerminalPanel

EXAMPLES = Path(__file__).parent / "examples"


def make_settings():
    """Settings store. BYTEBELLCODE_SETTINGS_DIR (used by the tests) puts an ini file there instead of the registry/config dir."""
    folder = os.environ.get("BYTEBELLCODE_SETTINGS_DIR")
    if folder:
        return QSettings(str(Path(folder) / "bytebellcode.ini"), QSettings.Format.IniFormat)
    return QSettings("ByteBellSoftware", "ByteBellCode")


HIDDEN_NAMES = {"__pycache__", "node_modules", "$RECYCLE.BIN", "System Volume Information"}


class TreeFilter(QSortFilterProxyModel):
    """Keeps the file tree readable: no hidden folders (.git, .cache), caches or system folders."""

    def filterAcceptsRow(self, row, parent):
        model = self.sourceModel()
        index = model.index(row, 0, parent)
        name = model.fileName(index)
        if name in HIDDEN_NAMES:
            return False
        return not (model.isDir(index) and name.startswith("."))


def default_folder():
    """Where new projects live: ~/ByteBell Code (created on first use), not the whole home folder."""
    folder = Path.home() / "ByteBell Code"
    try:
        folder.mkdir(exist_ok=True)
    except OSError:
        return str(Path.home())
    return str(folder)


FORMAT_ON_SAVE = {"python", "json", "go", "rust", "javascript", "c", "java"}


class MainWindow(Features08Mixin, FeaturesMixin, QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = make_settings()
        self.setWindowTitle("ByteBell Code")
        self.resize(1180, 760)
        self.runner = runner.Runner(self)
        self.runner.output.connect(self.on_output)
        self.runner.finished.connect(self.on_finished)
        self.debugging = False            # True while a Python program runs under the debugger (pdb)
        self._dbg_state = None
        self._dbg_buf = ""
        self._dbg_editor = None
        self.ai_thread = None
        self.lsp = lsp.Manager(self)                       # language servers (errors, completion, go to definition)
        self.lsp.enabled = self.settings.value("lsp", True, type=bool)
        self.lsp.jump.connect(lambda path, line, col: self.open_at(path, line + 1))
        self.last_explained = None
        self._strip_prefix = ""

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.update_status)
        self.tabs.currentChanged.connect(self.sync_git)
        self.tabs.currentChanged.connect(self.sync_outline)
        self.font_size = self.settings.value("font_size", DEFAULT_FONT, type=int)
        self.findbar = FindBar(self.current)
        center = QWidget()
        column = QVBoxLayout(center)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        self.splitter = QSplitter(Qt.Orientation.Horizontal)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.addWidget(self.tabs)
        self.split_view = None            # a second view of the current file, shown to the right (View > Split view)
        self.split_source = None
        column.addWidget(self.splitter, 1)
        column.addWidget(self.findbar)
        self.setCentralWidget(center)

        self._build_tree()
        self._build_output()
        self._build_panels()
        self._build_actions()
        self.statusBar().showMessage("")

        folder = self.settings.value("folder", "")
        if not folder or not Path(folder).is_dir() or Path(folder) == Path.home():
            folder = default_folder()          # the bare home folder is too noisy to show as a project
        self.set_folder(folder)
        self.resizeDocks([self.output_dock], [340], Qt.Orientation.Vertical)
        self.resizeDocks([self.tree_dock], [230], Qt.Orientation.Horizontal)
        self.restore_session()

    # ------------------------------------------------------------------ construction
    def _build_tree(self):
        self.model = QFileSystemModel()
        self.model.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.Hidden | QDir.Filter.NoDotAndDotDot)   # Hidden: .env, .gitignore (TreeFilter hides hidden folders)
        self.tree = QTreeView()
        self.proxy = TreeFilter(self)
        self.proxy.setSourceModel(self.model)
        self.proxy.setDynamicSortFilter(True)
        self.tree.setModel(self.proxy)
        self.tree.setIndentation(14)
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        self.tree.setHeaderHidden(True)
        self.tree.doubleClicked.connect(self.tree_activated)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.tree_menu)
        self.watcher = QFileSystemWatcher(self)
        self.watcher.fileChanged.connect(self.file_changed)
        dock = QDockWidget(tr("Files"))
        dock.setWidget(self.tree)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)
        self.tree_dock = dock

    def _build_output(self):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 0)
        self.output = QPlainTextEdit()
        self.output.setProperty("code", True)
        self.output.setReadOnly(True)
        self.card = QLabel()
        self.card.setObjectName("card")
        self.card.setWordWrap(True)
        self.card.setTextFormat(Qt.TextFormat.RichText)
        self.card.hide()
        self.ask_button = QPushButton(tr("Ask AI"))
        self.ask_button.clicked.connect(self.ask_ai)
        self.ask_button.hide()
        self.install_button = QPushButton()
        self.install_button.clicked.connect(self.install_tool)
        self.install_button.hide()
        self._missing = None
        self.stdin = QLineEdit()
        self.stdin.setPlaceholderText(tr("Type here to answer the program, then press Enter"))
        self.stdin.returnPressed.connect(self.send_input)
        lay.addWidget(self.card)
        lay.addWidget(self.ask_button)
        lay.addWidget(self.install_button)
        lay.addWidget(self.output, 1)
        lay.addWidget(self.stdin)
        dock = QDockWidget(tr("Output"))
        dock.setWidget(box)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        self.output_dock = dock

    def _tab_dock(self, title, widget):
        dock = QDockWidget(title)
        dock.setWidget(widget)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        self.tabifyDockWidget(self.output_dock, dock)
        dock.hide()
        return dock

    def _build_panels(self):
        """Git, Search and Terminal share the bottom area with Output (as tabs) and are hidden until asked for."""
        self.git_panel = GitPanel(self)
        self.git_panel.refreshed.connect(self.refresh_git_marks)
        self.search_panel = SearchPanel(self)
        self.terminal = TerminalPanel()
        self.git_dock = self._tab_dock(tr("Git"), self.git_panel)
        self.search_dock = self._tab_dock(tr("Search"), self.search_panel)
        self.terminal_dock = self._tab_dock(tr("Terminal"), self.terminal)
        self.variables = QTreeWidget()
        self.variables.setHeaderLabels([tr("Name"), tr("Value")])
        self.variables.setRootIsDecorated(False)
        self.variables_dock = self._tab_dock(tr("Variables"), self.variables)
        self.output_dock.raise_()
        self.outline = OutlinePanel(self)
        self.outline_dock = QDockWidget(tr("Outline"))
        self.outline_dock.setWidget(self.outline)
        self.outline_dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.outline_dock)
        self.tabifyDockWidget(self.tree_dock, self.outline_dock)
        self.tree_dock.raise_()

    def sync_outline(self, *_):
        if hasattr(self, "outline"):
            self.outline.watch(self.current())

    def unsaved_paths(self):
        return [self.tabs.widget(i).path for i in range(self.tabs.count())
                if self.tabs.widget(i).path and self.tabs.widget(i).document().isModified()]

    def set_card(self, text, kind="info", rich=False):
        """Show the message card above the output. kind: info (accent), error (red) or warn (orange)."""
        self.card.setText(text if rich else html.escape(text).replace("\n", "<br>"))
        self.card.setProperty("kind", kind)
        self.card.style().unpolish(self.card)
        self.card.style().polish(self.card)
        self.card.show()

    def show_dock(self, dock):
        dock.show()
        dock.raise_()

    def show_search(self):
        self.show_dock(self.search_dock)
        editor = self.current()
        if editor is not None and editor.textCursor().hasSelection():
            text = editor.textCursor().selectedText()
            if "\u2029" not in text:
                self.search_panel.query.setText(text)
        self.search_panel.focus_query()

    def show_git(self):
        self.show_dock(self.git_dock)
        self.sync_git()

    def show_terminal(self):
        self.show_dock(self.terminal_dock)
        self.terminal.input.setFocus()

    def refresh_git_marks(self):
        """The git status changed (a commit, for example): redo the coloured marks in the gutters."""
        for i in range(self.tabs.count()):
            self.tabs.widget(i).refresh_git_baseline()

    def sync_git(self, *_):
        if not hasattr(self, "git_panel"):
            return
        editor = self.current()
        self.git_panel.set_repo(editor.path if editor is not None and editor.path else self.settings.value("folder", ""))

    def open_at(self, path, line):
        editor = self.open_path(path)
        if editor is not None:
            editor.goto_line(line)
        return editor

    def show_tools(self):
        from .tools_ui import ToolsDialog
        ToolsDialog(self).exec()

    def open_hex(self, path=None):
        """Show a file as a hex dump (first 256 KB) in a read-only tab."""
        from . import tools
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, tr("Hex view..."), self.settings.value("folder", str(Path.home())))
        if not path:
            return None
        try:
            with open(path, "rb") as f:
                data = f.read(262144)
        except OSError as e:
            QMessageBox.warning(self, "ByteBell Code", tr("Could not open {name}: {err}").format(name=Path(path).name, err=e))
            return None
        editor = CodeEditor()
        editor.setPlainText(tools.hexdump(data))
        editor.document().setModified(False)
        editor.setReadOnly(True)
        editor.display_name = Path(path).name + " (hex)"
        return self.add_editor(editor)

    def _check_secrets(self, editor):
        """After a save: warn (never block) when the file looks like it holds a password, key or token."""
        if not editor.path or editor.document().characterCount() > 500_000:
            return
        notes = []
        if secrets_scan.risky_filenames([editor.path]):
            notes.append(tr("The name of this file suggests it holds secrets."))
        hits = secrets_scan.scan_text(editor.toPlainText())
        if hits:
            notes.append(tr("Line {n} looks like a secret ({what}).").format(n=hits[0][0], what=hits[0][1]))
        if notes:
            text = " ".join(notes) + " " + tr("Keep secrets out of Git: put them in a .env file that is listed in .gitignore.")
            self.statusBar().showMessage(text, 12000)
            self.set_card("\u26A0 " + text, "warn")

    def _action(self, text, slot, shortcut=None, checkable=False):
        act = QAction(text, self)
        act.triggered.connect(slot)
        act.setCheckable(checkable)
        if shortcut:
            act.setShortcut(QKeySequence(shortcut))
        return act

    def _build_actions(self):
        self.act_new = self._action(tr("New"), self.new_file, "Ctrl+N")
        self.act_open = self._action(tr("Open file..."), self.open_dialog, "Ctrl+O")
        self.act_folder = self._action(tr("Open folder..."), self.open_folder_dialog, "Ctrl+Shift+O")
        self.act_save = self._action(tr("Save"), self.save, "Ctrl+S")
        self.act_save_as = self._action(tr("Save as..."), self.save_as, "Ctrl+Shift+S")
        self.act_quit = self._action(tr("Quit"), self.close, "Ctrl+Q")
        self.act_run = self._action(tr("Run"), self.run_current, "F5")
        self.act_stop = self._action(tr("Stop"), self.runner.stop, "Shift+F5")
        self.act_stop.setEnabled(False)
        self.act_learn = self._action(tr("Learn mode"), self.toggle_learn, None, True)
        self.act_learn.setToolTip(tr("Learn mode explains errors in plain words"))
        self.act_learn.setChecked(self.settings.value("learn", True, type=bool))
        self.act_ai = self._action(tr("Enable local AI (Ollama)"), self.toggle_ai, None, True)
        self.act_ai.setChecked(self.settings.value("ai", False, type=bool))
        self.act_find = self._action(tr("Find"), lambda: self.findbar.show_bar(False), "Ctrl+F")
        self.act_replace = self._action(tr("Replace..."), lambda: self.findbar.show_bar(True), "Ctrl+H")
        self.act_goto = self._action(tr("Go to line..."), self.goto_line, "Ctrl+G")
        self.act_bigger = self._action(tr("Bigger text"), lambda: self.zoom(1), "Ctrl+=")
        self.act_bigger2 = self._action(tr("Bigger text"), lambda: self.zoom(1), "Ctrl++")
        self.act_smaller = self._action(tr("Smaller text"), lambda: self.zoom(-1), "Ctrl+-")
        self.act_reset_zoom = self._action(tr("Reset text size"), lambda: self.zoom(0), "Ctrl+0")
        self.act_about = self._action(tr("About"), self.about)
        self.act_light = self._action(tr("Light theme"), self.toggle_light, None, True)
        self.act_light.setChecked(theme.MODE == "light")
        self.act_exercises = self._action(tr("Exercises..."), self.show_exercises)
        self.act_search = self._action(tr("Search in files..."), self.show_search, "Ctrl+Shift+F")
        self.act_git = self._action(tr("Git"), self.show_git, "Ctrl+Shift+G")
        self.act_terminal = self._action(tr("Terminal"), self.show_terminal, "Ctrl+`")
        self.act_tools = self._action(tr("Security tools..."), self.show_tools)
        self.act_hex = self._action(tr("Hex view..."), self.open_hex)
        self.act_complete = self._action(tr("Complete word"), lambda: self.current() and self.current().complete())
        self.act_comment = self._action(tr("Toggle comment"), lambda: self.current() and self.current().toggle_comment(), "Ctrl+/")
        self.act_palette = self._action(tr("Command palette..."), self.show_palette, "Ctrl+Shift+P")
        self.act_quick_open = self._action(tr("Go to file..."), self.quick_open, "Ctrl+P")
        self.act_format = self._action(tr("Format file"), self.format_current, "Ctrl+Alt+L")
        self.act_duplicate = self._action(tr("Duplicate line"), lambda: self.current() and self.current().duplicate_line())
        self.act_delete_line = self._action(tr("Delete line"), lambda: self.current() and self.current().delete_line())
        self.act_args = self._action(tr("Run arguments..."), self.edit_run_args)
        self.act_tests = self._action(tr("Run tests"), self.run_tests, "F7")
        self.act_pip = self._action(tr("Install Python package..."), self.install_package)
        self.act_python = self._action(tr("Choose Python..."), self.choose_python)
        self.act_format_on_save = self._action(tr("Format on save"), self.toggle_format_on_save, None, True)
        self.act_format_on_save.setChecked(self.settings.value("format_on_save", False, type=bool))
        self.act_wrap = self._action(tr("Word wrap"), self.toggle_wrap, "Alt+Z", True)
        self.act_split = self._action(tr("Split view"), self.toggle_split, "Ctrl+\\", True)
        self.act_lsp = self._action(tr("Language server"), self.toggle_lsp, None, True)
        self.act_lsp.setChecked(self.lsp.enabled)
        self.act_definition = self._action(tr("Go to definition"), lambda: self.current() and self.current().go_to_definition(), "F12")
        self.act_info = self._action(tr("Show info"), lambda: self.current() and self.current().show_info(), "Ctrl+I")
        self.act_wrap.setChecked(self.settings.value("wrap", False, type=bool))
        self.act_fold = self._action(tr("Fold / unfold"), lambda: self.current() and self.current().toggle_fold(), "Ctrl+Shift+[")
        self.act_fold_all = self._action(tr("Fold all"), lambda: self.current() and self.current().fold_all())
        self.act_unfold_all = self._action(tr("Unfold all"), lambda: self.current() and self.current().unfold_all())
        self.act_debug = self._action(tr("Debug"), self.debug_current, "F6")
        self.act_breakpoint = self._action(tr("Toggle breakpoint"), lambda: self.current() and self.current().toggle_breakpoint(), "F9")
        self.act_step_over = self._action(tr("Step over"), lambda: self.debug_command("n"), "F10")
        self.act_step_into = self._action(tr("Step into"), lambda: self.debug_command("s"), "F11")
        self.act_step_out = self._action(tr("Step out"), lambda: self.debug_command("r"), "Shift+F11")
        self.act_continue = self._action(tr("Continue"), lambda: self.debug_command("c"), "F8")
        for a in (self.act_step_over, self.act_step_into, self.act_step_out, self.act_continue):
            a.setEnabled(False)

        bar = self.menuBar()
        m = bar.addMenu(tr("File"))
        for a in (self.act_new, self.act_open, self.act_folder):
            m.addAction(a)
        self.recent_menu = m.addMenu(tr("Open recent"))
        self.recent_menu.aboutToShow.connect(self.fill_recent)
        for a in (self.act_save, self.act_save_as):
            m.addAction(a)
        m.addAction(self.act_format_on_save)
        m.addAction(self.act_quit)
        m = bar.addMenu(tr("Edit"))
        for a in (self.act_find, self.act_replace, self.act_goto, self.act_search, self.act_comment, self.act_complete,
                  self.act_format, self.act_duplicate, self.act_delete_line, self.act_fold, self.act_fold_all,
                  self.act_unfold_all):
            m.addAction(a)
        m.addSeparator()
        m.addAction(self.act_palette)
        m.addAction(self.act_quick_open)
        m = bar.addMenu(tr("Tools"))
        for a in (self.act_git, self.act_terminal, self.act_tools, self.act_hex):
            m.addAction(a)
        m = bar.addMenu(tr("Run"))
        m.addAction(self.act_run)
        m.addAction(self.act_stop)
        m.addAction(self.act_args)
        m.addAction(self.act_tests)
        m.addAction(self.act_pip)
        m.addAction(self.act_python)
        m.addSeparator()
        for a in (self.act_debug, self.act_breakpoint, self.act_step_over, self.act_step_into, self.act_step_out,
                  self.act_continue):
            m.addAction(a)
        m = bar.addMenu(tr("View"))
        m.addAction(self.act_learn)
        m.addAction(self.act_light)
        m.addAction(self.act_wrap)
        m.addAction(self.act_split)
        m.addSeparator()
        for a in (self.act_definition, self.act_info, self.act_lsp):
            m.addAction(a)
        for a in (self.act_bigger, self.act_smaller, self.act_reset_zoom):
            m.addAction(a)
        self.addAction(self.act_bigger2)
        m.addSeparator()
        m.addAction(self.tree_dock.toggleViewAction())
        m.addAction(self.output_dock.toggleViewAction())
        for dock in (self.outline_dock, self.git_dock, self.search_dock, self.terminal_dock, self.variables_dock):
            m.addAction(dock.toggleViewAction())
        m = bar.addMenu(tr("Help"))
        m.addAction(self.act_exercises)
        ex = m.addMenu(tr("Examples"))
        for p in sorted(EXAMPLES.glob("*")):
            if p.is_file():
                ex.addAction(self._action(p.name, lambda _=False, path=str(p): self.open_path(path)))
        m.addAction(self.act_ai)
        m.addAction(self.act_about)

        tb = QToolBar()
        tb.setMovable(False)
        self.addToolBar(tb)
        tb.addAction(self.act_new)
        tb.addAction(self.act_open)
        tb.addAction(self.act_save)
        tb.addSeparator()
        tb.addAction(self.act_run)
        tb.addAction(self.act_stop)
        tb.addAction(self.act_debug)
        tb.addSeparator()
        tb.addAction(self.act_learn)
        run_btn = tb.widgetForAction(self.act_run)
        if run_btn is not None:
            run_btn.setObjectName("run")
            run_btn.setText("▶ " + tr("Run"))
            run_btn.setToolTip("F5")
        self.act_run.setText("▶ " + tr("Run"))
        self._build_features()
        self._build_features08()

    # ------------------------------------------------------------------ tabs and files
    def current(self):
        return self.tabs.currentWidget()

    def tab_title(self, editor):
        name = getattr(editor, "display_name", None) or (Path(editor.path).name if editor.path else tr("Untitled"))
        return name + (" •" if editor.document().isModified() else "")

    def refresh_title(self, editor):
        i = self.tabs.indexOf(editor)
        if i >= 0:
            self.tabs.setTabText(i, self.tab_title(editor))
            self.tabs.setTabToolTip(i, editor.path or "")

    def add_editor(self, editor):
        editor.set_font_size(self.font_size)
        editor.setAccessibleName(tr("Code editor"))
        editor.document().modificationChanged.connect(lambda _m, e=editor: self.refresh_title(e))
        editor.cursorPositionChanged.connect(self.update_status)
        self.apply_wrap(editor)
        self.lsp_attach(editor)
        i = self.tabs.addTab(editor, self.tab_title(editor))
        self.tabs.setCurrentIndex(i)
        editor.setFocus()
        self._watch(editor)
        return editor

    # ------------------------------------------------------------------ files changing outside the editor
    def _watch(self, editor):
        if editor.path and editor.path not in self.watcher.files():
            self.watcher.addPath(editor.path)

    def file_changed(self, path):
        """The file was changed by another program: reload it when there are no unsaved edits, otherwise tell the user."""
        editor = next((self.tabs.widget(i) for i in range(self.tabs.count()) if self.tabs.widget(i).path == path), None)
        if editor is None:
            return
        if not os.path.exists(path):
            self.statusBar().showMessage(tr("{name} was deleted on disk").format(name=Path(path).name), 8000)
            return
        self.watcher.addPath(path)        # editors that replace the file (save-by-rename) drop the watch
        try:
            if os.path.getmtime(path) == editor.mtime:
                return                    # that was our own save
        except OSError:
            return
        if editor.document().isModified():
            self.statusBar().showMessage(tr("{name} changed on disk; you have unsaved changes here").format(name=Path(path).name), 8000)
            return
        cursor = editor.textCursor().position()
        editor.load(path)
        moved = editor.textCursor()
        moved.setPosition(min(cursor, editor.document().characterCount() - 1))
        editor.setTextCursor(moved)
        self.statusBar().showMessage(tr("{name} reloaded: it changed on disk").format(name=Path(path).name), 8000)

    # ------------------------------------------------------------------ file tree menu
    def tree_activated(self, idx):
        source = self.proxy.mapToSource(idx)
        if not self.model.isDir(source):
            self.open_path(self.model.filePath(source))

    def tree_menu(self, pos):
        idx = self.tree.indexAt(pos)
        target = Path(self.model.filePath(self.proxy.mapToSource(idx))) if idx.isValid() else Path(self.model.rootPath())
        folder = target if target.is_dir() else target.parent
        menu = QMenu(self)
        menu.addAction(tr("New file...")).triggered.connect(lambda: self.create_in(folder, False))
        menu.addAction(tr("New folder...")).triggered.connect(lambda: self.create_in(folder, True))
        if idx.isValid():
            menu.addAction(tr("Rename...")).triggered.connect(lambda: self.rename_path(target))
            menu.addAction(tr("Move to trash")).triggered.connect(lambda: self.trash_path(target))
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    def create_in(self, folder, is_dir):
        name, ok = QInputDialog.getText(self, tr("New folder...") if is_dir else tr("New file..."), tr("Name"))
        name = name.strip()
        if not ok or not name or "/" in name or "\\" in name or name in (".", ".."):
            return None
        path = folder / name
        if path.exists():
            QMessageBox.warning(self, "ByteBell Code", tr("{name} already exists").format(name=name))
            return None
        try:
            path.mkdir() if is_dir else path.write_text("", encoding="utf-8")
        except OSError as e:
            QMessageBox.warning(self, "ByteBell Code", str(e))
            return None
        if not is_dir:
            self.open_path(path)
        return path

    def rename_path(self, target, new_name=None):
        if new_name is None:
            new_name, ok = QInputDialog.getText(self, tr("Rename..."), tr("Name"), text=target.name)
            if not ok:
                return None
        new_name = new_name.strip()
        if not new_name or "/" in new_name or "\\" in new_name or new_name == target.name:
            return None
        new = target.with_name(new_name)
        if new.exists():
            QMessageBox.warning(self, "ByteBell Code", tr("{name} already exists").format(name=new_name))
            return None
        try:
            target.rename(new)
        except OSError as e:
            QMessageBox.warning(self, "ByteBell Code", str(e))
            return None
        for i in range(self.tabs.count()):          # keep open tabs pointing at the renamed file or folder
            ed = self.tabs.widget(i)
            if ed.path and Path(ed.path).is_relative_to(target):
                ed.set_path(str(new / Path(ed.path).relative_to(target)))
                self.refresh_title(ed)
        return new

    def trash_path(self, target, confirm=True):
        """Nothing is deleted for good: files go to the recycle bin / trash."""
        if confirm:
            ask = QMessageBox.question(self, "ByteBell Code", tr("Move {name} to the trash?").format(name=target.name))
            if ask != QMessageBox.StandardButton.Yes:
                return False
        if not QFile.moveToTrash(str(target)) or target.exists():   # some systems report success without moving (no trash on that disk)
            QMessageBox.warning(self, "ByteBell Code", tr("Could not move {name} to the trash").format(name=target.name))
            return False
        for i in reversed(range(self.tabs.count())):
            ed = self.tabs.widget(i)
            if ed.path and Path(ed.path).is_relative_to(target) and not ed.document().isModified():
                self.tabs.removeTab(i)
        if self.tabs.count() == 0:
            self.new_file()
        return True

    def new_file(self):
        editor = CodeEditor()
        editor.setPlaceholderText(tr("Start typing here, or open an example: Help > Examples. Save as .py to run it with F5."))
        return self.add_editor(editor)

    def open_dialog(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tr("Open file..."), self.settings.value("folder", str(Path.home())))
        for p in paths:
            self.open_path(p)

    def open_folder_dialog(self):
        folder = QFileDialog.getExistingDirectory(self, tr("Open folder..."), self.settings.value("folder", str(Path.home())))
        if folder:
            self.set_folder(folder)

    def set_folder(self, folder):
        self.settings.setValue("folder", folder)
        self.model.setRootPath(folder)
        self.tree.setRootIndex(self.proxy.mapFromSource(self.model.index(folder)))
        if hasattr(self, "search_panel"):
            self.search_panel.set_root(folder)
            self.terminal.set_cwd(folder)
            self.sync_git()
        self.apply_python_choice(folder)
        if hasattr(self, "ctf_panel"):
            self.ctf_panel.set_folder(folder)

    def open_path(self, path):
        path = str(Path(path).resolve())
        for i in range(self.tabs.count()):
            if self.tabs.widget(i).path == path:
                self.tabs.setCurrentIndex(i)
                return self.tabs.widget(i)
        editor = CodeEditor()
        try:
            editor.load(path)
        except OSError as e:
            QMessageBox.warning(self, "ByteBell Code", tr("Could not open {name}: {err}").format(name=Path(path).name, err=e))
            return None
        # replace an empty untitled tab instead of stacking tabs
        cur = self.current()
        if cur is not None and cur.path is None and not cur.document().isModified() and not cur.toPlainText():
            self.tabs.removeTab(self.tabs.indexOf(cur))
        self.remember_recent(path)
        return self.add_editor(editor)

    def save(self, editor=None):
        editor = editor or self.current()
        if editor is None:
            return False
        if not editor.path:
            return self.save_as(editor)
        return self._write(editor, editor.path)

    def save_as(self, editor=None):
        editor = editor or self.current()
        if editor is None:
            return False
        start = editor.path or str(Path(self.settings.value("folder", str(Path.home()))) / "script.py")
        path, _ = QFileDialog.getSaveFileName(self, tr("Save as..."), start)
        return bool(path) and self._write(editor, path)

    def _write(self, editor, path):
        try:
            if self.act_format_on_save.isChecked() and editor.language in FORMAT_ON_SAVE and not editor.isReadOnly():
                editor.replace_all_text(formatter.format_text(editor.toPlainText(), editor.language, str(path))[0])
            editor.save(path)
        except OSError as e:
            QMessageBox.warning(self, "ByteBell Code", tr("Could not save {name}: {err}").format(name=Path(path).name, err=e))
            return False
        self.after_save(editor)
        self.refresh_title(editor)
        self.update_status()
        self._watch(editor)
        self._check_secrets(editor)
        self.sync_git()
        return True

    def maybe_save(self, editor):
        """True when it is fine to close this editor."""
        if not editor.document().isModified():
            return True
        name = Path(editor.path).name if editor.path else tr("Untitled")
        box = QMessageBox(QMessageBox.Icon.Question, "ByteBell Code", tr("Save changes to {name}?").format(name=name),
                          QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                          | QMessageBox.StandardButton.Cancel, self)
        answer = box.exec()
        if answer == QMessageBox.StandardButton.Save:
            return self.save(editor)
        return answer == QMessageBox.StandardButton.Discard

    def close_tab(self, index):
        editor = self.tabs.widget(index)
        if self.maybe_save(editor):
            if editor is self.split_source:
                self.close_split()
            self.lsp.detach(editor)
            self.tabs.removeTab(index)
            if self.tabs.count() == 0:
                self.new_file()

    def restore_session(self):
        paths = self.settings.value("session", [], type=list)
        index = self.settings.value("session_index", 0, type=int)
        cursors = self.settings.value("session_cursors", [], type=list)
        for n, p in enumerate(paths):
            if Path(str(p)).is_file():
                editor = self.open_path(p)
                try:
                    pos = int(cursors[n])
                except (IndexError, TypeError, ValueError):
                    pos = 0
                if editor is not None and 0 < pos <= editor.document().characterCount():
                    cursor = editor.textCursor()
                    cursor.setPosition(min(pos, max(0, editor.document().characterCount() - 1)))
                    editor.setTextCursor(cursor)
                    editor.centerCursor()
        if self.tabs.count() == 0:
            self.new_file()
        elif 0 <= index < self.tabs.count():
            self.tabs.setCurrentIndex(index)

    def save_session(self):
        paths = [self.tabs.widget(i).path for i in range(self.tabs.count()) if self.tabs.widget(i).path]
        current = self.current()
        self.settings.setValue("session", paths)
        self.settings.setValue("session_cursors", [self.tabs.widget(i).textCursor().position()
                                                   for i in range(self.tabs.count()) if self.tabs.widget(i).path])
        self.settings.setValue("session_index", paths.index(current.path) if current is not None and current.path in paths else 0)

    def closeEvent(self, event):
        for i in range(self.tabs.count()):
            self.tabs.setCurrentIndex(i)
            if not self.maybe_save(self.tabs.widget(i)):
                event.ignore()
                return
        self.runner.stop()
        self.lsp.stop_all()
        self.save_session()
        event.accept()

    def goto_line(self):
        editor = self.current()
        if editor is None:
            return
        from PyQt6.QtWidgets import QInputDialog
        n, ok = QInputDialog.getInt(self, tr("Go to line"), tr("Go to line"), editor.textCursor().blockNumber() + 1,
                                    1, max(1, editor.blockCount()))
        if ok:
            editor.goto_line(n)

    def zoom(self, step):
        self.font_size = DEFAULT_FONT if step == 0 else max(8, min(32, self.font_size + step))
        self.settings.setValue("font_size", self.font_size)
        for i in range(self.tabs.count()):
            self.tabs.widget(i).set_font_size(self.font_size)
        if self.split_view is not None:
            self.split_view.set_font_size(self.font_size)

    # ------------------------------------------------------------------ running
    def append_output(self, text, is_error):
        """Add program output: errors in red, the "> command" header dimmed, long folder paths shortened."""
        if self._strip_prefix:
            text = text.replace(self._strip_prefix, "")
        fmt = QTextCharFormat()
        if text.startswith("> "):
            fmt.setForeground(QColor(theme.DIM))
        elif is_error:
            fmt.setForeground(QColor(theme.ERROR))
        cursor = self.output.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(text, fmt)
        self.output.setTextCursor(cursor)
        self.output.ensureCursorVisible()

    # ------------------------------------------------------------------ palette, format, debugger
    def all_actions(self):
        found, seen = [], set()

        def walk(menu):
            for act in menu.actions():
                if act.menu() is not None:
                    walk(act.menu())
                elif act.text() and act.text() not in seen and act.isEnabled():
                    seen.add(act.text())
                    found.append(act)
        for top in self.menuBar().actions():
            if top.menu() is not None:
                walk(top.menu())
        return found

    def show_palette(self):
        act = palette.pick(self, palette.command_entries(self.all_actions()), tr("Type a command..."))
        if act is not None:
            act.trigger()

    def quick_open(self):
        folder = self.settings.value("folder", "")
        if not folder or not Path(folder).is_dir():
            return
        path = palette.pick(self, palette.file_entries(folder), tr("Type a file name..."))
        if path:
            self.open_path(path)

    def format_current(self):
        editor = self.current()
        if editor is None or editor.isReadOnly():
            return
        new, how = formatter.format_text(editor.toPlainText(), editor.language, editor.path)
        if editor.replace_all_text(new):
            self.statusBar().showMessage(tr("Formatted with {tool}").format(tool=how), 6000)
        else:
            self.statusBar().showMessage(tr("Already formatted ({tool})").format(tool=how), 4000)

    # ---- run arguments, tests, packages, recent files, view options
    def run_args(self, path):
        try:
            return json.loads(self.settings.value("run_args", "{}", type=str)).get(str(path), "")
        except ValueError:
            return ""

    def edit_run_args(self):
        editor = self.current()
        if editor is None or not editor.path:
            self.statusBar().showMessage(tr("Save the file first to run it."), 5000)
            return
        text, ok = QInputDialog.getText(self, tr("Run arguments..."), tr("Arguments for {name}").format(name=Path(editor.path).name),
                                        text=self.run_args(editor.path))
        if ok:
            self.set_run_args(editor.path, text.strip())

    def set_run_args(self, path, text):
        try:
            data = json.loads(self.settings.value("run_args", "{}", type=str))
        except ValueError:
            data = {}
        if text:
            data[str(path)] = text
        else:
            data.pop(str(path), None)
        self.settings.setValue("run_args", json.dumps(data))

    def run_tests(self):
        folder = self.settings.value("folder", "")
        found = testrun.detect(folder) if folder and Path(folder).is_dir() else None
        if found is None:
            self.set_card(tr("No tests found in this folder."), "warn")
            return None
        for i in range(self.tabs.count()):           # test what is on screen: save open files first
            if self.tabs.widget(i).path and self.tabs.widget(i).document().isModified():
                self.save(self.tabs.widget(i))
        command, name = found
        self.show_terminal()
        self.terminal.set_cwd(folder)
        self.terminal.write(f"> {command}\n")
        self.terminal.run_command(command)
        self.statusBar().showMessage(tr("Running tests with {tool}...").format(tool=name), 6000)
        return command

    def install_package(self):
        python = runner.find_python()
        if python is None:
            self.offer_install("python")
            return
        name, ok = QInputDialog.getText(self, tr("Install Python package..."), tr("Package name (for example requests)"))
        name = name.strip()
        if not ok or not name:
            return
        if not re.fullmatch(r"[A-Za-z0-9_.\-\[\],=<>!~ ]+", name):
            self.statusBar().showMessage(tr("That is not a valid package name."), 6000)
            return
        self.show_terminal()
        command = f'"{python}" -m pip install {name}'
        self.terminal.write(f"> {command}\n")
        self.terminal.run_command(command)

    def toggle_format_on_save(self):
        self.settings.setValue("format_on_save", self.act_format_on_save.isChecked())

    def toggle_wrap(self):
        on = self.act_wrap.isChecked()
        self.settings.setValue("wrap", on)
        for i in range(self.tabs.count()):
            self.apply_wrap(self.tabs.widget(i))
        if self.split_view is not None:
            self.apply_wrap(self.split_view)

    # ---- language servers
    def lsp_attach(self, editor):
        """Start (or reuse) the language server for this file's language; nothing happens when none is installed."""
        if editor.path:
            self.lsp.attach(editor, self.settings.value("folder", "") or str(Path(editor.path).parent))

    def toggle_lsp(self):
        self.lsp.enabled = self.act_lsp.isChecked()
        self.settings.setValue("lsp", self.lsp.enabled)
        if self.lsp.enabled:
            for i in range(self.tabs.count()):
                self.lsp_attach(self.tabs.widget(i))
        else:
            self.lsp.stop_all()
            for i in range(self.tabs.count()):
                self.tabs.widget(i).set_diagnostics([])
        self.update_status()

    # ---- split view: the same file in a second pane (edits show up in both, each pane has its own cursor and scroll position)
    def toggle_split(self):
        if self.split_view is not None:
            self.close_split()
            return
        source = self.current()
        if source is None:
            self.act_split.setChecked(False)
            return
        view = CodeEditor()
        view.setDocument(source.document())
        view.highlighter = source.highlighter          # the colours come from the first view's highlighter
        view.path = source.path
        view.set_font_size(self.font_size)
        self.apply_wrap(view)
        self.split_view, self.split_source = view, source
        self.splitter.addWidget(view)
        total = max(2, self.splitter.width())
        self.splitter.setSizes([total // 2, total // 2])
        self.act_split.setChecked(True)
        view.setFocus()

    def close_split(self):
        view = self.split_view
        if view is None:
            return
        self.split_view = self.split_source = None
        view.hide()
        view.setParent(None)
        view.deleteLater()
        self.act_split.setChecked(False)

    # ---- which Python runs the programs: a virtual environment of the project, or another interpreter
    def _python_choices(self):
        try:
            return json.loads(self.settings.value("pythons", "{}"))
        except ValueError:
            return {}

    def apply_python_choice(self, folder):
        """Use the Python chosen for this folder, else the project's own virtual environment, else the automatic one."""
        chosen = self._python_choices().get(str(folder))
        if not chosen or not Path(chosen).exists():
            found = venvs.project_venvs(folder, depth=0)
            chosen = found[0][1] if found else None
        runner.set_python(chosen)
        self.update_status()
        return chosen

    def choose_python(self):
        folder = self.settings.value("folder", "")
        entries = [(tr("Automatic"), "")] + [(f"{label}    {path}" if label != path else path, path)
                                             for label, path in venvs.choices(folder)]
        path = palette.pick(self, entries, tr("Pick the Python to run with..."))
        if path is None:
            return
        choices = self._python_choices()
        choices[str(folder)] = path
        self.settings.setValue("pythons", json.dumps(choices))
        runner.set_python(path or None)
        if not path:
            self.apply_python_choice(folder)
        self.update_status()
        self.statusBar().showMessage(tr("Python: {path}").format(path=runner.find_python() or "-"), 6000)

    def apply_wrap(self, editor):
        mode = QPlainTextEdit.LineWrapMode.WidgetWidth if self.act_wrap.isChecked() else QPlainTextEdit.LineWrapMode.NoWrap
        editor.setLineWrapMode(mode)

    def remember_recent(self, path):
        recent = [p for p in self.settings.value("recent", [], type=list) if p != path]
        self.settings.setValue("recent", ([path] + recent)[:12])

    def fill_recent(self):
        self.recent_menu.clear()
        shown = [p for p in self.settings.value("recent", [], type=list) if Path(str(p)).is_file()]
        for p in shown:
            self.recent_menu.addAction(self._action(Path(str(p)).name, lambda _=False, path=str(p): self.open_path(path)))
        self.recent_menu.setEnabled(bool(shown))

    def debug_current(self):
        editor = self.current()
        if editor is None or self.runner.is_running():
            return
        if editor.language != "python":
            self.debug_dap(editor)                  # other languages: a debug adapter (lldb-dap, gdb, js-debug)
            return
        if not editor.path:
            if not self.save_as(editor):
                return
        elif editor.document().isModified():
            if not self.save(editor):
                return
        if runner.find_python() is None:
            self.offer_install("python")
            return
        self.card.hide()
        self.install_button.hide()
        self.output.clear()
        self.variables.clear()
        self._strip_prefix = str(Path(editor.path).resolve().parent) + os.sep
        self.debugging = True
        self._dbg_state = "init"
        self._dbg_buf = ""
        self._dbg_editor = editor
        self.run_editor = editor
        self.act_run.setEnabled(False)
        self.act_debug.setEnabled(False)
        self.act_stop.setEnabled(True)
        self.show_dock(self.variables_dock)
        self.output_dock.raise_()
        self.stdin.setFocus()
        self.runner.start(editor.path, debug=True, args=self.run_args(editor.path))

    def debug_command(self, command):
        if self.dap is not None and self.dap.running:
            self.dap_command(command)
            return
        if self.debugging and self.runner.is_running():
            self.runner.send(command)

    def _set_stepping(self, on):
        for a in (self.act_step_over, self.act_step_into, self.act_step_out, self.act_continue):
            a.setEnabled(on)

    def on_output(self, text, is_error):
        """Program output. While debugging, pdb's own chatter is read here: where it stopped and the variables."""
        if not self.debugging or is_error:
            self.append_output(text, is_error)
            return
        self._dbg_buf += text
        if debugger.VARS_MARK in self._dbg_buf and "\n" not in self._dbg_buf.split(debugger.VARS_MARK, 1)[1]:
            return                                  # the variables line is still arriving
        chunk, self._dbg_buf = self._dbg_buf, ""
        visible, variables = debugger.split_output(chunk)
        if variables is not None:
            self.show_variables(variables)
        if visible.strip():
            self.append_output(visible, False)
        if "The program finished" in chunk or "The program exited" in chunk:
            self.runner.send("q")
            return
        stop = debugger.last_stop(chunk)
        if stop:
            self.debug_stopped(*stop)
        elif self._dbg_state == "init" and "(Pdb)" in chunk:
            self.debug_stopped(None, None)

    def debug_stopped(self, path, line):
        editor = self._dbg_editor
        if self._dbg_state == "init":
            self._dbg_state = "running"
            commands = debugger.breakpoint_commands(editor.path, editor.breakpoints) if editor is not None else []
            if commands:                                # run to the first breakpoint instead of waiting at line 1
                for command in commands:
                    self.runner.send(command)
                self.runner.send("c")
                return
        self._set_stepping(True)
        if path and os.path.exists(path):
            target = self.open_path(path)
            if target is not None:
                self.clear_debug_marks()
                target.show_debug_line(line)
        self.runner.send(debugger.VARS_COMMAND)

    def clear_debug_marks(self):
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if ed.debug_line:
                ed.show_debug_line(None)

    def show_variables(self, variables):
        self.variables.clear()
        for name, value in sorted(variables.items()):
            self.variables.addTopLevelItem(QTreeWidgetItem([name, value]))
        self.variables.resizeColumnToContents(0)

    def end_debug(self):
        self.debugging = False
        self._dbg_state = None
        self._dbg_buf = ""
        self._set_stepping(False)
        self.act_debug.setEnabled(True)
        self.clear_debug_marks()

    def run_current(self):
        editor = self.current()
        if editor is None or self.runner.is_running():
            return
        if not editor.path:
            if not self.save_as(editor):
                return
        elif editor.document().isModified():
            if not self.save(editor):
                return
        path = editor.path
        self.card.hide()
        self.ask_button.hide()
        editor.clear_error()
        self.output.clear()
        self._strip_prefix = str(Path(path).resolve().parent) + os.sep
        if not runner.runnable(path):
            self.append_output(tr("Cannot run this kind of file: {name}").format(name=Path(path).name) + "\n", True)
            return
        tool = runner.missing_tool(path)
        if tool:                                   # maybe it was installed after we started: look at the fresh PATH
            runner.refresh_path()
            runner.forget_tools()
            tool = runner.missing_tool(path)
        if tool:
            self.offer_install(tool)
            return
        self.install_button.hide()
        self.run_editor = editor
        self.act_run.setEnabled(False)
        self.act_stop.setEnabled(True)
        self.stdin.setFocus()
        self.runner.start(path, args=self.run_args(path))

    def offer_install(self, tool):
        """A needed program is missing: explain, and offer a button that installs it (Windows) or copies the command."""
        command = runner.install_command(tool)
        auto = runner.can_auto_install(tool)
        self.set_card("⚠ " + tr("{tool} is not installed.").format(tool=tool) + "\n"
                      + (tr("Press the button to install it, then press Run again.") if auto
                         else tr("Install it with: {hint}").format(hint=command)), "warn")
        self.install_button.setText(tr("Install {tool}").format(tool=tool) if auto else tr("Copy command"))
        self._missing = (tool, command, auto)
        self.install_button.show()

    def install_tool(self):
        if not self._missing:
            return
        tool, command, auto = self._missing
        if auto:
            self.show_terminal()
            self.terminal.write(f"> {command}\n")
            self.terminal.run_command(command)
            self.statusBar().showMessage(tr("Installing {tool}... press Run again when it has finished.").format(tool=tool), 15000)
        else:
            QApplication.clipboard().setText(command)
            self.statusBar().showMessage(tr("Command copied. Paste it in a terminal."), 8000)

    def send_input(self):
        text = self.stdin.text()
        self.stdin.clear()
        self.append_output(text + "\n", False)
        self.runner.send(text)

    def on_finished(self, code, errors, stopped):
        self.act_run.setEnabled(True)
        self.act_stop.setEnabled(False)
        if self.debugging:
            self.end_debug()
            self.append_output("\n" + tr("Debugger closed") + "\n", False)
            return
        if stopped:
            self.append_output("\n" + tr("Stopped") + "\n", False)
            return
        if code == 0:
            self.append_output("\n✔ " + tr("Done") + "\n", False)
            return
        self.append_output(f"\n✘ {tr('Finished with errors')} (exit {code})\n", True)
        editor = getattr(self, "run_editor", None)
        if editor is not None and self.act_learn.isChecked():
            self.show_explanation(editor, errors)
        elif self.act_ai.isChecked():
            self.last_explained = (editor, errors)
            self.ask_button.show()

    def show_explanation(self, editor, errors):
        result = explain.explain(editor.language, errors, is_dutch())
        self.last_explained = (editor, errors)
        if result is None:
            if self.act_ai.isChecked():
                self.ask_button.show()
            return
        where = f" – {tr('Line {n}').format(n=result.line)}" if result.line else ""
        self.set_card(f"<b>{html.escape(tr('What went wrong'))}: {html.escape(result.title)}{where}</b><br>"
                      + html.escape(result.text).replace("\n", "<br>"), "error", rich=True)
        if result.line:
            editor.mark_error(result.line, result.word)
        if self.act_ai.isChecked():
            self.ask_button.show()

    # ------------------------------------------------------------------ settings and AI
    def toggle_learn(self):
        on = self.act_learn.isChecked()
        self.settings.setValue("learn", on)
        if not on:
            self.card.hide()

    def toggle_light(self):
        self.set_theme("light" if self.act_light.isChecked() else "dark")

    def show_exercises(self):
        from .exercises_ui import ExercisesDialog
        ExercisesDialog(self).exec()

    def toggle_ai(self):
        self.settings.setValue("ai", self.act_ai.isChecked())
        if not self.act_ai.isChecked():
            self.ask_button.hide()

    def ask_ai(self):
        if not self.act_ai.isChecked():
            self.set_card(tr("The AI helper is off. Turn it on in the Help menu. It runs on this computer through Ollama."), "warn")
            return
        if not self.last_explained or self.ai_thread is not None:
            return
        editor, errors = self.last_explained
        prompt = ai.build_prompt(editor.language or "text", editor.toPlainText(), errors, is_dutch())
        self.set_card(tr("Thinking..."))
        self.ai_thread = ai.AskThread(prompt, self)
        self.ai_thread.answer.connect(lambda t: self._ai_done(t))
        self.ai_thread.failed.connect(lambda: self._ai_done(tr("Could not reach the local AI service (Ollama).")))
        self.ai_thread.start()

    def _ai_done(self, text):
        self.set_card(text)
        self.ai_thread = None

    def update_status(self, *_):
        editor = self.current()
        if editor is None:
            self.statusBar().clearMessage()
            return
        c = editor.textCursor()
        lang = editor.language or "text"
        errors, warnings = editor.diagnostic_counts()
        server = self.lsp.status(editor)
        env = runner.chosen_python()
        self.statusBar().showMessage(f"{tr('Line {n}').format(n=c.blockNumber() + 1)}, {c.positionInBlock() + 1}   |   {lang}"
                                     + (f"   |   {server}  ✗{errors} ⚠{warnings}" if server else "")
                                     + (("   |   " + Path(env).parent.parent.name) if env and lang == "python" else "")
                                     + ("   |   " + tr("Learn mode") if self.act_learn.isChecked() else ""))

    def about(self):
        QMessageBox.information(self, "ByteBell Code " + __version__,
                                tr("ByteBell Code: a simple, friendly code editor.\nEverything runs on your own computer."))


def crash_log_path():
    from PyQt6.QtCore import QStandardPaths
    folder = os.environ.get("BYTEBELLCODE_SETTINGS_DIR")
    if folder:
        return Path(folder) / "crash.log"
    base = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppDataLocation)
    return Path(base or Path.home() / ".bytebellcode") / "crash.log"


def install_crash_log():
    """An unexpected error writes a crash log (no personal data) and shows where it is, instead of vanishing silently."""
    import datetime
    import traceback

    def hook(kind, value, tb):
        text = "".join(traceback.format_exception(kind, value, tb))
        path = crash_log_path()
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            with open(path, "a", encoding="utf-8") as f:
                f.write(f"--- ByteBell Code {__version__} {datetime.datetime.now():%Y-%m-%d %H:%M:%S}\n{text}\n")
        except OSError:
            pass
        sys.__excepthook__(kind, value, tb)
        if QApplication.instance() is not None:
            QMessageBox.critical(None, "ByteBell Code", tr("Something went wrong inside ByteBell Code.") + "\n\n"
                                 + tr("Details were saved in: {path}").format(path=path) + "\n\n" + text.strip().splitlines()[-1])

    sys.excepthook = hook


def _icon():
    from PyQt6.QtGui import QIcon
    path = Path(__file__).parent / "assets" / "icon.png"
    return QIcon(str(path)) if path.exists() else QIcon()


def _screenshot_when_ready(window, path, wait_for_run):
    """For tests and CI: save a picture of the window once it has settled (and the program has finished), then quit."""
    from PyQt6.QtCore import QTimer
    state = {"ticks": 0, "started": False}
    timer = QTimer(window)

    def tick():
        state["ticks"] += 1
        if window.runner.is_running():
            state["started"] = True
        settled = state["ticks"] >= 6 and not window.runner.is_running() and (state["started"] or not wait_for_run)
        if settled or state["ticks"] > 150:
            for _ in range(3):
                QApplication.processEvents()
            window.grab().save(path)
            timer.stop()
            window.close()
            QApplication.quit()

    timer.timeout.connect(tick)
    timer.start(200)


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    if "--version" in argv:
        print("ByteBell Code " + __version__)
        return 0
    shot, run, targets = None, False, []
    it = iter(argv[1:])
    for arg in it:
        if arg == "--selftest":
            from . import selftest
            return selftest.main(next(it, "selftest.txt"))
        if arg == "--screenshot":
            shot = next(it, None)
        elif arg == "--run":
            run = True
        else:
            targets.append(arg)
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ByteBellSoftware.ByteBellCode")
        except (AttributeError, OSError):
            pass
    app = QApplication(argv[:1])
    app.setApplicationName("ByteBell Code")
    app.setWindowIcon(_icon())
    saved = make_settings()
    theme.set_mode(saved.value("theme", "light" if saved.value("light", False, type=bool) else "dark", type=str))
    app.setStyleSheet(theme.stylesheet())
    install_crash_log()
    window = MainWindow()
    for arg in targets:
        if Path(arg).is_dir():
            window.set_folder(str(Path(arg).resolve()))
        elif Path(arg).exists():
            window.open_path(arg)
            window.set_folder(str(Path(arg).resolve().parent))
    window.show()
    window.show_whatsnew()
    window.check_updates()
    if run:
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(400, window.run_current)
    if shot:
        _screenshot_when_ready(window, shot, run)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

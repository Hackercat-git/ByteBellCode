"""ByteBell Code main window: tabs, file tree, run button, output panel and Learn mode."""
import html
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QDir, QSettings, Qt
from PyQt6.QtGui import QAction, QFileSystemModel, QKeySequence
from PyQt6.QtWidgets import (QApplication, QDockWidget, QFileDialog, QLabel, QLineEdit, QMainWindow,
                             QMessageBox, QPlainTextEdit, QPushButton, QTabWidget, QToolBar, QTreeView, QVBoxLayout,
                             QWidget)

from . import __version__, ai, explain, runner, theme
from .editor import DEFAULT_FONT, CodeEditor
from .findbar import FindBar
from .highlight import language_for
from .i18n import is_dutch, tr

EXAMPLES = Path(__file__).parent / "examples"


def make_settings():
    """Settings store. BYTEBELLCODE_SETTINGS_DIR (used by the tests) puts an ini file there instead of the registry/config dir."""
    folder = os.environ.get("BYTEBELLCODE_SETTINGS_DIR")
    if folder:
        return QSettings(str(Path(folder) / "bytebellcode.ini"), QSettings.Format.IniFormat)
    return QSettings("ByteBellSoftware", "ByteBellCode")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.settings = make_settings()
        self.setWindowTitle("ByteBell Code")
        self.resize(1180, 760)
        self.runner = runner.Runner(self)
        self.runner.output.connect(self.append_output)
        self.runner.finished.connect(self.on_finished)
        self.ai_thread = None
        self.last_explained = None

        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setMovable(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self.update_status)
        self.font_size = self.settings.value("font_size", DEFAULT_FONT, type=int)
        self.findbar = FindBar(self.current)
        center = QWidget()
        column = QVBoxLayout(center)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self.tabs, 1)
        column.addWidget(self.findbar)
        self.setCentralWidget(center)

        self._build_tree()
        self._build_output()
        self._build_actions()
        self.statusBar().showMessage("")

        folder = self.settings.value("folder", str(Path.home()))
        self.set_folder(folder if Path(folder).is_dir() else str(Path.home()))
        self.resizeDocks([self.output_dock], [290], Qt.Orientation.Vertical)
        self.resizeDocks([self.tree_dock], [230], Qt.Orientation.Horizontal)
        self.restore_session()

    # ------------------------------------------------------------------ construction
    def _build_tree(self):
        self.model = QFileSystemModel()
        self.model.setFilter(QDir.Filter.AllDirs | QDir.Filter.Files | QDir.Filter.NoDotAndDotDot)
        self.tree = QTreeView()
        self.tree.setModel(self.model)
        for col in (1, 2, 3):
            self.tree.hideColumn(col)
        self.tree.setHeaderHidden(True)
        self.tree.doubleClicked.connect(lambda idx: self.open_path(self.model.filePath(idx))
                                        if not self.model.isDir(idx) else None)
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
        self.stdin = QLineEdit()
        self.stdin.setPlaceholderText(tr("Type here to answer the program, then press Enter"))
        self.stdin.returnPressed.connect(self.send_input)
        lay.addWidget(self.card)
        lay.addWidget(self.ask_button)
        lay.addWidget(self.output, 1)
        lay.addWidget(self.stdin)
        dock = QDockWidget(tr("Output"))
        dock.setWidget(box)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
        self.output_dock = dock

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

        bar = self.menuBar()
        m = bar.addMenu(tr("File"))
        for a in (self.act_new, self.act_open, self.act_folder, self.act_save, self.act_save_as, self.act_quit):
            m.addAction(a)
        m = bar.addMenu(tr("Edit"))
        for a in (self.act_find, self.act_replace, self.act_goto):
            m.addAction(a)
        m = bar.addMenu(tr("Run"))
        m.addAction(self.act_run)
        m.addAction(self.act_stop)
        m = bar.addMenu(tr("View"))
        m.addAction(self.act_learn)
        for a in (self.act_bigger, self.act_smaller, self.act_reset_zoom):
            m.addAction(a)
        self.addAction(self.act_bigger2)
        m.addSeparator()
        m.addAction(self.tree_dock.toggleViewAction())
        m.addAction(self.output_dock.toggleViewAction())
        m = bar.addMenu(tr("Help"))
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
        tb.addSeparator()
        tb.addAction(self.act_learn)
        run_btn = tb.widgetForAction(self.act_run)
        if run_btn is not None:
            run_btn.setObjectName("run")
            run_btn.setText("▶ " + tr("Run"))
            run_btn.setToolTip("F5")
        self.act_run.setText("▶ " + tr("Run"))

    # ------------------------------------------------------------------ tabs and files
    def current(self):
        return self.tabs.currentWidget()

    def tab_title(self, editor):
        name = Path(editor.path).name if editor.path else tr("Untitled")
        return name + (" •" if editor.document().isModified() else "")

    def refresh_title(self, editor):
        i = self.tabs.indexOf(editor)
        if i >= 0:
            self.tabs.setTabText(i, self.tab_title(editor))
            self.tabs.setTabToolTip(i, editor.path or "")

    def add_editor(self, editor):
        editor.set_font_size(self.font_size)
        editor.document().modificationChanged.connect(lambda _m, e=editor: self.refresh_title(e))
        editor.cursorPositionChanged.connect(self.update_status)
        i = self.tabs.addTab(editor, self.tab_title(editor))
        self.tabs.setCurrentIndex(i)
        editor.setFocus()
        return editor

    def new_file(self):
        return self.add_editor(CodeEditor())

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
        self.tree.setRootIndex(self.model.index(folder))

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
            editor.save(path)
        except OSError as e:
            QMessageBox.warning(self, "ByteBell Code", tr("Could not save {name}: {err}").format(name=Path(path).name, err=e))
            return False
        self.refresh_title(editor)
        self.update_status()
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
            self.tabs.removeTab(index)
            if self.tabs.count() == 0:
                self.new_file()

    def restore_session(self):
        paths = self.settings.value("session", [], type=list)
        index = self.settings.value("session_index", 0, type=int)
        for p in paths:
            if Path(str(p)).is_file():
                self.open_path(p)
        if self.tabs.count() == 0:
            self.new_file()
        elif 0 <= index < self.tabs.count():
            self.tabs.setCurrentIndex(index)

    def save_session(self):
        paths = [self.tabs.widget(i).path for i in range(self.tabs.count()) if self.tabs.widget(i).path]
        current = self.current()
        self.settings.setValue("session", paths)
        self.settings.setValue("session_index", paths.index(current.path) if current is not None and current.path in paths else 0)

    def closeEvent(self, event):
        for i in range(self.tabs.count()):
            self.tabs.setCurrentIndex(i)
            if not self.maybe_save(self.tabs.widget(i)):
                event.ignore()
                return
        self.runner.stop()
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

    # ------------------------------------------------------------------ running
    def append_output(self, text, is_error):
        cursor = self.output.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        self.output.setTextCursor(cursor)
        self.output.insertPlainText(text)
        self.output.ensureCursorVisible()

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
        if not runner.runnable(path):
            self.append_output(tr("Cannot run this kind of file: {name}").format(name=Path(path).name) + "\n", True)
            return
        tool = runner.missing_tool(path)
        if tool:
            hint = runner.install_hint(tool)
            self.append_output(tr("{tool} is not installed. Install it with: {hint}").format(tool=tool, hint=hint) + "\n", True)
            return
        self.run_editor = editor
        self.act_run.setEnabled(False)
        self.act_stop.setEnabled(True)
        self.stdin.setFocus()
        self.runner.start(path)

    def send_input(self):
        text = self.stdin.text()
        self.stdin.clear()
        self.append_output(text + "\n", False)
        self.runner.send(text)

    def on_finished(self, code, errors, stopped):
        self.act_run.setEnabled(True)
        self.act_stop.setEnabled(False)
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
        self.card.setText(f"<b>{html.escape(tr('What went wrong'))}: {html.escape(result.title)}{where}</b><br>"
                          f"{html.escape(result.text)}")
        self.card.show()
        if result.line:
            editor.mark_error(result.line)
        if self.act_ai.isChecked():
            self.ask_button.show()

    # ------------------------------------------------------------------ settings and AI
    def toggle_learn(self):
        on = self.act_learn.isChecked()
        self.settings.setValue("learn", on)
        if not on:
            self.card.hide()

    def toggle_ai(self):
        self.settings.setValue("ai", self.act_ai.isChecked())
        if not self.act_ai.isChecked():
            self.ask_button.hide()

    def ask_ai(self):
        if not self.act_ai.isChecked():
            self.card.setText(html.escape(tr("The AI helper is off. Turn it on in the Help menu. It runs on this computer through Ollama.")))
            self.card.show()
            return
        if not self.last_explained or self.ai_thread is not None:
            return
        editor, errors = self.last_explained
        prompt = ai.build_prompt(editor.language or "text", editor.toPlainText(), errors, is_dutch())
        self.card.setText(html.escape(tr("Thinking...")))
        self.card.show()
        self.ai_thread = ai.AskThread(prompt, self)
        self.ai_thread.answer.connect(lambda t: self._ai_done(t))
        self.ai_thread.failed.connect(lambda: self._ai_done(tr("Could not reach the local AI service (Ollama).")))
        self.ai_thread.start()

    def _ai_done(self, text):
        self.card.setText(html.escape(text).replace("\n", "<br>"))
        self.ai_thread = None

    def update_status(self, *_):
        editor = self.current()
        if editor is None:
            self.statusBar().clearMessage()
            return
        c = editor.textCursor()
        lang = editor.language or "text"
        self.statusBar().showMessage(f"{tr('Line {n}').format(n=c.blockNumber() + 1)}, {c.positionInBlock() + 1}   |   {lang}"
                                     + ("   |   " + tr("Learn mode") if self.act_learn.isChecked() else ""))

    def about(self):
        QMessageBox.information(self, "ByteBell Code " + __version__,
                                tr("ByteBell Code: a simple, friendly code editor.\nEverything runs on your own computer."))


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
    app.setStyleSheet(theme.stylesheet())
    window = MainWindow()
    for arg in targets:
        if Path(arg).is_dir():
            window.set_folder(str(Path(arg).resolve()))
        elif Path(arg).exists():
            window.open_path(arg)
    window.show()
    if run:
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(400, window.run_current)
    if shot:
        _screenshot_when_ready(window, shot, run)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

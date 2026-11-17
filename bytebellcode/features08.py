"""Features added in 0.8 as a mixin for the main window: local history, F1 docs, hex editor, disassembly, CTF decoder,
lessons, the debug adapter debugger (any language), remote files over SSH and the update check."""
import html
import tempfile
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QObject, Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QApplication, QDialog, QFileDialog, QHBoxLayout, QInputDialog, QListWidget, QMessageBox, QPlainTextEdit,
                             QPushButton, QTreeWidgetItem, QVBoxLayout)

from . import dap, disasm, docs, history, remote, updater
from .ctfdecode import DecoderPanel
from .hexview import HexPanel
from .i18n import tr


class _Bridge(QObject):
    """Lets a worker thread hand a result to the window thread."""
    update_result = pyqtSignal(str, str, str)


class HistoryDialog(QDialog):
    def __init__(self, window, editor):
        super().__init__(window)
        self.window, self.editor = window, editor
        self.setWindowTitle(tr("Local history") + " - " + Path(editor.path).name)
        self.resize(820, 480)
        now_text = editor.toPlainText()
        self.items = history.versions(editor.path)
        self.list = QListWidget()
        self.list.setMaximumWidth(280)
        for stamp, copy in self.items:
            self.list.addItem(history.label(stamp, now_text, history.read(copy)))
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.restore_button = QPushButton(tr("Restore this version"))
        self.restore_button.setEnabled(False)
        right = QVBoxLayout()
        right.addWidget(self.preview, 1)
        right.addWidget(self.restore_button)
        row = QHBoxLayout(self)
        row.addWidget(self.list)
        row.addLayout(right, 1)
        self.list.currentRowChanged.connect(self.show_version)
        self.restore_button.clicked.connect(self.restore)
        if self.items:
            self.list.setCurrentRow(0)

    def show_version(self, row):
        ok = 0 <= row < len(self.items)
        self.restore_button.setEnabled(ok)
        self.preview.setPlainText(history.read(self.items[row][1]) if ok else "")

    def restore(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.items):
            self.editor.replace_all_text(history.read(self.items[row][1]))      # one undo step: Ctrl+Z brings today's text back
            self.accept()


class Features08Mixin:
    def _build_features08(self):
        a = self._action
        self.act_local_history = a(tr("Local history..."), self.show_history)
        self.act_docs = a(tr("Documentation for word under cursor"), self.show_docs, "F1")
        self.act_hex_editor = a(tr("Open in hex editor..."), self.open_hex_editor)
        self.act_disasm = a(tr("Disassemble program..."), self.show_disassembly)
        self.act_lessons = a(tr("Lessons..."), self.show_lessons)
        self.act_dap = a(tr("Debug with debug adapter"), self.debug_dap, "Alt+F6")
        self.act_remote = a(tr("Open remote file (SSH)..."), self.open_remote)
        self.act_update = a(tr("Check for updates"), lambda: self.check_updates(True))
        self.act_auto_update = a(tr("Check for updates every week"), self.toggle_auto_update, checkable=True)
        self.act_auto_update.setChecked(self.settings.value("auto_update", False, type=bool))

        self._menu("File").insertAction(self.act_open, self.act_remote)
        self._menu("Edit").addAction(self.act_local_history)
        tools = self._menu("Tools")
        tools.addAction(self.act_hex_editor)
        tools.addAction(self.act_disasm)
        run_menu = self._menu("Run")
        run_menu.addAction(self.act_dap)
        help_menu = self._menu("Help")
        help_menu.addAction(self.act_docs)
        help_menu.addAction(self.act_lessons)
        help_menu.addAction(self.act_update)
        help_menu.addAction(self.act_auto_update)

        self.hex_panel = HexPanel(self)
        self.hex_dock = self._tab_dock(tr("Hex"), self.hex_panel)
        self.decoder_panel = DecoderPanel(self)
        self.decoder_dock = self._tab_dock(tr("Decoder"), self.decoder_panel)
        view_menu = self._menu("View")
        view_menu.addAction(self.hex_dock.toggleViewAction())
        view_menu.addAction(self.decoder_dock.toggleViewAction())
        self.output_dock.raise_()

        self.dap = None
        self.bridge = _Bridge()
        self.bridge.update_result.connect(self._update_result)
        self.act_stop.triggered.connect(self.dap_stop)

    # ------------------------------------------------------------------ after every save (history, remote upload)
    def after_save(self, editor):
        if editor.path and not editor.isReadOnly():
            history.snapshot(editor.path, editor.toPlainText())
        target = getattr(editor, "remote", None)
        if target:
            try:
                remote.write(target[0], target[1], editor.toPlainText())
                self.statusBar().showMessage(tr("Uploaded to {host}").format(host=target[0]), 5000)
            except remote.RemoteError as e:
                self.set_card(tr("Could not upload to {host}: {err}").format(host=target[0], err=e), "error")

    def show_history(self, editor=None):
        editor = editor or self.current()
        if editor is None or not editor.path:
            return None
        if not history.versions(editor.path):
            self.statusBar().showMessage(tr("No saved versions yet. Every save keeps one."), 5000)
            return None
        dialog = HistoryDialog(self, editor)
        self.history_dialog = dialog
        dialog.exec()
        return dialog

    # ------------------------------------------------------------------ F1 docs
    def show_docs(self, word=None):
        editor = self.current()
        if editor is None:
            return None
        if word is None:
            cursor = editor.textCursor()
            word = cursor.selectedText().strip() or docs.word_at(cursor.block().text(), cursor.positionInBlock())
        found = docs.lookup(word, editor.language)
        if not found:
            self.statusBar().showMessage(tr("No documentation found for '{word}'.").format(word=word), 5000)
            return None
        title, text = found
        self.set_card("<b>" + html.escape(title) + "</b><br><pre style='margin:0'>" + html.escape(text) + "</pre>", "info", rich=True)
        self.output_dock.raise_()
        return found

    # ------------------------------------------------------------------ hex editor and disassembly
    def open_hex_editor(self, path=None):
        if path is None:
            current = self.current()
            start = current.path if current is not None and current.path else self.settings.value("folder", str(Path.home()))
            path, _ = QFileDialog.getOpenFileName(self, tr("Open in hex editor..."), start)
        if not path:
            return None
        try:
            self.hex_panel.open_file(path)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, "ByteBell Code", str(e))
            return None
        self.show_dock(self.hex_dock)
        return path

    def show_disassembly(self, path=None, function=None):
        tool = disasm.find_tool()
        if tool is None:
            self.set_card(tr("No disassembler found. Install binutils (objdump) or radare2."), "warn")
            return None
        if path is None:
            path, _ = QFileDialog.getOpenFileName(self, tr("Disassemble program..."), self.settings.value("folder", str(Path.home())))
        if not path:
            return None
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            text = disasm.run(path, function, tool=tool)
        except (OSError, RuntimeError) as e:
            self.set_card(tr("Could not disassemble: {err}").format(err=e), "error")
            return None
        finally:
            QApplication.restoreOverrideCursor()
        return self._show_text_tab(Path(path).name + " (asm)", text)

    # ------------------------------------------------------------------ lessons
    def show_lessons(self):
        from .lessons import LessonsDialog
        dialog = LessonsDialog(self)
        self.lessons_dialog = dialog
        dialog.exec()

    # ------------------------------------------------------------------ debug adapter (any language)
    def debug_dap(self, editor=None, adapter=None):
        """Debug the current file with a debug adapter: Python (debugpy), C/C++/Rust (lldb-dap, gdb), JavaScript.
        Python without debugpy keeps using the built-in debugger (F6)."""
        editor = editor or self.current()
        if editor is None or not editor.path or (self.dap is not None and self.dap.running):
            return False
        if editor.document().isModified() and not self.save(editor):
            return False
        language = dap.language_of(editor.path)
        if language is None:
            self.set_card(tr("No debugger for this kind of file."), "warn")
            return False
        program = editor.path
        if language in ("c", "cpp"):
            program, error = dap.compile_native(editor.path, Path(tempfile.gettempdir()) / "bytebellcode-debug")
            if program is None:
                self.set_card(error, "error")
                return False
        argv = adapter or dap.find_adapter(language)
        if argv is None:
            self.set_card(dap.explain_missing(language), "warn")
            return False
        self.output.clear()
        self.variables.clear()
        session = dap.DapSession(argv, self)
        session.stopped.connect(self._dap_stopped)
        session.output.connect(lambda text: self.append_output(text, False))
        session.variables_ready.connect(self._dap_variables)
        session.ended.connect(self._dap_ended)
        session.failed.connect(lambda err: self.set_card(err, "error"))
        self.dap = session
        self._set_stepping(False)
        self.show_dock(self.variables_dock)
        self.output_dock.raise_()
        self.act_stop.setEnabled(True)
        self.run_editor = editor
        session.evaluated.connect(lambda expression, value: self.watch_panel.set_values({expression: value}))
        return session.debug(language, program, {editor.path: editor.breakpoints}, cwd=Path(editor.path).parent,
                             args=self.run_args(editor.path) if hasattr(self, "run_args") else None,
                             conditions={editor.path: editor.breakpoint_conditions})

    def dap_command(self, command):
        """Maps the pdb keys the step actions send (n, s, r, c) onto the adapter."""
        session = self.dap
        if session is None or not session.running:
            return False
        {"n": session.step_over, "s": session.step_in, "r": session.step_out, "c": session.resume}.get(command, lambda: None)()
        self._set_stepping(False)
        return True

    def dap_stop(self):
        if self.dap is not None:
            self.dap.stop()

    def _dap_stopped(self, path, line, _reason):
        self._set_stepping(True)
        if path and Path(path).exists():
            target = self.open_path(path)
            if target is not None:
                self.clear_debug_marks()
                target.show_debug_line(line)

    def _dap_variables(self, items):
        self.variables.clear()
        for name, value in items:
            self.variables.addTopLevelItem(QTreeWidgetItem([name, value]))
        self.variables.resizeColumnToContents(0)
        for expression in self.watch_expressions():
            self.dap.evaluate(expression)

    def _dap_ended(self):
        self._set_stepping(False)
        self.clear_debug_marks()
        self.act_stop.setEnabled(False)
        self.append_output("\n" + tr("The program finished") + "\n", False)

    # ------------------------------------------------------------------ remote files
    def open_remote(self, host=None, path=None):
        if not remote.available():
            self.set_card(tr("ssh is not installed. On Windows turn on 'OpenSSH Client' in Optional features."), "warn")
            return None
        if host is None:
            host, ok = QInputDialog.getText(self, tr("Open remote file (SSH)..."), tr("Server (user@host or a name from ~/.ssh/config)"),
                                            text=self.settings.value("last_ssh_host", ""))
            if not ok or not host.strip():
                return None
            host = host.strip()
        if path is None:
            path = self._pick_remote_file(host)
            if not path:
                return None
        try:
            text = remote.read(host, path)
        except remote.RemoteError as e:
            self.set_card(tr("Could not open {path} on {host}: {err}").format(path=path, host=host, err=e), "error")
            return None
        self.settings.setValue("last_ssh_host", host)
        local = remote.cache_path(host, path)
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_text(text, encoding="utf-8", newline="\n")
        editor = self.open_path(local)
        if editor is not None:
            editor.remote = (host, path)                 # saving also uploads
            self.statusBar().showMessage(tr("Editing {path} on {host}: saving uploads it.").format(path=path, host=host), 8000)
        return editor

    def _pick_remote_file(self, host):
        """A small browser: double-click folders, pick a file."""
        cwd = "."
        while True:
            try:
                cwd, entries = remote.listing(host, cwd)
            except remote.RemoteError as e:
                self.set_card(tr("Could not connect to {host}: {err}").format(host=host, err=e), "error")
                return None
            names = [".. (up)"] + [(n + "/" if d else n) for n, d in entries]
            choice, ok = QInputDialog.getItem(self, host + ":" + cwd, tr("Pick a file or folder"), names, 0, False)
            if not ok:
                return None
            if choice.startswith(".."):
                cwd = cwd.rsplit("/", 1)[0] or "/"
            elif choice.endswith("/"):
                cwd = cwd.rstrip("/") + "/" + choice[:-1]
            else:
                return cwd.rstrip("/") + "/" + choice

    # ------------------------------------------------------------------ updates
    def toggle_auto_update(self):
        self.settings.setValue("auto_update", self.act_auto_update.isChecked())

    def check_updates(self, manual=False):
        """manual: always ask and always say the result. Automatic (weekly, only when turned on) stays silent unless there is news."""
        if not manual:
            if not self.settings.value("auto_update", False, type=bool) or not updater.due(float(self.settings.value("last_update_check", 0) or 0)):
                return False
        self.settings.setValue("last_update_check", time.time())

        def work():
            status, tag, link = updater.check()
            if manual or status == "newer":
                self.bridge.update_result.emit(status, tag, link)
        threading.Thread(target=work, daemon=True).start()
        return True

    def _update_result(self, status, tag, link):
        if status == "newer":
            self.set_card(tr("Version {v} is available.").format(v=tag) + f' <a href="{html.escape(link)}">{html.escape(tr("Open the download page"))}</a>',
                          "info", rich=True)
            self.card.setOpenExternalLinks(True)
        elif status == "current":
            self.statusBar().showMessage(tr("You have the latest version."), 6000)
        else:
            self.set_card(tr("Could not check for updates ({why}). You can look yourself: {url}").format(why=tag, url=link), "warn")


__all__ = ["Features08Mixin", "HistoryDialog", "QDesktopServices", "QUrl"]

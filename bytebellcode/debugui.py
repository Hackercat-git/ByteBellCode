"""The Python debugger (pdb) in the main window, as a mixin: start, step, read where it stopped and show the variables.
Moved out of app.py in 0.9 to keep that file smaller. The pure helpers are in debugger.py; the debug adapter (other languages) is in features08.py."""
import os
from pathlib import Path

from PyQt6.QtWidgets import QTreeWidgetItem

from . import debugger, runner


class DebugMixin:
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
            commands = debugger.breakpoint_commands(editor.path, editor.breakpoints, editor.breakpoint_conditions) if editor is not None else []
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
        self.runner.send(debugger.vars_command(self.watch_expressions()))

    def clear_debug_marks(self):
        for i in range(self.tabs.count()):
            ed = self.tabs.widget(i)
            if ed.debug_line:
                ed.show_debug_line(None)

    def show_variables(self, variables):
        variables = self.route_watches(variables)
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

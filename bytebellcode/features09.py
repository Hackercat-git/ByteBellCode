"""Features added in 0.9 as a mixin for the main window: explain this line, lesson tips under Learn mode errors, breakpoint conditions,
watch expressions, and opening very big files in the background."""
import html
import os
from pathlib import Path

from PyQt6.QtWidgets import (QHBoxLayout, QInputDialog, QLineEdit, QListWidget, QPushButton, QVBoxLayout, QWidget)

from . import lessons, lineexplain
from .editor import CodeEditor
from .i18n import is_dutch, tr

ASYNC_SIZE = 8 * 1024 * 1024        # bytes: a file bigger than this is read in the background


class WatchPanel(QWidget):
    """Expressions that are evaluated every time the debugger stops (x * 2, len(items), player.health ...)."""
    def __init__(self):
        super().__init__()
        self.expressions = []
        self.values = {}
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(tr("Type an expression and press Enter"))
        self.list = QListWidget()
        self.remove_button = QPushButton(tr("Remove"))
        row = QHBoxLayout()
        row.addWidget(self.edit, 1)
        row.addWidget(self.remove_button)
        box = QVBoxLayout(self)
        box.addLayout(row)
        box.addWidget(self.list, 1)
        self.edit.returnPressed.connect(self.add_from_edit)
        self.remove_button.clicked.connect(self.remove_selected)

    def add(self, expression):
        expression = expression.strip()
        if expression and expression not in self.expressions:
            self.expressions.append(expression)
            self.redraw()

    def add_from_edit(self):
        self.add(self.edit.text())
        self.edit.clear()

    def remove_selected(self):
        row = self.list.currentRow()
        if 0 <= row < len(self.expressions):
            self.values.pop(self.expressions.pop(row), None)
            self.redraw()

    def set_values(self, values):
        self.values.update(values)
        self.redraw()

    def clear_values(self):
        self.values.clear()
        self.redraw()

    def redraw(self):
        self.list.clear()
        for expression in self.expressions:
            self.list.addItem(f"{expression} = {self.values.get(expression, '...')}")


class Features09Mixin:
    def _build_features09(self):
        a = self._action
        self.act_explain_line = a(tr("Explain this line"), self.explain_line, "Ctrl+Shift+E")
        self.act_bp_condition = a(tr("Breakpoint condition..."), self.edit_breakpoint_condition, "Shift+F9")
        self._menu("Help").addAction(self.act_explain_line)
        self._menu("Run").addAction(self.act_bp_condition)
        self.watch_panel = WatchPanel()
        self.watch_dock = self._tab_dock(tr("Watch"), self.watch_panel)
        self._menu("View").addAction(self.watch_dock.toggleViewAction())
        self.output_dock.raise_()

    # ------------------------------------------------------------------ explain this line
    def explain_line(self, language=None, text=None, dutch=None):
        """Help > Explain this line: what the line under the cursor (or every selected line) does, in plain words."""
        editor = self.current()
        if editor is None and text is None:
            return None
        language = language or editor.language
        dutch = is_dutch() if dutch is None else dutch
        if text is None:
            cursor = editor.textCursor()
            lines = cursor.selection().toPlainText().split("\n") if cursor.hasSelection() else [cursor.block().text()]
        else:
            lines = text.split("\n")
        found = lineexplain.explain_block(language, lines, dutch)
        if not found:
            self.statusBar().showMessage(tr("No explanation for this line yet."), 5000)
            return None
        body = "<br><br>".join(f"<code>{html.escape(line)}</code><br>{html.escape(info)}" for line, info in found[:12])
        self.set_card("<b>" + html.escape(tr("What this does")) + "</b><br>" + body, "info", rich=True)
        return found

    # ------------------------------------------------------------------ Learn mode: a lesson that helps
    def lesson_tip(self, error_title):
        """Html to put under an error explanation: which lesson explains this kind of mistake. '' when there is none."""
        found = lessons.lesson_for_error(error_title)
        if found is None:
            return ""
        number, lesson = found
        title = lesson.title_nl if is_dutch() else lesson.title
        return "<br><br><i>" + html.escape(tr("Tip: Help > Lessons, {title}").format(title=title)) + "</i>" if number else ""

    # ------------------------------------------------------------------ breakpoints with a condition, and watches
    def edit_breakpoint_condition(self, condition=None, line=None):
        """Run > Breakpoint condition...: the breakpoint on the cursor line only stops when the expression is true."""
        editor = self.current()
        if editor is None:
            return False
        line = line or editor.textCursor().blockNumber() + 1
        if condition is None:
            condition, ok = QInputDialog.getText(self, tr("Breakpoint condition..."), tr("Stop only when this is true (empty: always)"),
                                                 text=editor.breakpoint_conditions.get(line, ""))
            if not ok:
                return False
        editor.set_breakpoint_condition(line, condition)
        return True

    def watch_expressions(self):
        return list(self.watch_panel.expressions)

    def route_watches(self, variables):
        """Splits what pdb sent back: watch values (keys that start with @) go to the Watch panel, the rest are variables."""
        watches = {k[1:]: v for k, v in variables.items() if k.startswith("@")}
        if watches:
            self.watch_panel.set_values(watches)
        return {k: v for k, v in variables.items() if not k.startswith("@")}

    # ------------------------------------------------------------------ very big files
    def open_big(self, path):
        """Open a file in the background: the tab is there at once, the text arrives while the window stays usable."""
        editor = CodeEditor()
        name = Path(path).name
        cur = self.current()
        if cur is not None and cur.path is None and not cur.document().isModified() and not cur.toPlainText():
            self.tabs.removeTab(self.tabs.indexOf(cur))
        loader = editor.load_async(path, lambda ed, ok: self._big_done(ed, ok, name))
        loader.progress.connect(lambda read, total: self.statusBar().showMessage(
            tr("Loading {name}: {pct}%").format(name=name, pct=int(100 * read / max(1, total)))))
        self.remember_recent(str(Path(path).resolve()))
        return self.add_editor(editor)

    def _big_done(self, editor, ok, name):
        self.refresh_title(editor)
        self.update_status()
        if ok:
            self.statusBar().showMessage(tr("{name} is loaded (no colours: the file is very big).").format(name=name), 8000)
        else:
            self.set_card(tr("Could not read {name}.").format(name=name), "error")

    def is_big_file(self, path):
        try:
            return os.path.getsize(path) > ASYNC_SIZE
        except OSError:
            return False

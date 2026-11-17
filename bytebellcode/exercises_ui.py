"""Exercises dialog: pick an exercise, open its starter file in the editor, press Check."""
import html
from pathlib import Path

from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from . import exercises, runner
from .i18n import is_dutch, tr


def exercise_dir():
    return Path.home() / "ByteBell Code" / "exercises"


class ExercisesDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(tr("Exercises"))
        self.resize(760, 480)
        self.done = set(window.settings.value("exercises_done", [], type=list))
        self.list = QListWidget()
        self.list.setMaximumWidth(260)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextFormat(self.text.textFormat().RichText)
        self.text.setStyleSheet("padding: 8px;")
        self.result = QLabel()
        self.result.setObjectName("card")
        self.result.setWordWrap(True)
        self.result.hide()
        self.open_button = QPushButton(tr("Open exercise"))
        self.check_button = QPushButton(tr("Check my answer"))
        self.next_button = QPushButton(tr("Next exercise"))
        for ex in exercises.EXERCISES:
            self.list.addItem(QListWidgetItem(self._label(ex)))
        self.list.currentRowChanged.connect(self.show_exercise)
        self.open_button.clicked.connect(self.open_exercise)
        self.check_button.clicked.connect(self.check_answer)
        self.next_button.clicked.connect(self.go_next)
        right = QVBoxLayout()
        right.addWidget(self.text, 1)
        right.addWidget(self.result)
        buttons = QHBoxLayout()
        buttons.addWidget(self.open_button)
        buttons.addWidget(self.check_button)
        buttons.addWidget(self.next_button)
        right.addLayout(buttons)
        row = QHBoxLayout(self)
        row.addWidget(self.list)
        row.addLayout(right, 1)
        self.list.setCurrentRow(0)

    def _title(self, ex):
        return ex.title_nl if is_dutch() else ex.title

    def _label(self, ex):
        return ("✔ " if ex.id in self.done else "○ ") + self._title(ex)

    def go_next(self):
        """The first exercise after this one that is not done yet (or just the next one)."""
        start = self.list.currentRow() + 1
        order = list(range(start, len(exercises.EXERCISES))) + list(range(0, start))
        target = next((i for i in order if exercises.EXERCISES[i].id not in self.done), None)
        if target is None:
            target = min(start, len(exercises.EXERCISES) - 1)
        self.list.setCurrentRow(target)

    def current(self):
        row = self.list.currentRow()
        return exercises.EXERCISES[row] if 0 <= row < len(exercises.EXERCISES) else None

    def show_exercise(self, _row):
        ex = self.current()
        self.result.hide()
        if ex:
            body = html.escape(ex.text_nl if is_dutch() else ex.text).replace("\n", "<br>")
            self.text.setText(f"<h3>{html.escape(self._title(ex))}</h3>{body}")

    def open_exercise(self):
        ex = self.current()
        if ex:
            path = exercises.prepare(ex, exercise_dir())
            self.window.open_path(path)

    def check_answer(self):
        ex = self.current()
        if not ex:
            return
        path = exercises.prepare(ex, exercise_dir())
        editor = self.window.open_path(path)
        if editor is not None:
            self.window.save(editor)   # always check what is on screen
        tool = exercises.TOOL_NAMES[ex.lang]
        python = runner.find_python() if ex.lang == "python" else exercises.interpreter(ex)
        if python is None:
            self.show_result(tr("{tool} is not installed. Install it with: {hint}").format(tool=tool, hint=runner.install_hint(tool)), False)
            return
        ok, results = exercises.check(ex, path, python)
        if ok:
            self.done.add(ex.id)
            self.window.settings.setValue("exercises_done", sorted(self.done))
            self.list.item(self.list.currentRow()).setText(self._label(ex))
            self.show_result("✔ " + tr("Correct! All {n} tests passed.").format(n=len(results)), True)
            return
        bad = next(r for r in results if not r["ok"])
        lines = [tr("Not yet: {a} of {b} tests passed.").format(a=sum(r["ok"] for r in results), b=len(results))]
        if bad["input"]:
            lines.append(tr("With input") + ": " + bad["input"].strip().replace("\n", " , "))
        lines.append(tr("Expected") + ": " + exercises.normalize(bad["expected"]).replace("\n", " / "))
        lines.append(tr("Your program printed") + ": " + (exercises.normalize(bad["got"]).replace("\n", " / ") or "-"))
        if bad["error"]:
            lines.append(bad["error"].splitlines()[-1])
        self.show_result("\n".join(lines), False)

    def show_result(self, text, ok):
        self.result.setText(html.escape(text).replace("\n", "<br>"))
        self.result.show()

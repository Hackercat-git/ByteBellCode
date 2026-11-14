"""Find and replace bar that sits under the editor tabs (Ctrl+F to find, Ctrl+H to replace, Esc to close)."""
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QCheckBox, QGridLayout, QLabel, QLineEdit, QPushButton, QWidget

from .i18n import tr


class _Field(QLineEdit):
    """A line edit that closes the bar on Escape."""

    def __init__(self, bar):
        super().__init__()
        self.bar = bar

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.bar.close_bar()
            return
        super().keyPressEvent(event)


class FindBar(QWidget):
    def __init__(self, get_editor, parent=None):
        super().__init__(parent)
        self.get_editor = get_editor
        self.find_field = _Field(self)
        self.find_field.setPlaceholderText(tr("Find"))
        self.replace_field = _Field(self)
        self.replace_field.setPlaceholderText(tr("Replace"))
        self.case = QCheckBox(tr("Match case"))
        self.status = QLabel("")
        self.status.setObjectName("sub")
        self.prev_button = QPushButton(tr("Previous"))
        self.next_button = QPushButton(tr("Next"))
        self.replace_button = QPushButton(tr("Replace"))
        self.all_button = QPushButton(tr("Replace all"))
        close = QPushButton("✕")
        close.setFixedWidth(34)
        grid = QGridLayout(self)
        grid.setContentsMargins(6, 4, 6, 4)
        grid.addWidget(self.find_field, 0, 0)
        grid.addWidget(self.prev_button, 0, 1)
        grid.addWidget(self.next_button, 0, 2)
        grid.addWidget(self.case, 0, 3)
        grid.addWidget(self.status, 0, 4)
        grid.addWidget(close, 0, 5)
        grid.addWidget(self.replace_field, 1, 0)
        grid.addWidget(self.replace_button, 1, 1)
        grid.addWidget(self.all_button, 1, 2)
        grid.setColumnStretch(0, 1)
        self.find_field.returnPressed.connect(self.find_next)
        self.find_field.textChanged.connect(self.update_count)
        self.case.toggled.connect(self.update_count)
        self.next_button.clicked.connect(self.find_next)
        self.prev_button.clicked.connect(self.find_prev)
        self.replace_button.clicked.connect(self.replace_one)
        self.all_button.clicked.connect(self.replace_all)
        close.clicked.connect(self.close_bar)
        self.hide()

    def show_bar(self, replace=False):
        editor = self.get_editor()
        if editor is not None and editor.textCursor().hasSelection():
            selected = editor.textCursor().selectedText()
            if " " not in selected:
                self.find_field.setText(selected)
        for w in (self.replace_field, self.replace_button, self.all_button):
            w.setVisible(replace)
        self.show()
        self.find_field.setFocus()
        self.find_field.selectAll()
        self.update_count()

    def close_bar(self):
        self.hide()
        editor = self.get_editor()
        if editor is not None:
            editor.setFocus()

    def update_count(self, *_):
        editor, text = self.get_editor(), self.find_field.text()
        if editor is None or not text:
            self.status.setText("")
            return
        n = editor.count_matches(text, self.case.isChecked())
        self.status.setText(tr("{n} matches").format(n=n) if n else tr("No matches"))

    def find_next(self):
        editor = self.get_editor()
        if editor is not None:
            editor.find_text(self.find_field.text(), True, self.case.isChecked())

    def find_prev(self):
        editor = self.get_editor()
        if editor is not None:
            editor.find_text(self.find_field.text(), False, self.case.isChecked())

    def replace_one(self):
        editor = self.get_editor()
        if editor is not None:
            editor.replace_current(self.find_field.text(), self.replace_field.text(), self.case.isChecked())
            self.update_count()

    def replace_all(self):
        editor = self.get_editor()
        if editor is None:
            return
        n = editor.replace_all(self.find_field.text(), self.replace_field.text(), self.case.isChecked())
        self.status.setText(tr("{n} replaced").format(n=n))

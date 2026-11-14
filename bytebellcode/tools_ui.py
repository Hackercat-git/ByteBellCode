"""Tools dialog (Tools menu): encode/decode helpers, fed from the selection in the editor."""
from PyQt6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout

from . import tools
from .i18n import tr


class ToolsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(tr("Security tools"))
        self.resize(720, 520)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText(tr("Input"))
        self.output = QPlainTextEdit()
        self.output.setPlaceholderText(tr("Result"))
        self.output.setReadOnly(True)
        self.output.setProperty("code", True)
        self.input.setProperty("code", True)
        self.combo = QComboBox()
        for tool_id, label, _fn, _key in tools.TOOLS:
            self.combo.addItem(label, tool_id)
        self.key = QLineEdit()
        self.key.setPlaceholderText(tr("Key"))
        self.status = QLabel("")
        self.status.setObjectName("sub")
        self.run_button = QPushButton(tr("Run"))
        self.insert_button = QPushButton(tr("Insert result in editor"))
        top = QHBoxLayout()
        top.addWidget(self.combo, 2)
        top.addWidget(self.key, 1)
        top.addWidget(self.run_button)
        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.insert_button)
        box = QVBoxLayout(self)
        box.addLayout(top)
        box.addWidget(self.input, 1)
        box.addWidget(self.output, 1)
        box.addLayout(bottom)
        self.combo.currentIndexChanged.connect(self.update_key)
        self.run_button.clicked.connect(self.run)
        self.insert_button.clicked.connect(self.insert)
        editor = window.current()
        if editor is not None and editor.textCursor().hasSelection():
            self.input.setPlainText(editor.textCursor().selectedText().replace(" ", "\n"))
        self.update_key()

    def update_key(self):
        needs_key = tools.BY_ID[self.combo.currentData()][3]
        self.key.setVisible(needs_key)

    def run(self):
        try:
            self.output.setPlainText(tools.apply(self.combo.currentData(), self.input.toPlainText(), self.key.text()))
            self.status.setText("")
        except tools.ToolError as e:
            self.output.clear()
            self.status.setText(tr(str(e)))

    def insert(self):
        editor = self.window.current()
        if editor is not None and self.output.toPlainText():
            editor.insertPlainText(self.output.toPlainText())

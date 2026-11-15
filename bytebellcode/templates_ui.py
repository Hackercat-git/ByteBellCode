"""New project dialog: pick a template, a name and a place."""
import html
from pathlib import Path

from PyQt6.QtWidgets import (QDialog, QDialogButtonBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
                             QPushButton, QVBoxLayout)

from . import templates
from .i18n import is_dutch, tr


class NewProjectDialog(QDialog):
    def __init__(self, window, location):
        super().__init__(window)
        self.setWindowTitle(tr("New project"))
        self.resize(720, 440)
        self.list = QListWidget()
        self.list.setMaximumWidth(280)
        for t in templates.TEMPLATES:
            item = QListWidgetItem(t.title_nl if is_dutch() else t.title)
            item.setData(256, t.id)
            self.list.addItem(item)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.name = QLineEdit()
        self.name.setPlaceholderText(tr("Project name"))
        self.place = QLineEdit(location)
        browse = QPushButton(tr("Browse..."))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.ok = buttons.button(QDialogButtonBox.StandardButton.Ok)
        self.ok.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.place, 1)
        row.addWidget(browse)
        right = QVBoxLayout()
        right.addWidget(self.text, 1)
        right.addWidget(QLabel(tr("Name")))
        right.addWidget(self.name)
        right.addWidget(QLabel(tr("Location")))
        right.addLayout(row)
        right.addWidget(buttons)
        outer = QHBoxLayout(self)
        outer.addWidget(self.list)
        outer.addLayout(right, 1)
        self.list.currentRowChanged.connect(self.show_template)
        self.name.textChanged.connect(self.check)
        browse.clicked.connect(self.browse)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        self.list.setCurrentRow(0)

    @property
    def template_id(self):
        item = self.list.currentItem()
        return item.data(256) if item else None

    @property
    def location(self):
        return self.place.text().strip()

    def show_template(self, _row):
        t = templates.BY_ID.get(self.template_id)
        if t:
            self.text.setText("<h3>" + html.escape(t.title_nl if is_dutch() else t.title) + "</h3>"
                              + html.escape(t.text_nl if is_dutch() else t.text) + "<br><br><i>"
                              + html.escape(", ".join(t.files)) + "</i>")
        self.check()

    def check(self, *_):
        self.ok.setEnabled(bool(templates.safe_name(self.name.text())) and self.template_id is not None)

    def browse(self):
        folder = QFileDialog.getExistingDirectory(self, tr("Location"), self.place.text() or str(Path.home()))
        if folder:
            self.place.setText(folder)

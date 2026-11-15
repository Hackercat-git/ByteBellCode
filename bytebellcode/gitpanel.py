"""Git panel: changed files, diff, stage/unstage, commit. There is deliberately no push button: where code goes is
decided by you in a terminal (some projects have several remotes with rules about which one to use)."""
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit,
                             QPushButton, QVBoxLayout, QWidget)

from . import secrets_scan
from .i18n import tr

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def available():
    return shutil.which("git") is not None


def run_git(repo, *args, timeout=30, input_text=None):
    """(return code, stdout, stderr). Never raises for a failing git; a missing git gives code 127."""
    try:
        if input_text is not None:          # bytes in, so Windows does not turn the \n of a patch into \r\n
            out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, timeout=timeout, creationflags=NO_WINDOW,
                                 input=input_text.encode("utf-8"))
            return out.returncode, out.stdout.decode("utf-8", "replace"), out.stderr.decode("utf-8", "replace")
        out = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                             errors="replace", timeout=timeout, creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as e:
        return 127, "", str(e)
    return out.returncode, out.stdout, out.stderr


def find_repo(path):
    """The folder that holds .git for a file or folder, or None."""
    p = Path(path).resolve()
    for folder in [p, *p.parents]:
        if (folder / ".git").exists():
            return folder
    return None


def status(repo):
    """[(index letter, worktree letter, path)] for every changed file."""
    rc, out, _ = run_git(repo, "status", "--porcelain=v1", "-z", "--untracked-files=all")
    if rc != 0:
        return []
    items, parts, i = [], out.split("\0"), 0
    while i < len(parts):
        entry = parts[i]
        i += 1
        if len(entry) < 4:
            continue
        x, y, path = entry[0], entry[1], entry[3:]
        if x in "RC":
            i += 1                      # the original name follows as a separate item
        items.append((x, y, path))
    return items


def branch(repo):
    rc, out, _ = run_git(repo, "rev-parse", "--abbrev-ref", "HEAD")
    if rc == 0:
        return out.strip()
    rc, out, _ = run_git(repo, "symbolic-ref", "--short", "HEAD")      # fresh repo without commits
    return out.strip() or "?"


def diff(repo, path, untracked=False):
    if untracked:
        try:
            return (Path(repo) / path).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            return str(e)
    rc, out, err = run_git(repo, "diff", "HEAD", "--", path)
    if rc != 0:                                             # no HEAD yet: show what is staged
        rc, out, err = run_git(repo, "diff", "--cached", "--", path)
    return out or err


HUNK_RE = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_diff(text):
    """(header lines, hunks). A hunk is {"head": "@@ ... @@", "new": (start, count), "lines": [...]}."""
    header, hunks, current = [], [], None
    for line in text.splitlines():
        m = HUNK_RE.match(line)
        if m:
            current = {"head": line, "new": (int(m.group(3)), int(m.group(4)) if m.group(4) is not None else 1), "lines": []}
            hunks.append(current)
        elif current is None:
            header.append(line)
        else:
            current["lines"].append(line)
    return header, hunks


def new_line_at(text, row):
    """The line number in the new file for line `row` (0-based) of a diff text, or None for the header."""
    number = None                                    # line number in the new file of the next line of the diff
    for i, line in enumerate(text.splitlines()):
        m = HUNK_RE.match(line)
        if m:
            number = int(m.group(3))
        if i == row:
            return number
        if number is not None and not m and not line.startswith(("-", "\\")):
            number += 1
    return None


def hunk_at(hunks, new_line):
    """The hunk that covers this line of the new file (a removed block counts for the line where it was), or None."""
    for h in hunks:
        start, count = h["new"]
        if start <= new_line < start + max(count, 1):
            return h
    return None


def change_hunk(repo, path, new_line, staging=True):
    """Stage (or unstage) the single change around new_line of path. Returns (ok, text)."""
    args = ("diff", "--no-color", "--", path) if staging else ("diff", "--cached", "--no-color", "--", path)
    rc, out, err = run_git(repo, *args)
    if rc != 0 or not out.strip():
        return False, err.strip() or "no changes to pick from"
    header, hunks = parse_diff(out)
    hunk = hunk_at(hunks, new_line)
    if hunk is None:
        return False, "this change is not in the working copy" if staging else "this change is not staged"
    patch = "\n".join(header + [hunk["head"]] + hunk["lines"]) + "\n"
    cmd = ["apply", "--cached", "--recount"] + ([] if staging else ["--reverse"]) + ["-"]
    rc, out, err = run_git(repo, *cmd, input_text=patch)
    return rc == 0, (err or out).strip()


def stage(repo, paths):
    return run_git(repo, "add", "--", *paths)[0] == 0


def unstage(repo, paths):
    rc = run_git(repo, "restore", "--staged", "--", *paths)[0]
    if rc != 0:                                             # before the first commit there is no HEAD to restore from
        rc = run_git(repo, "rm", "--cached", "-q", "--", *paths)[0]
    return rc == 0


def staged_files(repo):
    rc, out, _ = run_git(repo, "diff", "--cached", "--name-only", "-z")
    return [p for p in out.split("\0") if p] if rc == 0 else []


def commit(repo, message):
    """(ok, text). The message is exactly what the user typed: nothing is added to it."""
    message = message.strip()
    if not message:
        return False, "empty message"
    rc, out, err = run_git(repo, "commit", "-m", message)
    return rc == 0, (out or err).strip()


class GitPanel(QWidget):
    refreshed = pyqtSignal()           # the status was read again (after a commit, stage, checkout)

    def __init__(self, window):
        super().__init__()
        self.window = window
        self.repo = None
        self.branch_label = QLabel(tr("No Git folder"))
        self.branch_label.setObjectName("sub")
        self.refresh_button = QPushButton(tr("Refresh"))
        self.files = QListWidget()
        self.files.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        self.diff_view = QPlainTextEdit()
        self.diff_view.setProperty("code", True)
        self.diff_view.setReadOnly(True)
        self.message = QLineEdit()
        self.message.setPlaceholderText(tr("Commit message"))
        self.stage_button = QPushButton(tr("Stage"))
        self.unstage_button = QPushButton(tr("Unstage"))
        self.commit_button = QPushButton(tr("Commit"))
        self.stage_hunk_button = QPushButton(tr("Stage this change"))
        self.stage_hunk_button.setToolTip(tr("Click a line in the diff on the right, then press this to stage only that change"))
        self.unstage_hunk_button = QPushButton(tr("Unstage this change"))
        top = QHBoxLayout()
        top.addWidget(self.branch_label, 1)
        top.addWidget(self.refresh_button)
        left = QVBoxLayout()
        left.addLayout(top)
        left.addWidget(self.files, 1)
        row = QHBoxLayout()
        row.addWidget(self.stage_button)
        row.addWidget(self.unstage_button)
        left.addLayout(row)
        hunk_row = QHBoxLayout()
        hunk_row.addWidget(self.stage_hunk_button)
        hunk_row.addWidget(self.unstage_hunk_button)
        left.addLayout(hunk_row)
        commit_row = QHBoxLayout()
        commit_row.addWidget(self.message, 1)
        commit_row.addWidget(self.commit_button)
        left.addLayout(commit_row)
        box = QHBoxLayout(self)
        box.addLayout(left, 2)
        box.addWidget(self.diff_view, 3)
        self.refresh_button.clicked.connect(self.refresh)
        self.files.currentItemChanged.connect(self.show_diff)
        self.files.itemDoubleClicked.connect(self.open_selected)
        self.stage_button.clicked.connect(lambda: self.change(stage))
        self.unstage_button.clicked.connect(lambda: self.change(unstage))
        self.commit_button.clicked.connect(self.do_commit)
        self.message.returnPressed.connect(self.do_commit)
        self.stage_hunk_button.clicked.connect(lambda: self.change_one(True))
        self.unstage_hunk_button.clicked.connect(lambda: self.change_one(False))

    def set_repo(self, path):
        repo = find_repo(path) if path and available() else None
        if repo != self.repo:
            self.repo = repo
            self.refresh()

    def refresh(self):
        self.files.clear()
        self.diff_view.clear()
        self.refreshed.emit()
        if self.repo is None:
            self.branch_label.setText(tr("No Git folder") if available() else tr("Git is not installed"))
            return
        self.branch_label.setText(f"{self.repo.name}  •  {branch(self.repo)}")
        for x, y, path in status(self.repo):
            item = QListWidgetItem(f"{x}{y}  {path}")
            item.setData(256, (x, y, path))
            self.files.addItem(item)

    def _selected(self):
        return [i.data(256) for i in self.files.selectedItems()]

    def show_diff(self, item, _previous=None):
        if item is None or self.repo is None:
            return
        x, y, path = item.data(256)
        self.diff_view.setPlainText(diff(self.repo, path, untracked=(x, y) == ("?", "?")))

    def open_selected(self, item):
        if self.repo is not None:
            self.window.open_path(self.repo / item.data(256)[2])

    def change(self, action):
        paths = [p for _x, _y, p in self._selected()]
        if self.repo is not None and paths:
            action(self.repo, paths)
            self.refresh()

    def change_one(self, staging):
        """Stage or unstage only the change (hunk) under the cursor in the diff view."""
        item = self.files.currentItem()
        if item is None or self.repo is None:
            return False
        x, y, path = item.data(256)
        line = new_line_at(self.diff_view.toPlainText(), self.diff_view.textCursor().blockNumber())
        if (x, y) == ("?", "?") or line is None:
            self.diff_view.appendPlainText("\n" + tr("Click a line inside a change in the diff first. New files: use Stage."))
            return False
        ok, text = change_hunk(self.repo, path, line, staging)
        row = self.files.currentRow()
        self.refresh()
        if not ok:
            self.diff_view.setPlainText(text)
        elif self.files.count():
            self.files.setCurrentRow(min(row, self.files.count() - 1))
        return ok

    def do_commit(self):
        if self.repo is None:
            return None
        message = self.message.text()
        if not message.strip():
            self.diff_view.setPlainText(tr("Write a commit message first."))
            return None
        files = staged_files(self.repo)
        if not files:
            self.diff_view.setPlainText(tr("Nothing is staged. Select files and press Stage."))
            return None
        risky = secrets_scan.risky_filenames(files)
        if risky:
            ask = QMessageBox.warning(self, "ByteBell Code",
                                      tr("These files look like secrets (passwords, keys):") + "\n\n" + "\n".join(risky)
                                      + "\n\n" + tr("Commit anyway?"),
                                      QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                      QMessageBox.StandardButton.No)
            if ask != QMessageBox.StandardButton.Yes:
                return False
        ok, text = commit(self.repo, message)
        self.diff_view.setPlainText(text)
        if ok:
            self.message.clear()
        self.refresh()
        return ok

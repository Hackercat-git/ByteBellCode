"""ByteBell look: black background, cyan accent (the accent follows ByteBellOS brand.conf when present)."""
from pathlib import Path

BRAND_FILE = Path("/usr/share/bytebellos/brand.conf")

BG = "#000000"
PANEL = "#0D1112"
BORDER = "#1E272B"
FG = "#EDF2F4"
DIM = "#8D99AE"
ERROR = "#FF5370"

SYNTAX = {
    "keyword": "#00E5FF",
    "string": "#A5D6A7",
    "comment": "#6B7B84",
    "number": "#FFB74D",
    "function": "#82AAFF",
    "decorator": "#C792EA",
}


def accent():
    try:
        for line in BRAND_FILE.read_text().splitlines():
            if line.startswith("ACCENT_A="):
                return line.partition("=")[2].strip().strip('"')
    except OSError:
        pass
    return "#00E5FF"


def stylesheet():
    a = accent()
    return f"""
        QWidget {{ background: {BG}; color: {FG}; font-family: 'Inter', 'Segoe UI', sans-serif; font-size: 14px; }}
        QMainWindow::separator {{ background: {BORDER}; width: 1px; height: 1px; }}
        QPlainTextEdit, QLineEdit, QTreeView, QTextBrowser {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; }}
        QPlainTextEdit[code="true"] {{ font-family: 'JetBrains Mono', 'Cascadia Mono', 'DejaVu Sans Mono', monospace; font-size: 14px; border-radius: 0; }}
        QLineEdit:focus {{ border-color: {a}; }}
        QToolBar {{ background: {BG}; border: none; spacing: 6px; padding: 4px; }}
        QToolButton {{ background: transparent; border-radius: 8px; padding: 6px 10px; }}
        QToolButton:hover {{ background: {PANEL}; }}
        QToolButton:checked {{ background: {BORDER}; color: {a}; }}
        QToolButton#run {{ background: {a}; color: #000000; font-weight: 700; padding: 6px 18px; }}
        QToolButton#run:disabled {{ background: {BORDER}; color: {DIM}; }}
        QMenuBar, QMenu {{ background: {BG}; }}
        QMenu {{ border: 1px solid {BORDER}; padding: 4px; }}
        QMenu::item:selected, QMenuBar::item:selected {{ background: {BORDER}; }}
        QTabWidget::pane {{ border: none; }}
        QTabBar::tab {{ background: {BG}; padding: 8px 14px; border: none; color: {DIM}; }}
        QTabBar::tab:selected {{ color: {a}; border-bottom: 2px solid {a}; }}
        QDockWidget::title {{ background: {BG}; padding: 6px; color: {DIM}; }}
        QPushButton {{ background: {a}; color: #000000; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; }}
        QPushButton:disabled {{ background: {BORDER}; color: {DIM}; }}
        QLabel#card {{ background: {PANEL}; border: 1px solid {a}; border-radius: 10px; padding: 10px; }}
        QStatusBar {{ color: {DIM}; }}
    """

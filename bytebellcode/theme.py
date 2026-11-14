"""ByteBell look. Dark (black, cyan accent) is the default; light is optional. set_mode() switches the module-level colours,
so code that reads theme.BG at paint time follows the change. The dark accent follows ByteBellOS brand.conf when present."""
from pathlib import Path

BRAND_FILE = Path("/usr/share/bytebellos/brand.conf")

DARK = {
    "BG": "#000000", "PANEL": "#0D1112", "BORDER": "#1E272B", "FG": "#EDF2F4", "DIM": "#8D99AE", "ERROR": "#FF5370",
    "CURRENT_LINE": "#0D1A1D", "ON_ACCENT": "#000000", "ACCENT": None,
    "SYNTAX": {"keyword": "#00E5FF", "string": "#A5D6A7", "comment": "#6B7B84", "number": "#FFB74D",
               "function": "#82AAFF", "decorator": "#C792EA"},
}
LIGHT = {
    "BG": "#FFFFFF", "PANEL": "#F3F5F7", "BORDER": "#D5DBE0", "FG": "#1B2328", "DIM": "#5F6B76", "ERROR": "#D32F2F",
    "CURRENT_LINE": "#EAF4F7", "ON_ACCENT": "#FFFFFF", "ACCENT": "#0086A8",
    "SYNTAX": {"keyword": "#006C84", "string": "#2E7D32", "comment": "#78909C", "number": "#E65100",
               "function": "#1565C0", "decorator": "#7B1FA2"},
}

MODE = "dark"
BG = PANEL = BORDER = FG = DIM = ERROR = CURRENT_LINE = ON_ACCENT = ""
SYNTAX = {}


def set_mode(mode):
    """Switch between "dark" and "light"."""
    global MODE, BG, PANEL, BORDER, FG, DIM, ERROR, CURRENT_LINE, ON_ACCENT, SYNTAX
    palette = LIGHT if mode == "light" else DARK
    MODE = "light" if mode == "light" else "dark"
    BG, PANEL, BORDER, FG, DIM, ERROR = (palette[k] for k in ("BG", "PANEL", "BORDER", "FG", "DIM", "ERROR"))
    CURRENT_LINE, ON_ACCENT, SYNTAX = palette["CURRENT_LINE"], palette["ON_ACCENT"], dict(palette["SYNTAX"])


set_mode("dark")


def accent():
    if MODE == "light":
        return LIGHT["ACCENT"]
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
        QPlainTextEdit, QLineEdit, QTreeView, QTextBrowser, QListWidget, QComboBox {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px; }}
        QPlainTextEdit[code="true"] {{ font-family: 'JetBrains Mono', 'Cascadia Mono', 'DejaVu Sans Mono', monospace; font-size: 14px; border-radius: 0; }}
        QLineEdit:focus {{ border-color: {a}; }}
        QToolBar {{ background: {BG}; border: none; spacing: 6px; padding: 4px; }}
        QToolButton {{ background: transparent; border-radius: 8px; padding: 6px 10px; }}
        QToolButton:hover {{ background: {PANEL}; }}
        QToolButton:checked {{ background: {BORDER}; color: {a}; }}
        QToolButton#run {{ background: {a}; color: {ON_ACCENT}; font-weight: 700; padding: 6px 18px; }}
        QToolButton#run:disabled {{ background: {BORDER}; color: {DIM}; }}
        QMenuBar, QMenu {{ background: {BG}; }}
        QMenu {{ border: 1px solid {BORDER}; padding: 4px; }}
        QMenu::item:selected, QMenuBar::item:selected {{ background: {BORDER}; }}
        QTabWidget::pane {{ border: none; }}
        QTabBar::tab {{ background: {BG}; padding: 8px 14px; border: none; color: {DIM}; }}
        QTabBar::tab:selected {{ color: {a}; border-bottom: 2px solid {a}; }}
        QDockWidget::title {{ background: {BG}; padding: 6px; color: {DIM}; }}
        QPushButton {{ background: {a}; color: {ON_ACCENT}; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; }}
        QPushButton:disabled {{ background: {BORDER}; color: {DIM}; }}
        QLabel#card {{ background: {PANEL}; border: 1px solid {a}; border-radius: 10px; padding: 10px; }}
        QLabel#sub {{ color: {DIM}; }}
        QListWidget::item:selected {{ background: {BORDER}; color: {a}; }}
        QStatusBar {{ color: {DIM}; }}
    """

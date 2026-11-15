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

CONTRAST = {
    "BG": "#000000", "PANEL": "#000000", "BORDER": "#FFFFFF", "FG": "#FFFFFF", "DIM": "#D0D0D0", "ERROR": "#FF6B6B",
    "CURRENT_LINE": "#1A1A1A", "ON_ACCENT": "#000000", "ACCENT": "#FFFF00",
    "SYNTAX": {"keyword": "#00FFFF", "string": "#7CFC00", "comment": "#B0B0B0", "number": "#FFA500",
               "function": "#8EC8FF", "decorator": "#FF80FF"},
}
WARM = {
    "BG": "#1C1814", "PANEL": "#26201A", "BORDER": "#3A3026", "FG": "#F1E6D6", "DIM": "#A3917C", "ERROR": "#FF7A59",
    "CURRENT_LINE": "#2C241C", "ON_ACCENT": "#1C1814", "ACCENT": "#F2A33A",
    "SYNTAX": {"keyword": "#F2A33A", "string": "#A8CC8C", "comment": "#8A7A66", "number": "#E5C07B",
               "function": "#7FB4CA", "decorator": "#D699B6"},
}
PALETTES = {"dark": DARK, "light": LIGHT, "contrast": CONTRAST, "warm": WARM}

MODE = "dark"
BG = PANEL = BORDER = FG = DIM = ERROR = CURRENT_LINE = ON_ACCENT = ""
SYNTAX = {}


def set_mode(mode):
    """Switch the colours: "dark" (default), "light", "contrast" (high contrast) or "warm" (brown dark)."""
    global MODE, BG, PANEL, BORDER, FG, DIM, ERROR, CURRENT_LINE, ON_ACCENT, SYNTAX
    MODE = mode if mode in PALETTES else "dark"
    palette = PALETTES[MODE]
    BG, PANEL, BORDER, FG, DIM, ERROR = (palette[k] for k in ("BG", "PANEL", "BORDER", "FG", "DIM", "ERROR"))
    CURRENT_LINE, ON_ACCENT, SYNTAX = palette["CURRENT_LINE"], palette["ON_ACCENT"], dict(palette["SYNTAX"])


set_mode("dark")


def accent():
    if PALETTES[MODE]["ACCENT"]:
        return PALETTES[MODE]["ACCENT"]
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
        QTabBar::tab {{ background: {BG}; padding: 8px 16px; border: none; color: {DIM}; border-bottom: 2px solid transparent; }}
        QTabBar::tab:hover {{ color: {FG}; }}
        QTabBar::tab:selected {{ color: {a}; border-bottom: 2px solid {a}; }}
        QDockWidget::title {{ background: {BG}; padding: 8px 6px 6px 6px; color: {DIM}; border-bottom: 1px solid {BORDER}; text-align: left; }}
        QPushButton {{ background: {a}; color: {ON_ACCENT}; border: none; border-radius: 8px; padding: 6px 14px; font-weight: 600; }}
        QPushButton:disabled {{ background: {BORDER}; color: {DIM}; }}
        QLabel#card {{ background: {PANEL}; border: 1px solid {BORDER}; border-left: 4px solid {a}; border-radius: 8px; padding: 10px 12px; }}
        QLabel#card[kind="error"] {{ border-left: 4px solid {ERROR}; }}
        QLabel#card[kind="warn"] {{ border-left: 4px solid #F5A623; }}
        QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
        QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
        QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 30px; margin: 2px; }}
        QScrollBar::handle:horizontal {{ background: {BORDER}; border-radius: 5px; min-width: 30px; margin: 2px; }}
        QScrollBar::handle:hover {{ background: {DIM}; }}
        QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{ background: none; border: none; width: 0; height: 0; }}
        QTreeView {{ outline: 0; }}
        QTreeView::item {{ padding: 3px 0; }}
        QTreeView::item:selected {{ background: {BORDER}; color: {a}; }}
        QTreeView::item:hover {{ background: {PANEL}; }}
        QLabel#sub {{ color: {DIM}; }}
        QListWidget::item:selected {{ background: {BORDER}; color: {a}; }}
        QStatusBar {{ color: {DIM}; }}
    """

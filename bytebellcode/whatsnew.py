"""What's new: shown once after an update (Help > What's new shows it again). English and Dutch."""

NOTES = {
    "0.7.0": (
        ["New project: File > New project... makes a folder with working starter files (Python, game, web page, Node, C, Java, Bash, CTF).",
         "Go to symbol in project: Ctrl+T finds functions and classes in every file.",
         "Rename (F2) and quick fixes (Ctrl+.) when a language server is running.",
         "Stage single changes (hunks) in the Git panel.",
         "Exercises for JavaScript and Bash next to Python.",
         "CTF: ELF info (like checksec) and a notes panel for challenges and flags; scan the Git history for secrets.",
         "Plugins: put a .py file in the plugins folder (Tools > Plugins).",
         "More themes: high contrast and warm dark (View > Theme).",
         "Session: the cursor position of every tab comes back after a restart."],
        ["Nieuw project: Bestand > Nieuw project... maakt een map met werkende beginbestanden (Python, spel, webpagina, Node, C, Java, Bash, CTF).",
         "Ga naar symbool in project: Ctrl+T vindt functies en klassen in alle bestanden.",
         "Hernoemen (F2) en snelle oplossingen (Ctrl+.) als er een taalserver draait.",
         "Losse wijzigingen (hunks) klaarzetten in het Git-paneel.",
         "Oefeningen voor JavaScript en Bash naast Python.",
         "CTF: ELF-info (zoals checksec) en een notitiepaneel voor opdrachten en vlaggen; Git-geschiedenis scannen op geheimen.",
         "Plug-ins: zet een .py-bestand in de plug-inmap (Extra > Plug-ins).",
         "Meer thema's: hoog contrast en warm donker (Beeld > Thema).",
         "Sessie: de cursorpositie van elk tabblad komt terug na herstarten."]),
    "0.6.0": (
        ["Language server: errors while you type, completion, go to definition (F12), info (Ctrl+I).",
         "Several cursors, split view, Choose Python, changes since the last commit in the gutter.",
         "macOS app."],
        ["Taalserver: fouten tijdens het typen, aanvullen, ga naar definitie (F12), info (Ctrl+I).",
         "Meerdere cursors, gesplitst scherm, Python kiezen, wijzigingen sinds de laatste commit in de goot.",
         "macOS-app."]),
}


def text(version, dutch=False, html=False):
    """The notes of one version as text (or a simple HTML list)."""
    en, nl = NOTES.get(version, ([], []))
    items = nl if dutch else en
    if not items:
        return ""
    if html:
        import html as h
        return "<ul>" + "".join(f"<li>{h.escape(i)}</li>" for i in items) + "</ul>"
    return "\n".join("• " + i for i in items)


def newer(seen, current):
    """True when current is a version the user has not seen yet (versions compared as numbers)."""
    def key(v):
        try:
            return tuple(int(x) for x in str(v).split("."))
        except ValueError:
            return (0,)
    return key(current) > key(seen or "0")

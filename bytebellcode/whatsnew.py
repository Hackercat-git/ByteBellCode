"""What's new: shown once after an update (Help > What's new shows it again). English and Dutch."""

NOTES = {
    "0.9.0": (
        ["Explain this line (Ctrl+Shift+E): what the line under the cursor does, in plain words, offline (Python, JavaScript, C, Bash, Java).",
         "Five more lessons (12 in total: while, text, dictionaries, files, classes). Learn mode now points to the lesson that helps with an error.",
         "Java exercises, and a Next exercise button.",
         "Debugging: breakpoints with a condition (Shift+F9) and a Watch panel with expressions, for the Python debugger and the debug adapters.",
         "Very big files open in the background, with progress, and the window stays usable.",
         "Hex editor: jump to a section of an ELF program (.text, .rodata ...). CTF snippets: pwnstart, rsasolve, xorbrute, sockcli, cyclic.",
         "The terminal uses the Python (virtual environment) chosen in Run > Choose Python."],
        ["Leg deze regel uit (Ctrl+Shift+E): wat de regel onder de cursor doet, in gewone woorden, offline (Python, JavaScript, C, Bash, Java).",
         "Vijf lessen erbij (12 in totaal: while, tekst, woordenboeken, bestanden, klassen). Learn mode wijst bij een fout naar de les die helpt.",
         "Java-oefeningen en een knop Volgende oefening.",
         "Debuggen: breakpoints met een voorwaarde (Shift+F9) en een Kijklijst met uitdrukkingen, voor de Python-debugger en de debug-adapters.",
         "Heel grote bestanden openen op de achtergrond, met voortgang, en het venster blijft bruikbaar.",
         "Hex-editor: spring naar een onderdeel van een ELF-programma (.text, .rodata ...). CTF-snippets: pwnstart, rsasolve, xorbrute, sockcli, cyclic.",
         "De terminal gebruikt de Python (virtuele omgeving) die je kiest bij Run > Python kiezen."]),
    "0.8.0": (
        ["Lessons (Help > Lessons): seven short steps for beginners, each opens when the one before is done.",
         "Debug any language: Alt+F6 uses a debug adapter (debugpy for Python, lldb-dap or gdb for C/C++/Rust). F6 is still the built-in Python debugger.",
         "Local history: every save keeps a copy; Edit > Local history shows and restores them.",
         "F1 shows documentation for the word under the cursor, offline.",
         "Hex editor (edit bytes, search, go to offset) and disassembly (objdump or radare2) in the Tools menu.",
         "Decoder panel for CTF: base64, hex, XOR, ROT, morse... and Try everything finds flags in layered encodings.",
         "Open remote files over SSH (File > Open remote file): saving uploads the file.",
         "Update check (Help > Check for updates), optionally every week. Packages for Debian/Ubuntu (.deb) and Fedora (.rpm)."],
        ["Lessen (Help > Lessen): zeven korte stappen voor beginners, elke stap opent als de vorige klaar is.",
         "Debuggen in elke taal: Alt+F6 gebruikt een debug-adapter (debugpy voor Python, lldb-dap of gdb voor C/C++/Rust). F6 blijft de ingebouwde Python-debugger.",
         "Lokale geschiedenis: elke keer opslaan bewaart een kopie; Bewerken > Lokale geschiedenis toont en herstelt ze.",
         "F1 toont offline documentatie bij het woord onder de cursor.",
         "Hex-editor (bytes aanpassen, zoeken, naar offset) en disassembly (objdump of radare2) in het menu Extra.",
         "Decoder-paneel voor CTF: base64, hex, XOR, ROT, morse... en Alles proberen vindt vlaggen in gelaagde codering.",
         "Externe bestanden openen via SSH (Bestand > Extern bestand openen): opslaan uploadt het bestand.",
         "Updatecontrole (Help > Op updates controleren), eventueel elke week. Pakketten voor Debian/Ubuntu (.deb) en Fedora (.rpm)."]),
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

"""Tiny translation layer: English is the default, Dutch when the system language is Dutch.

Use tr("English text"). Strings without a Dutch entry stay English."""
import os

NL = {
    "New": "Nieuw", "Open file...": "Bestand openen...", "Open folder...": "Map openen...", "Save": "Opslaan",
    "Save as...": "Opslaan als...", "Quit": "Afsluiten", "File": "Bestand", "Run": "Uitvoeren", "Stop": "Stoppen",
    "View": "Beeld", "Help": "Help", "Examples": "Voorbeelden", "About": "Over",
    "Learn mode": "Leermodus", "Learn mode explains errors in plain words": "Leermodus legt fouten uit in gewone woorden",
    "Files": "Bestanden", "Output": "Uitvoer", "Type here to answer the program, then press Enter":
        "Typ hier om het programma te antwoorden, druk dan op Enter",
    "Untitled": "Naamloos", "Done": "Klaar", "Finished with errors": "Gestopt met fouten", "Stopped": "Gestopt",
    "Line {n}": "Regel {n}", "Ask AI": "Vraag AI", "Thinking...": "Aan het denken...",
    "Enable local AI (Ollama)": "Lokale AI aanzetten (Ollama)",
    "The AI helper is off. Turn it on in the Help menu. It runs on this computer through Ollama.":
        "De AI-hulp staat uit. Zet hem aan in het Help-menu. Hij draait op deze computer via Ollama.",
    "Could not reach the local AI service (Ollama).": "Kon de lokale AI-service (Ollama) niet bereiken.",
    "Save changes to {name}?": "Wijzigingen in {name} opslaan?",
    "Save the file first to run it.": "Sla het bestand eerst op om het uit te voeren.",
    "Cannot run this kind of file: {name}": "Dit soort bestand kan ik niet uitvoeren: {name}",
    "{tool} is not installed. Install it with: {hint}": "{tool} is niet geinstalleerd. Installeer het met: {hint}",
    "Could not open {name}: {err}": "Kon {name} niet openen: {err}",
    "Could not save {name}: {err}": "Kon {name} niet opslaan: {err}",
    "ByteBell Code: a simple, friendly code editor.\nEverything runs on your own computer.":
        "ByteBell Code: een eenvoudige, vriendelijke code-editor.\nAlles draait op je eigen computer.",
    "Find": "Zoeken", "Find next": "Volgende zoeken", "Edit": "Bewerken", "Replace": "Vervangen",
    "Replace all": "Alles vervangen", "Previous": "Vorige", "Next": "Volgende", "Match case": "Hoofdletters",
    "No matches": "Geen resultaten", "{n} matches": "{n} resultaten", "{n} replaced": "{n} vervangen",
    "Replace...": "Vervangen...", "Go to line...": "Ga naar regel...", "Go to line": "Ga naar regel",
    "Bigger text": "Grotere tekst", "Smaller text": "Kleinere tekst", "Reset text size": "Tekstgrootte herstellen",
    "What went wrong": "Wat ging er mis", "Try this": "Probeer dit",
    "Problem report": "Probleem",
}

_nl = None


def is_dutch():
    global _nl
    if _nl is None:
        lang = os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG", "")
        if not lang and os.name == "nt":
            try:
                import locale
                lang = locale.getdefaultlocale()[0] or ""
            except Exception:  # noqa: BLE001 - locale lookup must never break the editor
                lang = ""
        _nl = lang.lower().startswith("nl")
    return _nl


def set_dutch(value):
    """For tests and for a future language setting."""
    global _nl
    _nl = value


def tr(text):
    return NL.get(text, text) if is_dutch() else text

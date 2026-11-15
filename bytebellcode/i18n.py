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
    "Start typing here, or open an example: Help > Examples. Save as .py to run it with F5.":
        "Begin hier met typen, of open een voorbeeld: Help > Voorbeelden. Sla op als .py om het met F5 uit te voeren.",
    "{tool} is not installed.": "{tool} is niet geinstalleerd.",
    "Press the button to install it, then press Run again.": "Druk op de knop om het te installeren en druk daarna opnieuw op Run.",
    "Install it with: {hint}": "Installeer het met: {hint}", "Install {tool}": "{tool} installeren", "Copy command": "Commando kopieren",
    "Installing {tool}... press Run again when it has finished.": "{tool} wordt geinstalleerd... druk opnieuw op Run als het klaar is.",
    "Command copied. Paste it in a terminal.": "Commando gekopieerd. Plak het in een terminal.",
    "Git": "Git", "Search": "Zoeken in bestanden", "Terminal": "Terminal", "Light theme": "Licht thema",
    "Exercises...": "Oefeningen...", "Search in files...": "Zoeken in bestanden...",
    "Security tools...": "Beveiligingstools...", "Hex view...": "Hex-weergave...", "Complete word": "Woord aanvullen",
    "Toggle comment": "Commentaar aan/uit", "Tools": "Tools", "Name": "Naam",
    "The name of this file suggests it holds secrets.": "De naam van dit bestand doet vermoeden dat er geheimen in staan.",
    "Keep secrets out of Git: put them in a .env file that is listed in .gitignore.":
        "Houd geheimen buiten Git: zet ze in een .env-bestand dat in .gitignore staat.",
    "Line {n} looks like a secret ({what}).": "Regel {n} lijkt een geheim te bevatten ({what}).",
    "New folder...": "Nieuwe map...", "New file...": "Nieuw bestand...", "Rename...": "Hernoemen...",
    "Move to trash": "Naar de prullenbak",
    "{name} reloaded: it changed on disk": "{name} opnieuw geladen: het is op schijf veranderd",
    "{name} was deleted on disk": "{name} is van schijf verwijderd",
    "{name} changed on disk; you have unsaved changes here": "{name} is op schijf veranderd; je hebt hier niet-opgeslagen wijzigingen",
    "{name} already exists": "{name} bestaat al", "Move {name} to the trash?": "{name} naar de prullenbak verplaatsen?",
    "Could not move {name} to the trash": "Kon {name} niet naar de prullenbak verplaatsen",
    "Something went wrong inside ByteBell Code.": "Er ging iets mis in ByteBell Code.",
    "Details were saved in: {path}": "Details zijn bewaard in: {path}",
    "Exercises": "Oefeningen", "Open exercise": "Oefening openen", "Check my answer": "Controleer mijn antwoord",
    "Not yet: {a} of {b} tests passed.": "Nog niet: {a} van de {b} tests geslaagd.", "Expected": "Verwacht",
    "Your program printed": "Jouw programma toonde", "With input": "Met invoer",
    "Correct! All {n} tests passed.": "Goed! Alle {n} tests geslaagd.",
    "No Git folder": "Geen Git-map", "Refresh": "Vernieuwen", "Commit message": "Commit-bericht", "Stage": "Stagen",
    "Unstage": "Unstagen", "Commit": "Commit", "Write a commit message first.": "Schrijf eerst een commit-bericht.",
    "Nothing is staged. Select files and press Stage.": "Er is niets gestaged. Kies bestanden en druk op Stagen.",
    "Git is not installed": "Git is niet geinstalleerd", "Commit anyway?": "Toch committen?",
    "These files look like secrets (passwords, keys):": "Deze bestanden lijken geheimen te bevatten (wachtwoorden, sleutels):",
    "Search in all files": "Zoek in alle bestanden", "Regex": "Regex", "Searching...": "Zoeken...", "{n} results": "{n} resultaten",
    "Type a command and press Enter": "Typ een commando en druk op Enter", "exit code": "afsluitcode",
    "No such folder: {name}": "Die map bestaat niet: {name}", "Security tools": "Beveiligingstools", "Input": "Invoer",
    "Result": "Resultaat", "Key": "Sleutel", "Insert result in editor": "Resultaat in editor plakken",
    "not valid base64": "geen geldige base64", "not valid hex": "geen geldige hex", "fill in a key": "vul een sleutel in",
    "the key must be a number": "de sleutel moet een getal zijn",
    "binary input must be groups of 8 bits (0 and 1)": "binaire invoer moet groepen van 8 bits zijn (0 en 1)",
    "Variables": "Variabelen", "Value": "Waarde", "Outline": "Overzicht", "No functions or classes found": "Geen functies of klassen gevonden",
    "Command palette...": "Opdrachtenpalet...", "Go to file...": "Naar bestand...", "Format file": "Bestand opmaken",
    "Duplicate line": "Regel dupliceren", "Delete line": "Regel verwijderen", "Debug": "Debuggen",
    "Toggle breakpoint": "Breekpunt aan/uit", "Step over": "Stap over", "Step into": "Stap in", "Step out": "Stap uit",
    "Continue": "Doorgaan", "Type a command...": "Typ een opdracht...", "Type a file name...": "Typ een bestandsnaam...",
    "Formatted with {tool}": "Opgemaakt met {tool}", "Already formatted ({tool})": "Al netjes opgemaakt ({tool})",
    "The debugger works for Python files.": "De debugger werkt voor Python-bestanden.", "Debugger closed": "Debugger gesloten",
    "Replace with": "Vervangen door", "Replace in all files": "Vervang in alle bestanden", "files": "bestanden",
    "Replace \"{a}\" with \"{b}\" in all files? Use Git to undo it.": "\"{a}\" vervangen door \"{b}\" in alle bestanden? Met Git kun je het ongedaan maken.",
    "skipped {n} files (unsaved or not text)": "{n} bestanden overgeslagen (niet opgeslagen of geen tekst)",
    "Run arguments...": "Argumenten...", "Arguments for {name}": "Argumenten voor {name}", "Run tests": "Tests uitvoeren",
    "No tests found in this folder.": "Geen tests gevonden in deze map.", "Running tests with {tool}...": "Tests draaien met {tool}...",
    "Choose Python...": "Python kiezen...", "Automatic": "Automatisch", "Pick the Python to run with...": "Kies de Python om mee te draaien...",
    "Python: {path}": "Python: {path}", "Split view": "Gesplitst scherm", "Language server": "Taalserver",
    "Go to definition": "Ga naar definitie", "Show info": "Toon info",
    "Install Python package...": "Python-pakket installeren...", "Package name (for example requests)": "Pakketnaam (bijvoorbeeld requests)",
    "That is not a valid package name.": "Dat is geen geldige pakketnaam.", "Format on save": "Opmaken bij opslaan",
    "Word wrap": "Regels afbreken", "Fold / unfold": "Inklappen / uitklappen", "Fold all": "Alles inklappen",
    "Unfold all": "Alles uitklappen", "Open recent": "Recent geopend",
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

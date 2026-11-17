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
    "New project...": "Nieuw project...", "New project": "Nieuw project", "Project name": "Projectnaam", "Browse...": "Bladeren...",
    "Location": "Locatie", "Go to symbol in project...": "Ga naar symbool in project...",
    "Quick fix...": "Snelle oplossing...", "ELF info...": "ELF-info...", "Scan Git history for secrets...": "Git-geschiedenis op geheimen scannen...",
    "What's new": "Wat is nieuw", "What's new in {v}": "Wat is nieuw in {v}", "Open plugins folder": "Plug-inmap openen",
    "Add example plugin": "Voorbeeldplug-in toevoegen", "Reload plugins": "Plug-ins opnieuw laden", "Plugins": "Plug-ins",
    "No plugins loaded": "Geen plug-ins geladen", "Theme": "Thema", "Dark": "Donker", "Light": "Licht", "High contrast": "Hoog contrast",
    "Warm dark": "Warm donker", "CTF": "CTF", "File tree": "Bestandsboom", "Open files": "Geopende bestanden",
    "Program output": "Programma-uitvoer", "Program input": "Programma-invoer", "Code editor": "Code-editor",
    "That folder already exists and is not empty. Pick another name.": "Die map bestaat al en is niet leeg. Kies een andere naam.",
    "Could not create the project: {err}": "Kon het project niet maken: {err}", "Project created in {folder}": "Project gemaakt in {folder}",
    "Type a function or class name": "Typ de naam van een functie of klasse",
    "Renaming needs a language server (View > Language server).": "Hernoemen heeft een taalserver nodig (Beeld > Taalserver).",
    "New name": "Nieuwe naam", "Quick fixes need a language server (View > Language server).":
        "Snelle oplossingen hebben een taalserver nodig (Beeld > Taalserver).",
    "No quick fixes here.": "Hier zijn geen snelle oplossingen.", "This is not an ELF file (a Linux program).":
        "Dit is geen ELF-bestand (een Linux-programma).",
    "Possible secrets in the history of {name}:": "Mogelijke geheimen in de geschiedenis van {name}:",
    "A secret that was committed once is public if the repository was ever shared. Change the password or key, and remove it from the history (git filter-repo) if needed.":
        "Een geheim dat ooit is gecommit is openbaar als de repository ooit is gedeeld. Verander het wachtwoord of de sleutel en haal het zo nodig uit de geschiedenis (git filter-repo).",
    "No secrets found in the last commits of {name}.": "Geen geheimen gevonden in de laatste commits van {name}.",
    "Secrets in history": "Geheimen in geschiedenis", "Challenge name": "Naam van de opdracht", "Notes": "Notities", "Add": "Toevoegen",
    "Remove": "Verwijderen", "Points": "Punten", "{a} of {b} solved, {p} points": "{a} van {b} opgelost, {p} punten",
    "New challenge": "Nieuwe opdracht", "Stage this change": "Deze wijziging stagen", "Unstage this change": "Deze wijziging unstagen",
    "Click a line in the diff on the right, then press this to stage only that change":
        "Klik op een regel in de diff rechts en druk hier om alleen die wijziging te stagen",
    "Click a line inside a change in the diff first. New files: use Stage.":
        "Klik eerst op een regel in een wijziging in de diff. Nieuwe bestanden: gebruik Stagen.",
    "Paste text to decode": "Plak tekst om te decoderen", "XOR key (text or 0x..)": "XOR-sleutel (tekst of 0x..)", "Decode": "Decoderen",
    "Encode": "Coderen", "Try everything": "Alles proberen", "XOR": "XOR", "That is not valid {kind}.": "Dat is geen geldige {kind}.",
    "Nothing readable found.": "Niets leesbaars gevonden.", "That is not a valid key.": "Dat is geen geldige sleutel.",
    "Find bytes (48 65 6c) or text (\"Hello\")": "Zoek bytes (48 65 6c) of tekst (\"Hello\")",
    "Go to offset (0x...)": "Ga naar offset (0x...)", "Apply edits": "Wijzigingen toepassen",
    "File is too big for the hex view.": "Bestand is te groot voor de hexweergave.", "{n} bytes": "{n} bytes",
    "That is not a valid offset.": "Dat is geen geldige offset.", "Not found": "Niet gevonden",
    "Match {i} of {n} at 0x{off:x}": "Treffer {i} van {n} op 0x{off:x}",
    "The dump has a broken line; the offsets must follow each other.":
        "De dump heeft een kapotte regel; de offsets moeten op elkaar aansluiten.",
    "Saved {name}": "{name} opgeslagen", "Lessons": "Lessen", "Open the exercise": "De opdracht openen", "Next lesson": "Volgende les",
    "Finish the lesson before this one first.": "Rond eerst de les hiervoor af.", "Your turn": "Jouw beurt",
    "No debugger found for {lang}. Install one with: {hint}": "Geen debugger gevonden voor {lang}. Installeer er een met: {hint}",
    "No C compiler found (install gcc or clang).": "Geen C-compiler gevonden (installeer gcc of clang).",
    "Local history": "Lokale geschiedenis", "Restore this version": "Deze versie terugzetten", "Local history...": "Lokale geschiedenis...",
    "Documentation for word under cursor": "Documentatie bij het woord onder de cursor", "Open in hex editor...": "Openen in hex-editor...",
    "Disassemble program...": "Programma disassembleren...", "Lessons...": "Lessen...", "Debug with debug adapter": "Debuggen met debug-adapter",
    "Open remote file (SSH)...": "Extern bestand openen (SSH)...", "Check for updates": "Op updates controleren",
    "Check for updates every week": "Elke week op updates controleren", "Hex": "Hex", "Decoder": "Decoder",
    "Uploaded to {host}": "Geüpload naar {host}", "Could not upload to {host}: {err}": "Uploaden naar {host} mislukt: {err}",
    "No saved versions yet. Every save keeps one.": "Nog geen bewaarde versies. Elke keer opslaan bewaart er een.",
    "No documentation found for '{word}'.": "Geen documentatie gevonden voor '{word}'.",
    "No disassembler found. Install binutils (objdump) or radare2.": "Geen disassembler gevonden. Installeer binutils (objdump) of radare2.",
    "Could not disassemble: {err}": "Disassembleren mislukt: {err}", "No debugger for this kind of file.": "Geen debugger voor dit soort bestand.",
    "The program finished": "Het programma is klaar",
    "ssh is not installed. On Windows turn on 'OpenSSH Client' in Optional features.":
        "ssh is niet geïnstalleerd. Zet op Windows 'OpenSSH-client' aan bij Optionele onderdelen.",
    "Server (user@host or a name from ~/.ssh/config)": "Server (gebruiker@host of een naam uit ~/.ssh/config)",
    "Could not open {path} on {host}: {err}": "Kon {path} op {host} niet openen: {err}",
    "Editing {path} on {host}: saving uploads it.": "{path} op {host} bewerken: opslaan uploadt het.",
    "Could not connect to {host}: {err}": "Kon niet verbinden met {host}: {err}", "Pick a file or folder": "Kies een bestand of map",
    "Version {v} is available.": "Versie {v} is beschikbaar.", "Open the download page": "Open de downloadpagina",
    "You have the latest version.": "Je hebt de nieuwste versie.",
    "Could not check for updates ({why}). You can look yourself: {url}":
        "Kon niet op updates controleren ({why}). Kijk zelf op: {url}",
    "Type an expression and press Enter": "Typ een uitdrukking en druk op Enter", "Explain this line": "Leg deze regel uit",
    "Breakpoint condition...": "Voorwaarde voor breakpoint...", "Watch": "Kijklijst",
    "No explanation for this line yet.": "Voor deze regel is nog geen uitleg.", "What this does": "Wat dit doet",
    "Tip: Help > Lessons, {title}": "Tip: Help > Lessen, {title}",
    "Stop only when this is true (empty: always)": "Stop alleen als dit waar is (leeg: altijd)",
    "Loading {name}: {pct}%": "{name} laden: {pct}%",
    "{name} is loaded (no colours: the file is very big).": "{name} is geladen (geen kleuren: het bestand is heel groot).",
    "Could not read {name}.": "Kon {name} niet lezen.", "Jump to a section of the program": "Spring naar een onderdeel van het programma",
    "Next exercise": "Volgende oefening",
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

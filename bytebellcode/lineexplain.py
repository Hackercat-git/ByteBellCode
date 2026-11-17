"""Explain one line of code in plain words, offline (the same rule-based idea as Learn mode, but for code that works).
explain_line(language, line, dutch) -> text or None. Rules are checked top to bottom; the first match wins. {0}, {1}... are regex groups."""
import re

NAME = r"[A-Za-z_][A-Za-z0-9_.]*"

# (regex, English, Dutch)
PYTHON = [
    (r"^\s*#!", "The first line of a script: it names the program that should run this file.", "De eerste regel van een script: de naam van het programma dat dit bestand moet uitvoeren."),
    (r"^\s*#", "A comment. Python ignores it; it is a note for people.", "Een opmerking. Python slaat hem over; het is een notitie voor mensen."),
    (r"^\s*import\s+(\S+)", "Loads the module {0} so its tools can be used in this file.", "Laadt de module {0} zodat je de gereedschappen ervan kunt gebruiken."),
    (r"^\s*from\s+(\S+)\s+import\s+(.+)", "Loads {1} from the module {0}.", "Haalt {1} uit de module {0}."),
    (r"^\s*def\s+(\w+)\s*\((.*)\)", "Defines a function called {0}. It takes: {1}. The indented lines below are what it does when called.",
     "Maakt een functie met de naam {0}. Die krijgt: {1}. De ingesprongen regels eronder zijn wat ze doet als je haar aanroept."),
    (r"^\s*class\s+(\w+)", "Defines a class called {0}: a blueprint for objects.", "Maakt een klasse met de naam {0}: een bouwtekening voor objecten."),
    (r"^\s*for\s+(\w+)\s+in\s+range\(\s*(\d+)\s*\)", "Repeats the indented lines below {1} times. {0} counts 0, 1, 2, ...",
     "Herhaalt de ingesprongen regels eronder {1} keer. {0} telt 0, 1, 2, ..."),
    (r"^\s*for\s+(\w+)\s+in\s+range\((.+),(.+)\)", "Repeats the indented lines below. {0} counts from {1} up to, but not including, {2}.",
     "Herhaalt de ingesprongen regels eronder. {0} telt van {1} tot, maar niet tot en met, {2}."),
    (r"^\s*for\s+(\w+)\s+in\s+(.+):", "Repeats the indented lines below once for every item in {1}. In each round {0} is that item.",
     "Herhaalt de ingesprongen regels eronder voor elk item in {1}. In elke ronde is {0} dat item."),
    (r"^\s*while\s+True\s*:", "Repeats the indented lines below for ever, until a break or return stops it.",
     "Herhaalt de ingesprongen regels eronder eindeloos, tot een break of return het stopt."),
    (r"^\s*while\s+(.+):", "Repeats the indented lines below as long as {0} is true.", "Herhaalt de ingesprongen regels eronder zolang {0} waar is."),
    (r"^\s*elif\s+(.+):", "Otherwise, if {0} is true, run the indented lines below.", "Anders, als {0} waar is, voer dan de ingesprongen regels eronder uit."),
    (r"^\s*if\s+__name__\s*==\s*['\"]__main__['\"]", "Runs the indented lines only when this file is started directly, not when another file imports it.",
     "Voert de ingesprongen regels alleen uit als dit bestand zelf wordt gestart, niet als een ander bestand het importeert."),
    (r"^\s*if\s+(.+):", "Runs the indented lines below only if {0} is true.", "Voert de ingesprongen regels eronder alleen uit als {0} waar is."),
    (r"^\s*else\s*:", "Runs the indented lines below when the if above was not true.", "Voert de ingesprongen regels eronder uit als de if erboven niet waar was."),
    (r"^\s*try\s*:", "Tries the indented lines. If they cause an error, the except below takes over instead of stopping the program.",
     "Probeert de ingesprongen regels. Geeft dat een fout, dan neemt de except eronder het over in plaats van dat het programma stopt."),
    (r"^\s*except\s*(.*):", "Runs when the try above had an error {0}.", "Wordt uitgevoerd als de try erboven een fout gaf {0}."),
    (r"^\s*finally\s*:", "Always runs, whether there was an error or not.", "Wordt altijd uitgevoerd, met of zonder fout."),
    (r"^\s*with\s+open\((.+?)\)\s+as\s+(\w+)", "Opens the file {0} and calls it {1}. It is closed again by itself at the end of the block.",
     "Opent het bestand {0} en noemt het {1}. Aan het eind van het blok wordt het vanzelf gesloten."),
    (r"^\s*return\s*$", "Ends the function and gives back nothing.", "Beëindigt de functie en geeft niets terug."),
    (r"^\s*return\s+(.+)", "Ends the function and gives back {0}.", "Beëindigt de functie en geeft {0} terug."),
    (r"^\s*break\s*$", "Stops the loop right now.", "Stopt de lus meteen."),
    (r"^\s*continue\s*$", "Skips the rest of this round and goes to the next one.", "Slaat de rest van deze ronde over en gaat naar de volgende."),
    (r"^\s*pass\s*$", "Does nothing. It is a placeholder because a block cannot be empty.", "Doet niets. Het is een invulling, want een blok mag niet leeg zijn."),
    (r"^\s*print\((.*)\)", "Shows {0} on the screen.", "Laat {0} op het scherm zien."),
    (r"^\s*(\w+)\s*=\s*int\(\s*input\((.*)\)\s*\)", "Asks the user to type something, turns it into a whole number and stores it in {0}.",
     "Vraagt de gebruiker iets te typen, maakt er een geheel getal van en bewaart dat in {0}."),
    (r"^\s*(\w+)\s*=\s*input\((.*)\)", "Waits for the user to type a line and stores the text in {0}.", "Wacht tot de gebruiker een regel typt en bewaart de tekst in {0}."),
    (r"^\s*(\w+)\s*=\s*\[\s*\]\s*$", "Makes an empty list called {0}.", "Maakt een lege lijst met de naam {0}."),
    (r"^\s*(\w+)\s*=\s*\{\s*\}\s*$", "Makes an empty dictionary called {0}.", "Maakt een leeg woordenboek (dictionary) met de naam {0}."),
    (r"^\s*(\w+)\s*=\s*\[(.+)\s+for\s+(\w+)\s+in\s+(.+)\]", "Builds a new list called {0}: for every {2} in {3} it stores {1}.",
     "Bouwt een nieuwe lijst met de naam {0}: voor elke {2} in {3} bewaart het {1}."),
    (r"^\s*(\w+)\.append\((.*)\)", "Adds {1} to the end of the list {0}.", "Voegt {1} achteraan toe aan de lijst {0}."),
    (r"^\s*(\w+)\s*([+\-*/]|//|%|\*\*)=\s*(.+)", "Changes {0} with {1}: {0} {1} {2}, and stores the result back in {0}.",
     "Verandert {0} met {1}: {0} {1} {2}, en bewaart het resultaat weer in {0}."),
    (r"^\s*(\w+)\s*=\s*f['\"]", "Stores a text in {0}. The parts in {{braces}} are replaced by their values.",
     "Bewaart een tekst in {0}. De delen tussen {{accolades}} worden vervangen door hun waarde."),
    (r"^\s*(\w+)\s*=\s*(.+)", "Stores {1} in a variable called {0}.", "Bewaart {1} in een variabele met de naam {0}."),
    (r"^\s*raise\s+(.+)", "Causes the error {0} on purpose.", "Veroorzaakt met opzet de fout {0}."),
    (r"^\s*assert\s+(.+)", "Stops with an error if {0} is not true. Used to check your own assumptions.",
     "Stopt met een fout als {0} niet waar is. Handig om je eigen aannames te controleren."),
    (r"^\s*([A-Za-z_][\w.]*)\((.*)\)\s*$", "Calls {0} with {1}.", "Roept {0} aan met {1}."),
]

JAVASCRIPT = [
    (r"^\s*//", "A comment. The computer ignores it.", "Een opmerking. De computer slaat hem over."),
    (r"^\s*(?:const|let|var)\s+(\w+)\s*=\s*require\((.+)\)", "Loads the module {1} and calls it {0}.", "Laadt de module {1} en noemt hem {0}."),
    (r"^\s*import\s+(.+)\s+from\s+(.+)", "Loads {0} from {1}.", "Haalt {0} uit {1}."),
    (r"^\s*const\s+(\w+)\s*=\s*(.+)", "Makes {0} with the value {1}. A const cannot be given another value later.",
     "Maakt {0} met de waarde {1}. Een const kan later geen andere waarde krijgen."),
    (r"^\s*let\s+(\w+)\s*=\s*(.+)", "Makes a variable {0} with the value {1}.", "Maakt een variabele {0} met de waarde {1}."),
    (r"^\s*var\s+(\w+)", "Makes the old-style variable {0}. Prefer let or const.", "Maakt de ouderwetse variabele {0}. Gebruik liever let of const."),
    (r"^\s*(?:async\s+)?function\s+(\w+)\s*\((.*)\)", "Defines a function called {0}. It takes: {1}.", "Maakt een functie {0}. Die krijgt: {1}."),
    (r"^\s*for\s*\(\s*(?:let|const)\s+(\w+)\s+of\s+(.+)\)", "Repeats the block once for every item in {1}; {0} is that item.",
     "Herhaalt het blok voor elk item in {1}; {0} is dat item."),
    (r"^\s*for\s*\(", "A loop: it repeats the block while the middle part is true.", "Een lus: herhaalt het blok zolang het middelste deel waar is."),
    (r"^\s*while\s*\((.+)\)", "Repeats the block as long as {0} is true.", "Herhaalt het blok zolang {0} waar is."),
    (r"^\s*if\s*\((.+)\)", "Runs the block only if {0} is true.", "Voert het blok alleen uit als {0} waar is."),
    (r"^\s*}\s*else\s*{?", "Runs this block when the if above was not true.", "Voert dit blok uit als de if erboven niet waar was."),
    (r"^\s*return\s*(.*);?", "Ends the function and gives back {0}.", "Beëindigt de functie en geeft {0} terug."),
    (r"^\s*console\.log\((.*)\)", "Shows {0} in the console.", "Laat {0} in de console zien."),
    (r"^\s*await\s+(.+)", "Waits until {0} is finished before going on.", "Wacht tot {0} klaar is voordat het verdergaat."),
]

C = [
    (r"^\s*//", "A comment. The compiler ignores it.", "Een opmerking. De compiler slaat hem over."),
    (r"^\s*#include\s*[<\"](.+)[>\"]", "Pastes in the header {0}, which lists the functions you can use.", "Plakt de header {0} erin, met de functies die je kunt gebruiken."),
    (r"^\s*#define\s+(\w+)\s+(.+)", "Every {0} in the code is replaced by {1} before compiling.", "Elke {0} in de code wordt vervangen door {1} voor het compileren."),
    (r"^\s*int\s+main\s*\(", "The start of the program. When it ends, the number it returns is the exit code (0 means fine).",
     "Het begin van het programma. Het getal dat het teruggeeft is de exitcode (0 betekent goed)."),
    (r"^\s*(?:\w+\s*\*\s*)?(\w+)\s*=\s*malloc\((.+)\)", "Reserves {1} bytes of memory and stores its address in {0}. Free it with free() when done.",
     "Reserveert {1} bytes geheugen en bewaart het adres in {0}. Geef het weer vrij met free() als je klaar bent."),
    (r"^\s*(?:int|long|short|char|float|double|size_t)\s+\*\s*(\w+)", "Makes a pointer {0}: a variable that holds the address of another variable.",
     "Maakt een pointer {0}: een variabele met het adres van een andere variabele."),
    (r"^\s*(?:int|long|short|char|float|double|size_t)\s+(\w+)\s*\[(.*)\]", "Makes an array {0} with room for {1} items.", "Maakt een rij (array) {0} met plek voor {1} items."),
    (r"^\s*(?:int|long|short|char|float|double|size_t|unsigned\s+\w+)\s+(\w+)\s*=\s*(.+);", "Makes a variable {0} and gives it the value {1}.", "Maakt een variabele {0} met de waarde {1}."),
    (r"^\s*(?:int|long|short|char|float|double|size_t)\s+(\w+)\s*;", "Makes a variable {0}. It has no value yet.", "Maakt een variabele {0}. Die heeft nog geen waarde."),
    (r"^\s*printf\((.*)\)", "Prints formatted text: {0}. Each % sign is replaced by a value.", "Drukt opgemaakte tekst af: {0}. Elk %-teken wordt vervangen door een waarde."),
    (r"^\s*scanf\((.*)\)", "Reads input from the keyboard into a variable. The & gives scanf the address to write to.",
     "Leest invoer van het toetsenbord in een variabele. De & geeft scanf het adres om naar te schrijven."),
    (r"^\s*gets\(", "Reads a line with no size limit. Dangerous: a long line overwrites memory. Use fgets instead.",
     "Leest een regel zonder grens. Gevaarlijk: een lange regel overschrijft geheugen. Gebruik fgets."),
    (r"^\s*free\((.+)\)", "Gives the memory {0} points to back. Do not use it afterwards.", "Geeft het geheugen waar {0} naar wijst terug. Gebruik het daarna niet meer."),
    (r"^\s*for\s*\(", "A loop: it repeats the block while the middle part is true.", "Een lus: herhaalt het blok zolang het middelste deel waar is."),
    (r"^\s*if\s*\((.+)\)", "Runs the block only if {0} is true (not zero).", "Voert het blok alleen uit als {0} waar is (niet nul)."),
    (r"^\s*return\s+(.+);", "Ends the function and gives back {0}.", "Beëindigt de functie en geeft {0} terug."),
]

BASH = [
    (r"^#!", "The first line of a script: it names the shell that runs it.", "De eerste regel van een script: de shell die het uitvoert."),
    (r"^\s*#", "A comment. The shell ignores it.", "Een opmerking. De shell slaat hem over."),
    (r"^\s*set\s+-[eu]", "Makes the script stop at the first error or unset variable. Safer scripts.", "Laat het script stoppen bij de eerste fout of lege variabele. Veiliger scripts."),
    (r"^\s*echo\s+(.*)", "Prints {0}.", "Drukt {0} af."),
    (r"^\s*read\s+(?:-\w+\s+)*(\w+)", "Waits for a line of input and stores it in {0}.", "Wacht op een regel invoer en bewaart die in {0}."),
    (r"^\s*for\s+(\w+)\s+in\s+(.+);?\s*do?", "Repeats the block for every item in {1}; ${0} is that item.", "Herhaalt het blok voor elk item in {1}; ${0} is dat item."),
    (r"^\s*while\s+(.+);\s*do", "Repeats the block as long as the command {0} succeeds.", "Herhaalt het blok zolang het commando {0} lukt."),
    (r"^\s*if\s+\[+\s*(.+?)\s*\]+", "Runs the block only if the test {0} is true.", "Voert het blok alleen uit als de test {0} waar is."),
    (r"^\s*(\w+)=(.*)", "Stores {1} in the variable {0}. Use it later as ${0}. No spaces around =.", "Bewaart {1} in de variabele {0}. Gebruik hem later als ${0}. Geen spaties rond =."),
    (r"^\s*export\s+(\w+)", "Makes {0} visible to the programs started from here.", "Maakt {0} zichtbaar voor programma's die vanaf hier starten."),
    (r"^\s*cd\s+(.+)", "Goes to the folder {0}.", "Gaat naar de map {0}."),
    (r"^\s*(?:ls|dir)\b(.*)", "Lists the files in the folder {0}.", "Toont de bestanden in de map {0}."),
    (r"^\s*chmod\s+(.+)", "Changes who may read, write or run a file: {0}.", "Verandert wie een bestand mag lezen, schrijven of uitvoeren: {0}."),
    (r"^\s*grep\s+(.+)", "Prints only the lines that match: {0}.", "Toont alleen de regels die passen: {0}."),
    (r"^\s*exit\s*(\d*)", "Ends the script. The number is the exit code (0 means fine).", "Beëindigt het script. Het getal is de exitcode (0 betekent goed)."),
    (r".*\|.*", "Sends the output of the command on the left into the command on the right (a pipe).", "Stuurt de uitvoer van het commando links naar het commando rechts (een pipe)."),
]

JAVA = [
    (r"^\s*//", "A comment. The compiler ignores it.", "Een opmerking. De compiler slaat hem over."),
    (r"^\s*import\s+(.+);", "Makes the class {0} available in this file.", "Maakt de klasse {0} beschikbaar in dit bestand."),
    (r"^\s*public\s+class\s+(\w+)", "Defines the class {0}. The file must be called {0}.java.", "Maakt de klasse {0}. Het bestand moet {0}.java heten."),
    (r"^\s*public\s+static\s+void\s+main", "The start of the program.", "Het begin van het programma."),
    (r"^\s*System\.out\.println\((.*)\)", "Prints {0} and starts a new line.", "Drukt {0} af en begint een nieuwe regel."),
    (r"^\s*for\s*\(", "A loop: it repeats the block while the middle part is true.", "Een lus: herhaalt het blok zolang het middelste deel waar is."),
    (r"^\s*if\s*\((.+)\)", "Runs the block only if {0} is true.", "Voert het blok alleen uit als {0} waar is."),
    (r"^\s*return\s*(.*);", "Ends the method and gives back {0}.", "Beëindigt de methode en geeft {0} terug."),
    (r"^\s*(?:int|long|double|boolean|String|char)\s+(\w+)\s*=\s*(.+);", "Makes a variable {0} with the value {1}.", "Maakt een variabele {0} met de waarde {1}."),
]

RULES = {"python": PYTHON, "javascript": JAVASCRIPT, "typescript": JAVASCRIPT, "c": C, "cpp": C, "bash": BASH, "java": JAVA}


def explain_line(language, line, dutch=False):
    """Plain-language explanation of one line, or None when the line is empty or no rule fits."""
    text = line.rstrip()
    if not text.strip():
        return None
    for pattern, en, nl in RULES.get(language, []):
        m = re.match(pattern, text)
        if m:
            groups = [g.strip() if g else "" for g in m.groups()]
            template = nl if dutch else en
            try:
                return template.format(*groups)
            except (IndexError, KeyError):
                return template
    return None


def explain_block(language, lines, dutch=False):
    """[(line, explanation)] for the lines that have one (used when several lines are selected)."""
    out = []
    for line in lines:
        text = explain_line(language, line, dutch)
        if text:
            out.append((line.strip(), text))
    return out

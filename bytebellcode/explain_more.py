"""Learn mode for Java and Bash (kept apart from explain.py to keep that file readable)."""
import re

from .explain import Explanation, _fill

# (regex on the whole message, English, Dutch)
JAVA_COMPILE = [
    (r"';' expected", "A semicolon (;) is missing at the end of this line or the line before.",
     "Er mist een puntkomma (;) aan het eind van deze of de vorige regel."),
    (r"cannot find symbol[\s\S]*?symbol:\s*(?:variable|method|class)\s+(\w+)",
     "Java does not know the name '{0}'. Check the spelling (capital letters count), or declare it first.",
     "Java kent de naam '{0}' niet. Controleer de spelling (hoofdletters tellen mee), of declareer hem eerst."),
    (r"cannot find symbol", "Java does not know a name used here. Check the spelling, and that you declared it.",
     "Java kent een naam in deze regel niet. Controleer de spelling en of je hem hebt gedeclareerd."),
    (r"class (\w+) is public, should be declared in a file named",
     "The class '{0}' must be in a file with the same name, {0}.java.",
     "De klasse '{0}' moet in een bestand met dezelfde naam staan, {0}.java."),
    (r"incompatible types: (.+)", "A value has the wrong type here ({0}). Convert it, or use a matching type.",
     "Een waarde heeft hier het verkeerde type ({0}). Zet hem om, of gebruik een passend type."),
    (r"missing return statement", "This method must return a value on every path, but one path has no return.",
     "Deze methode moet overal een waarde teruggeven, maar een pad heeft geen return."),
    (r"reached end of file while parsing|illegal start of|class, interface, enum, or record expected",
     "A bracket { } is missing or too many. Count the opening and closing brackets.",
     "Een accolade { } ontbreekt of is te veel. Tel de openende en sluitende accolades."),
]

JAVA_RUNTIME = [
    ("ArrayIndexOutOfBoundsException|StringIndexOutOfBoundsException|IndexOutOfBoundsException",
     "You asked for a place that does not exist. Counting starts at 0, and the last place is length - 1.",
     "Je vroeg om een plek die niet bestaat. Tellen begint bij 0, en de laatste plek is lengte - 1."),
    ("NullPointerException", "A variable has no value (null) and you used it. Give it a value before you use it.",
     "Een variabele heeft geen waarde (null) en je gebruikte hem toch. Geef hem eerst een waarde."),
    ("NumberFormatException", "The text cannot be turned into a number. Check what the user typed.",
     "De tekst kan niet in een getal worden omgezet. Controleer wat de gebruiker typte."),
    ("ArithmeticException", "You divided by zero, which is not possible.", "Je deelde door nul, dat kan niet."),
    ("InputMismatchException", "The program expected a number but got something else.",
     "Het programma verwachtte een getal maar kreeg iets anders."),
    ("NoSuchElementException", "The program asked for input but there was none. Type it in the box under the output.",
     "Het programma vroeg om invoer maar er was niets. Typ het in het vak onder de uitvoer."),
    ("StackOverflowError", "A method keeps calling itself and never stops. Add a condition where it stops.",
     "Een methode roept zichzelf steeds aan en stopt nooit. Voeg een voorwaarde toe waarbij hij stopt."),
    ("ClassNotFoundException|NoClassDefFoundError", "Java cannot find a class. Check the name and the file.",
     "Java vindt een klasse niet. Controleer de naam en het bestand."),
]

BASH_RULES = [
    (r"(\S+): command not found", "The command '{0}' does not exist. Check the spelling, or install the program.",
     "Het commando '{0}' bestaat niet. Controleer de spelling, of installeer het programma."),
    (r"syntax error near unexpected token", "Bash cannot read this line. Look for a missing quote, bracket, 'then' or 'do'.",
     "Bash kan deze regel niet lezen. Zoek een ontbrekend aanhalingsteken, haakje, 'then' of 'do'."),
    (r"unexpected EOF while looking for matching", "A quote or bracket is not closed.",
     "Een aanhalingsteken of haakje is niet gesloten."),
    (r"No such file or directory", "A file or folder does not exist here. Check the name and the folder.",
     "Een bestand of map bestaat hier niet. Controleer de naam en de map."),
    (r"Permission denied", "You are not allowed to do that. Check the file permissions (chmod), or use sudo if it is meant.",
     "Dat mag je niet. Controleer de bestandsrechten (chmod), of gebruik sudo als dat de bedoeling is."),
    (r"unbound variable", "A variable is used before it has a value. Set it first.",
     "Een variabele wordt gebruikt voordat hij een waarde heeft. Geef hem eerst een waarde."),
    (r"\[: .*(?:integer expression expected|unary operator expected|too many arguments)",
     "A test with [ ] got an empty or unexpected value. Put quotes around variables: \"$name\".",
     "Een test met [ ] kreeg een lege of onverwachte waarde. Zet aanhalingstekens om variabelen: \"$naam\"."),
]


def _java(text, dutch):
    compile_error = re.search(r"^(?:.*[\\/])?\w+\.java:(\d+): error: (.*)$", text, re.M)
    if compile_error:
        line_no = int(compile_error.group(1))
        rest = text[compile_error.start():]
        for pattern, en, nl in JAVA_COMPILE:
            m = re.search(pattern, rest)
            if m:
                names = [g for g in m.groups() if g]
                word = names[0] if "cannot find symbol" in pattern and names else ""
                return Explanation("error", _fill(nl if dutch else en, m), line_no, compile_error.group(0).strip(), word)
        generic = "De compiler ziet een fout: {0}" if dutch else "The compiler found an error: {0}"
        return Explanation("error", generic.format(compile_error.group(2)), line_no, compile_error.group(0).strip())
    crash = re.search(r'Exception in thread "[^"]*" ([\w.$]+)(?::\s*(.*))?', text)
    if crash:
        name = crash.group(1).split(".")[-1]
        at = re.search(r"\bat [\w.$<>]+\((\w+\.java):(\d+)\)", text)
        line_no = int(at.group(2)) if at else None
        for pattern, en, nl in JAVA_RUNTIME:
            if re.search(pattern, name):
                return Explanation(name, nl if dutch else en, line_no, crash.group(0).strip())
        generic = "Er ging iets mis: {0}" if dutch else "Something went wrong: {0}"
        return Explanation(name, generic.format(crash.group(0).strip()), line_no, crash.group(0).strip())
    return None


def _bash(text, dutch):
    for ln in text.splitlines():
        m = re.match(r"^(?:.*?): line (\d+): (.*)$", ln.strip())
        if not m:
            continue
        line_no = int(m.group(1))
        for pattern, en, nl in BASH_RULES:
            mm = re.search(pattern, m.group(2))
            if mm:
                return Explanation("bash", _fill(nl if dutch else en, mm), line_no, ln.strip())
        generic = "Er ging iets mis: {0}" if dutch else "Something went wrong: {0}"
        return Explanation("bash", generic.format(m.group(2)), line_no, ln.strip())
    return None


def explain(language, text, dutch=False):
    if language == "java":
        return _java(text, dutch)
    if language == "bash":
        return _bash(text, dutch)
    return None

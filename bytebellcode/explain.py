"""Learn mode: turn an error message into plain words and a line number. Works offline, no AI needed.

explain(language, error_text, dutch=False) -> Explanation or None."""
import re
from dataclasses import dataclass


@dataclass
class Explanation:
    title: str          # what kind of error, e.g. "NameError"
    text: str           # plain-language explanation
    line: "int | None"  # line number in the user's file, when known
    raw: str = ""       # the original last error line
    word: str = ""      # the name the error is about (shown with a wavy underline), when known


# (error type, regex on the message or None, English, Dutch). {0}, {1} are regex groups.
PY_RULES = [
    ("SyntaxError", r"expected ':'",
     "A colon (:) is missing at the end of this line. Lines such as if, for, while, def and class end with a colon.",
     "Er mist een dubbele punt (:) aan het eind van deze regel. Regels met if, for, while, def en class eindigen op een dubbele punt."),
    ("SyntaxError", r"unterminated string literal|unterminated triple",
     "A quote is not closed. Every opening quote needs a matching closing quote.",
     "Een aanhalingsteken is niet afgesloten. Bij elk openend teken hoort een sluitend teken."),
    ("SyntaxError", r"was never closed|unmatched|closing parenthesis|unexpected EOF",
     "A bracket is not closed or does not match. Count the ( ) [ ] { } on this line and the lines above it.",
     "Een haakje is niet gesloten of past niet. Tel de ( ) [ ] { } op deze regel en de regels erboven."),
    ("SyntaxError", r"Missing parentheses in call to 'print'",
     "In Python 3, print needs brackets: print(\"hello\").",
     "In Python 3 heeft print haakjes nodig: print(\"hallo\")."),
    ("SyntaxError", r".*",
     "Python cannot read this line. Look for a missing colon, bracket or quote on this line or the line before it.",
     "Python kan deze regel niet lezen. Zoek een ontbrekende dubbele punt, haakje of aanhalingsteken op deze of de vorige regel."),
    ("IndentationError", r"expected an indented block",
     "After a line that ends with a colon, the next line must be pushed in (indented) with 4 spaces.",
     "Na een regel die eindigt op een dubbele punt moet de volgende regel inspringen (4 spaties)."),
    ("IndentationError", r".*",
     "The spaces at the start of this line do not match the lines around it. Use the same number of spaces for lines in the same block.",
     "De spaties aan het begin van deze regel passen niet bij de regels eromheen. Gebruik evenveel spaties voor regels in hetzelfde blok."),
    ("TabError", r".*",
     "Tabs and spaces are mixed in the indentation. Use only spaces.",
     "Tabs en spaties zijn door elkaar gebruikt bij het inspringen. Gebruik alleen spaties."),
    ("NameError", r"name '(\w+)' is not defined",
     "Python does not know the name '{0}'. Check the spelling (capital letters count), or create it before you use it, for example: {0} = 1",
     "Python kent de naam '{0}' niet. Controleer de spelling (hoofdletters tellen mee), of maak hem aan voordat je hem gebruikt, bijvoorbeeld: {0} = 1"),
    ("UnboundLocalError", r".*",
     "A variable is used in a function before it has a value. Give it a value first.",
     "Een variabele wordt in een functie gebruikt voordat hij een waarde heeft. Geef hem eerst een waarde."),
    ("ZeroDivisionError", r".*",
     "You divided by zero, which is not possible. Check the number you divide by before you divide.",
     "Je deelde door nul, dat kan niet. Controleer het getal waardoor je deelt voordat je deelt."),
    ("TypeError", r"can only concatenate str|must be str, not|unsupported operand type",
     "You mixed text and numbers. Turn a number into text with str(...), or text into a number with int(...).",
     "Je hebt tekst en getallen door elkaar gebruikt. Maak van een getal tekst met str(...), of van tekst een getal met int(...)."),
    ("TypeError", r"not callable",
     "You used a value as if it were a function (with brackets). Check that the name is not also used for a variable.",
     "Je gebruikt een waarde alsof het een functie is (met haakjes). Controleer of de naam niet ook een variabele is."),
    ("TypeError", r"takes (\d+) positional arguments? but (\d+)",
     "A function wants {0} value(s) but got {1}. Check how many values you pass when you call it.",
     "Een functie wil {0} waarde(n) maar kreeg er {1}. Controleer hoeveel waarden je meegeeft bij het aanroepen."),
    ("TypeError", r".*",
     "A value has the wrong type for this operation (for example text where a number is needed). Check the types of the values on this line.",
     "Een waarde heeft het verkeerde type voor deze bewerking (bijvoorbeeld tekst waar een getal moet staan). Controleer de typen op deze regel."),
    ("ValueError", r"invalid literal for int\(\)",
     "The text cannot be turned into a whole number. int(...) only works on text such as \"42\", not on \"abc\" or \"4.5\".",
     "De tekst kan niet in een geheel getal worden omgezet. int(...) werkt alleen op tekst zoals \"42\", niet op \"abc\" of \"4.5\"."),
    ("ValueError", r".*",
     "A value has the right type but a wrong content. Check what you pass into this line.",
     "Een waarde heeft het juiste type maar een verkeerde inhoud. Controleer wat je in deze regel stopt."),
    ("ModuleNotFoundError", r"No module named '([\w.]+)'",
     "The module '{0}' is not installed. Install it in a terminal with: pip install {0}   (check the spelling first).",
     "De module '{0}' is niet geinstalleerd. Installeer hem in een terminal met: pip install {0}   (controleer eerst de spelling)."),
    ("ImportError", r".*",
     "Something could not be imported. Check the spelling of the name after 'import' or 'from'.",
     "Iets kon niet worden geimporteerd. Controleer de spelling van de naam na 'import' of 'from'."),
    ("FileNotFoundError", r"'([^']+)'",
     "The file '{0}' does not exist here. Check the name and the folder. The program looks in the folder of your script.",
     "Het bestand '{0}' bestaat hier niet. Controleer de naam en de map. Het programma zoekt in de map van je script."),
    ("IndexError", r".*",
     "You asked for a place in a list that does not exist. Lists start at 0, and the last place is len(list) - 1.",
     "Je vroeg om een plek in een lijst die niet bestaat. Lijsten beginnen bij 0, en de laatste plek is len(lijst) - 1."),
    ("KeyError", r"(.+)",
     "The key {0} is not in the dictionary. Check the spelling, or test first with: if key in dictionary",
     "De sleutel {0} staat niet in de dictionary. Controleer de spelling, of test eerst met: if sleutel in dictionary"),
    ("AttributeError", r"'(\w+)' object has no attribute '(\w+)'",
     "A value of type {0} has no '{1}'. Check the spelling of the name after the dot, and the type of the value.",
     "Een waarde van het type {0} heeft geen '{1}'. Controleer de spelling van de naam na de punt, en het type van de waarde."),
    ("EOFError", r".*",
     "The program asked for input but got none. Type your answer in the box under the output and press Enter.",
     "Het programma vroeg om invoer maar kreeg niets. Typ je antwoord in het vak onder de uitvoer en druk op Enter."),
    ("RecursionError", r".*",
     "A function keeps calling itself and never stops. Add a condition where it stops (a base case).",
     "Een functie roept zichzelf steeds aan en stopt nooit. Voeg een voorwaarde toe waarbij hij stopt."),
    ("KeyboardInterrupt", r".*", "The program was stopped.", "Het programma is gestopt."),
]

JS_RULES = [
    ("ReferenceError", r"(\w+) is not defined",
     "JavaScript does not know the name '{0}'. Check the spelling, or create it first with: let {0} = 1;",
     "JavaScript kent de naam '{0}' niet. Controleer de spelling, of maak hem eerst aan met: let {0} = 1;"),
    ("SyntaxError", r".*",
     "JavaScript cannot read this line. Look for a missing bracket, quote, comma or semicolon here or on the line before.",
     "JavaScript kan deze regel niet lezen. Zoek een ontbrekend haakje, aanhalingsteken, komma of puntkomma hier of op de regel ervoor."),
    ("TypeError", r"(\w+) is not a function",
     "'{0}' is used as a function but it is not one. Check the spelling and what the value really is.",
     "'{0}' wordt als functie gebruikt maar is er geen. Controleer de spelling en wat de waarde echt is."),
    ("TypeError", r"Cannot read propert",
     "You read a property of something that is undefined or null. Check that the value exists before you use it.",
     "Je leest een eigenschap van iets wat undefined of null is. Controleer of de waarde bestaat voordat je hem gebruikt."),
    ("TypeError", r".*", "A value has the wrong type here. Check the values on this line.",
     "Een waarde heeft hier het verkeerde type. Controleer de waarden op deze regel."),
]

C_RULES = [
    (r"expected ';'|expected ';' before|expected .;.",
     "A semicolon (;) is missing at the end of this line or the line before.",
     "Er mist een puntkomma (;) aan het eind van deze of de vorige regel."),
    (r"'(\w+)' undeclared|use of undeclared identifier '(\w+)'|'(\w+)' was not declared",
     "The name '{0}' is used before it is declared. Check the spelling, or declare it first (for example: int {0};).",
     "De naam '{0}' wordt gebruikt voordat hij is gedeclareerd. Controleer de spelling, of declareer hem eerst (bijvoorbeeld: int {0};)."),
    (r"implicit declaration of function '(\w+)'",
     "The function '{0}' is not known here. Add the right #include at the top, or check the spelling.",
     "De functie '{0}' is hier niet bekend. Voeg bovenaan de juiste #include toe, of controleer de spelling."),
    (r"No such file or directory",
     "An #include file cannot be found. Check the spelling of the file name.",
     "Een #include-bestand wordt niet gevonden. Controleer de spelling van de bestandsnaam."),
]


def _fill(template, m):
    groups = [g for g in (m.groups() if m else ()) if g is not None]
    try:
        return template.format(*groups)
    except (IndexError, KeyError):
        return template


def _python(text, dutch):
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    if not lines or not any("Traceback" in ln or re.match(r"^\s*File \"", ln) or re.match(r"^\w*(Error|Exit|Interrupt)\b", ln)
                            for ln in lines):
        return None
    last = None
    for ln in reversed(lines):
        m = re.match(r"^((?:\w+\.)*\w+(?:Error|Exception|Interrupt|Exit))(?::\s*(.*))?$", ln)
        if m:
            last = ln, m.group(1).split(".")[-1], m.group(2) or ""
            break
    if not last:
        return None
    line_no = None
    for ln in lines:
        fm = re.match(r"^\s*File \"[^\"]*\", line (\d+)", ln)
        if fm:
            line_no = int(fm.group(1))  # the last frame is the most specific one
    raw, etype, msg = last
    for rule_type, pattern, en, nl in PY_RULES:
        if rule_type == etype:
            m = re.search(pattern, msg)
            if m:
                text = _fill(nl if dutch else en, m)
                guess = re.search(r"Did you mean: '([^']+)'", msg)   # Python 3.10+ suggests the right name itself
                if guess:
                    text += ("\nBedoelde je '{0}'?" if dutch else "\nDid you mean '{0}'?").format(guess.group(1))
                word_group = {"NameError": 1, "AttributeError": 2}.get(etype)
                word = m.group(word_group) if word_group and m.re.groups >= word_group and m.group(word_group) else ""
                return Explanation(etype, text, line_no, raw, word)
    generic = ("Er ging iets mis: {0}. Lees de laatste regel van de melding; het regelnummer wijst naar het probleem."
               if dutch else
               "Something went wrong: {0}. Read the last line of the message; the line number points at the problem.")
    return Explanation(etype, generic.format(raw), line_no, raw)


def _javascript(text, dutch):
    lines = [ln.rstrip() for ln in text.splitlines() if ln.strip()]
    line_no = None
    for ln in lines:
        m = re.match(r"^.*\.(?:js|mjs|ts):(\d+)(?::\d+)?$", ln)
        if m:
            line_no = int(m.group(1))
            break
    for ln in reversed(lines):
        m = re.match(r"^(?:Uncaught )?(\w*Error): (.*)$", ln)
        if m:
            etype, msg = m.group(1), m.group(2)
            for rule_type, pattern, en, nl in JS_RULES:
                if rule_type == etype:
                    mm = re.search(pattern, msg)
                    if mm:
                        word = mm.group(1) if etype == "ReferenceError" else ""
                        return Explanation(etype, _fill(nl if dutch else en, mm), line_no, ln, word)
            generic = "Er ging iets mis: {0}." if dutch else "Something went wrong: {0}."
            return Explanation(etype, generic.format(ln), line_no, ln)
    return None


def _c(text, dutch):
    for ln in text.splitlines():
        m = re.match(r"^[^:\s][^:]*:(\d+):(?:\d+:)?\s*(?:fatal )?error:\s*(.*)$", ln)
        if not m:
            continue
        line_no, msg = int(m.group(1)), m.group(2)
        for pattern, en, nl in C_RULES:
            mm = re.search(pattern, ln)
            if mm:
                names = [g for g in mm.groups() if g]
                word = names[0] if names and re.search(r"undeclared|not declared", ln) else ""
                return Explanation("error", _fill(nl if dutch else en, mm), line_no, ln.strip(), word)
        generic = "De compiler ziet een fout: {0}" if dutch else "The compiler found an error: {0}"
        return Explanation("error", generic.format(msg), line_no, ln.strip())
    return None


def explain(language, error_text, dutch=False):
    """Explain an error. language is the name from highlight.language_for(); returns None when nothing is recognised."""
    if not error_text or not error_text.strip():
        return None
    if language == "python":
        return _python(error_text, dutch)
    if language == "javascript":
        return _javascript(error_text, dutch)
    if language == "c":
        return _c(error_text, dutch)
    if language in ("java", "bash"):
        from . import explain_more
        return explain_more.explain(language, error_text, dutch)
    return None

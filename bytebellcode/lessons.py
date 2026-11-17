"""Guided lessons for beginners (Learn mode): a course of short steps. Each step explains one idea with an example,
then asks for a small program that the exercise check verifies. A step opens when the one before it is done.
The check is the same as for the exercises (exercises.check), so the answer is the output of your program."""
import html
from dataclasses import dataclass
from pathlib import Path

from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

from . import exercises, runner
from .exercises import Exercise
from .i18n import is_dutch, tr


@dataclass
class Lesson:
    id: str
    title: str
    title_nl: str
    teach: str
    teach_nl: str
    example: str
    exercise: Exercise


def _ex(id_, text, text_nl, starter, cases):
    return Exercise("lesson-" + id_, id_, id_, text, text_nl, starter, cases)


COURSE = [
    Lesson("print", "1. Printing text", "1. Tekst afdrukken",
           "A program is a list of instructions. print() shows text on the screen. Text goes between quotes.",
           "Een programma is een lijst met opdrachten. print() laat tekst zien. Tekst staat tussen aanhalingstekens.",
           'print("Hello")\nprint("Second line")',
           _ex("print", "Print the text: I am learning to code", "Druk af: I am learning to code",
               "# your code here\n", [("", "I am learning to code")])),
    Lesson("variables", "2. Variables", "2. Variabelen",
           "A variable is a name for a value. name = value stores it; you can use the name later. f\"...{name}...\" puts a variable in text.",
           "Een variabele is een naam voor een waarde. naam = waarde bewaart hem; je kunt de naam later gebruiken. "
           "f\"...{naam}...\" zet een variabele in tekst.",
           'name = "Sam"\nage = 12\nprint(f"{name} is {age}")',
           _ex("variables", "Store 7 in a variable called apples and print: I have 7 apples",
               "Bewaar 7 in een variabele apples en druk af: I have 7 apples",
               "apples = 0\n# change the value above, then print the sentence with an f-string\n", [("", "I have 7 apples")])),
    Lesson("input", "3. Asking the user", "3. De gebruiker vragen",
           "input() waits for a line of text. int() turns text into a whole number so you can calculate with it.",
           "input() wacht op een regel tekst. int() maakt van tekst een geheel getal, zodat je ermee kunt rekenen.",
           'n = int(input())\nprint(n * 2)',
           _ex("input", "Read a number and print it times three.", "Lees een getal en druk het keer drie af.",
               "n = int(input())\n# print n times 3\n", [("2\n", "6"), ("10\n", "30"), ("-1\n", "-3")])),
    Lesson("if", "4. Decisions", "4. Beslissingen",
           "if runs code only when a test is true. else runs when it is not. The indented lines belong to the if.",
           "if voert code alleen uit als een test waar is. else als dat niet zo is. De ingesprongen regels horen bij de if.",
           'n = int(input())\nif n >= 0:\n    print("positive")\nelse:\n    print("negative")',
           _ex("if", "Read a number. Print big if it is 100 or more, otherwise small.",
               "Lees een getal. Druk big af als het 100 of meer is, anders small.",
               "n = int(input())\n", [("150\n", "big"), ("100\n", "big"), ("5\n", "small")])),
    Lesson("loops", "5. Loops", "5. Herhalen",
           "A for loop repeats code. range(1, 6) gives 1, 2, 3, 4, 5 (the end is not included).",
           "Een for-lus herhaalt code. range(1, 6) geeft 1, 2, 3, 4, 5 (het einde hoort er niet bij).",
           "for i in range(1, 6):\n    print(i)",
           _ex("loops", "Print the numbers 5 down to 1, each on its own line.", "Druk de getallen 5 tot en met 1 af, elk op een regel.",
               "# hint: range(5, 0, -1)\n", [("", "5\n4\n3\n2\n1")])),
    Lesson("lists", "6. Lists", "6. Lijsten",
           "A list holds several values: [1, 2, 3]. list[0] is the first. len(list) is the count. sum(list) adds them.",
           "Een lijst bevat meerdere waarden: [1, 2, 3]. lijst[0] is de eerste. len(lijst) is het aantal. sum(lijst) telt op.",
           "nums = [4, 8, 15]\nprint(len(nums), sum(nums))",
           _ex("lists", "Read 3 numbers (one per line) into a list and print their sum.",
               "Lees 3 getallen (een per regel) in een lijst en druk de som af.",
               "nums = []\nfor _ in range(3):\n    nums.append(int(input()))\n", [("1\n2\n3\n", "6"), ("10\n20\n30\n", "60")])),
    Lesson("functions", "7. Functions", "7. Functies",
           "A function is code with a name that you can use again. def name(parameters): ... return value.",
           "Een functie is code met een naam die je opnieuw kunt gebruiken. def naam(parameters): ... return waarde.",
           "def double(x):\n    return x * 2\n\nprint(double(4))",
           _ex("functions", "Write a function square(x) and print square(9).", "Schrijf een functie square(x) en druk square(9) af.",
               "def square(x):\n    pass\n\n", [("", "81")])),
    Lesson("while", "8. Repeat until", "8. Herhalen tot",
           "A while loop repeats as long as a test is true. Use it when you do not know how many rounds you need. break leaves the loop.",
           "Een while-lus herhaalt zolang een test waar is. Gebruik hem als je niet weet hoeveel rondes nodig zijn. break verlaat de lus.",
           "total = 0\nwhile True:\n    n = int(input())\n    if n == 0:\n        break\n    total += n\nprint(total)",
           _ex("while", "Read numbers until you get 0. Print the sum of the numbers before the 0.",
               "Lees getallen tot je 0 krijgt. Druk de som van de getallen voor de 0 af.",
               "total = 0\n# keep reading numbers with a while loop\n", [("3\n4\n0\n", "7"), ("5\n0\n", "5"), ("0\n", "0")])),
    Lesson("strings", "9. Text tricks", "9. Teksttrucs",
           "Text has handy tools: word.upper() makes capitals, len(word) counts the letters, word[0] is the first letter, word[::-1] reverses it.",
           "Tekst heeft handige gereedschappen: woord.upper() maakt hoofdletters, len(woord) telt de letters, woord[0] is de eerste letter, "
           "woord[::-1] draait om.",
           'word = "python"\nprint(word.upper())\nprint(len(word))\nprint(word[::-1])',
           _ex("strings", "Read a word. Print it in capitals, and on the next line print how many letters it has.",
               "Lees een woord. Druk het in hoofdletters af en druk op de volgende regel af hoeveel letters het heeft.",
               "word = input()\n", [("hello\n", "HELLO\n5"), ("Py\n", "PY\n2")])),
    Lesson("dicts", "10. Dictionaries", "10. Woordenboeken",
           "A dictionary stores pairs: a key and its value. counts[key] reads it, counts[key] = 1 writes it, counts.get(key, 0) gives 0 when the key is missing.",
           "Een woordenboek (dictionary) bewaart paren: een sleutel en zijn waarde. counts[sleutel] leest, counts[sleutel] = 1 schrijft, "
           "counts.get(sleutel, 0) geeft 0 als de sleutel er niet is.",
           'counts = {}\nfor word in ["a", "b", "a"]:\n    counts[word] = counts.get(word, 0) + 1\nprint(counts["a"])',
           _ex("dicts", "Read 5 words (one per line). Count them in a dictionary and print how many times apple was typed.",
               "Lees 5 woorden (een per regel). Tel ze in een woordenboek en druk af hoe vaak apple is getypt.",
               "counts = {}\nfor _ in range(5):\n    word = input()\n", [("apple\npear\napple\nfig\napple\n", "3"), ("pear\npear\npear\npear\npear\n", "0")])),
    Lesson("files", "11. Files", "11. Bestanden",
           'with open("name.txt", "w") as f writes a file; "r" reads it. f.write("text") writes, f.read() gives everything back. '
           "The with block closes the file for you.",
           'with open("naam.txt", "w") as f schrijft een bestand; "r" leest het. f.write("tekst") schrijft, f.read() geeft alles terug. '
           "Het with-blok sluit het bestand voor je.",
           'with open("note.txt", "w") as f:\n    f.write("hi")\nwith open("note.txt") as f:\n    print(f.read())',
           _ex("files", "Write the text hello file into a file called note.txt, read it back and print it.",
               "Schrijf de tekst hello file in een bestand note.txt, lees het terug en druk het af.",
               "# write first, then read\n", [("", "hello file")])),
    Lesson("classes", "12. Classes", "12. Klassen",
           "A class is a blueprint. __init__ runs when you make an object and stores its data in self. A method is a function inside the class.",
           "Een klasse is een bouwtekening. __init__ draait als je een object maakt en bewaart de gegevens in self. Een methode is een functie in de klasse.",
           'class Cat:\n    def __init__(self, name):\n        self.name = name\n\n    def meow(self):\n        return self.name + " says meow"\n\nprint(Cat("Tom").meow())',
           _ex("classes", 'Make a class Dog with a name. Its method speak() returns the name plus " says woof". Print Dog("Rex").speak().',
               'Maak een klasse Dog met een naam. De methode speak() geeft de naam plus " says woof" terug. Druk Dog("Rex").speak() af.',
               "class Dog:\n    pass\n\n", [("", "Rex says woof")])),
]
BY_ID = {lesson.id: lesson for lesson in COURSE}

# which lesson helps with which kind of error (Learn mode shows it under the explanation)
ERROR_LESSONS = {"NameError": "variables", "SyntaxError": "print", "IndentationError": "if", "TabError": "if", "TypeError": "input",
                 "ValueError": "input", "ZeroDivisionError": "input", "IndexError": "lists", "KeyError": "dicts",
                 "FileNotFoundError": "files", "AttributeError": "classes", "RecursionError": "functions", "UnboundLocalError": "functions"}


def lesson_for_error(error_title):
    """(number, Lesson) for a Python error name like 'NameError', or None."""
    lesson_id = ERROR_LESSONS.get((error_title or "").split(":")[0].strip())
    if lesson_id is None:
        return None
    lesson = BY_ID[lesson_id]
    return COURSE.index(lesson) + 1, lesson


def done_ids(settings):
    return [x for x in settings.value("lessons_done", [], type=list) if x in BY_ID]


def unlocked(done):
    """Indexes of the lessons that can be opened: the first one, and each one after a finished one."""
    return [i for i in range(len(COURSE)) if i == 0 or COURSE[i - 1].id in done]


def lesson_dir():
    return Path.home() / "ByteBell Code" / "lessons"


class LessonsDialog(QDialog):
    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.setWindowTitle(tr("Lessons"))
        self.resize(780, 520)
        self.done = done_ids(window.settings)
        self.list = QListWidget()
        self.list.setMaximumWidth(250)
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setTextFormat(self.text.textFormat().RichText)
        self.text.setStyleSheet("padding: 8px;")
        self.result = QLabel()
        self.result.setObjectName("card")
        self.result.setWordWrap(True)
        self.result.hide()
        self.open_button = QPushButton(tr("Open the exercise"))
        self.check_button = QPushButton(tr("Check my answer"))
        self.next_button = QPushButton(tr("Next lesson"))
        self.list.currentRowChanged.connect(self.show_lesson)
        self.open_button.clicked.connect(self.open_exercise)
        self.check_button.clicked.connect(self.check_answer)
        self.next_button.clicked.connect(self.go_next)
        right = QVBoxLayout()
        right.addWidget(self.text, 1)
        right.addWidget(self.result)
        buttons = QHBoxLayout()
        for b in (self.open_button, self.check_button, self.next_button):
            buttons.addWidget(b)
        right.addLayout(buttons)
        row = QHBoxLayout(self)
        row.addWidget(self.list)
        row.addLayout(right, 1)
        self.refresh_list()
        first_open = next((i for i in unlocked(self.done) if COURSE[i].id not in self.done), 0)
        self.list.setCurrentRow(first_open)

    def title_of(self, lesson):
        return lesson.title_nl if is_dutch() else lesson.title

    def refresh_list(self):
        row = self.list.currentRow()
        self.list.blockSignals(True)
        self.list.clear()
        open_rows = unlocked(self.done)
        for i, lesson in enumerate(COURSE):
            mark = "✔ " if lesson.id in self.done else ("○ " if i in open_rows else "🔒 ")
            self.list.addItem(QListWidgetItem(mark + self.title_of(lesson)))
        self.list.blockSignals(False)
        if row >= 0:
            self.list.setCurrentRow(row)

    def current(self):
        row = self.list.currentRow()
        return COURSE[row] if 0 <= row < len(COURSE) else None

    def is_open(self, lesson):
        return COURSE.index(lesson) in unlocked(self.done)

    def show_lesson(self, _row=None):
        lesson = self.current()
        self.result.hide()
        if lesson is None:
            return
        opened = self.is_open(lesson)
        for b in (self.open_button, self.check_button):
            b.setEnabled(opened)
        self.next_button.setEnabled(lesson.id in self.done and COURSE.index(lesson) < len(COURSE) - 1)
        if not opened:
            self.text.setText("<p>" + html.escape(tr("Finish the lesson before this one first.")) + "</p>")
            return
        teach = lesson.teach_nl if is_dutch() else lesson.teach
        task = lesson.exercise.text_nl if is_dutch() else lesson.exercise.text
        self.text.setText(f"<h3>{html.escape(self.title_of(lesson))}</h3><p>{html.escape(teach)}</p>"
                          f"<pre>{html.escape(lesson.example)}</pre><p><b>{html.escape(tr('Your turn'))}:</b> "
                          f"{html.escape(task).replace(chr(10), '<br>')}</p>")

    def open_exercise(self):
        lesson = self.current()
        if lesson is None or not self.is_open(lesson):
            return None
        path = exercises.prepare(lesson.exercise, lesson_dir())
        self.window.open_path(path)
        return path

    def check_answer(self):
        lesson = self.current()
        if lesson is None or not self.is_open(lesson):
            return None
        path = exercises.prepare(lesson.exercise, lesson_dir())
        editor = self.window.open_path(path)
        if editor is not None:
            self.window.save(editor)               # always check what is on screen
        python = runner.find_python()
        if python is None:
            self.show_result(tr("{tool} is not installed. Install it with: {hint}").format(tool="Python", hint=runner.install_hint("Python")), False)
            return False
        ok, results = exercises.check(lesson.exercise, path, python)
        if ok:
            if lesson.id not in self.done:
                self.done.append(lesson.id)
                self.window.settings.setValue("lessons_done", self.done)
                self.refresh_list()
            self.show_result("✔ " + tr("Correct! All {n} tests passed.").format(n=len(results)), True)
        else:
            bad = next(r for r in results if not r["ok"])
            lines = [tr("Not yet: {a} of {b} tests passed.").format(a=sum(r["ok"] for r in results), b=len(results))]
            lines.append(tr("Expected") + ": " + exercises.normalize(bad["expected"]).replace("\n", " / "))
            lines.append(tr("Your program printed") + ": " + (exercises.normalize(bad["got"]).replace("\n", " / ") or "-"))
            if bad["error"]:
                lines.append(bad["error"].splitlines()[-1])
            self.show_result("\n".join(lines), False)
        self.next_button.setEnabled(ok and COURSE.index(lesson) < len(COURSE) - 1)
        return ok

    def show_result(self, text, ok):
        self.result.setText(html.escape(text).replace("\n", "<br>"))
        self.result.show()

    def go_next(self):
        row = self.list.currentRow()
        if row + 1 < len(COURSE):
            self.list.setCurrentRow(row + 1)

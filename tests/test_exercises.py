import sys

from bytebellcode import exercises
from bytebellcode.exercises import BY_ID

SOLUTIONS = {
    "hello": "print('Hello, world!')\n",
    "sum": "print(int(input()) + int(input()))\n",
    "count": "for i in range(1, 11):\n    print(i)\n",
    "evenodd": "n = int(input())\nprint('even' if n % 2 == 0 else 'odd')\n",
    "max3": "print(max(int(input()), int(input()), int(input())))\n",
    "reverse": "print(input()[::-1])\n",
    "vowels": "print(sum(c in 'aeiouAEIOU' for c in input()))\n",
    "factorial": "import math\nprint(math.factorial(int(input())))\n",
    "fizzbuzz": ("for i in range(1, 16):\n    print('FizzBuzz' if i % 15 == 0 else 'Fizz' if i % 3 == 0 else "
                 "'Buzz' if i % 5 == 0 else i)\n"),
    "findbug": "total = 0\nfor i in range(1, 6):\n    total = total + i\nprint(total)\n",
}


def test_every_exercise_has_a_solution_that_passes(tmp_path):
    assert set(SOLUTIONS) == {i for i, e in BY_ID.items() if e.lang == "python"}
    for ex_id, code in SOLUTIONS.items():
        f = tmp_path / f"{ex_id}.py"
        f.write_text(code)
        ok, results = exercises.check(BY_ID[ex_id], f, sys.executable)
        assert ok, (ex_id, results)


def test_starters_do_not_pass_by_accident(tmp_path):
    for ex in exercises.EXERCISES:
        if ex.lang != "python":
            continue
        path = exercises.prepare(ex, tmp_path)
        ok, _ = exercises.check(ex, path, sys.executable)
        assert not ok, ex.id


def test_prepare_never_overwrites_work(tmp_path):
    ex = BY_ID["hello"]
    path = exercises.prepare(ex, tmp_path)
    path.write_text("print('mine')\n")
    assert exercises.prepare(ex, tmp_path).read_text() == "print('mine')\n"


def test_wrong_answer_reports_the_failing_case(tmp_path):
    f = tmp_path / "sum.py"
    f.write_text("print(int(input()) * int(input()))\n")
    ok, results = exercises.check(BY_ID["sum"], f, sys.executable)
    assert not ok and results[0]["got"].strip() == "12" and results[0]["expected"] == "7"


def test_infinite_loop_times_out(tmp_path):
    f = tmp_path / "loop.py"
    f.write_text("while True:\n    pass\n")
    ok, results = exercises.check(BY_ID["hello"], f, sys.executable, timeout=1)
    assert not ok and results[0]["error"] == "timeout"

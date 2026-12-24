"""Check the search by meaning and the second look with the real models, on made-up notes.

    <python with the packages> tests/real_model.py

This is a check by hand, not a unit test. It needs the packages, and both models in
`.cache/braaaain` of the home folder: `python3 -m braaaain download <settings file>`.
It uses a temporary index folder. On a Mac it also looks for network connections, and
searches with all network blocked. The exit code is 1 when a check fails.
"""

import dataclasses
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from braaaain.search import models, runner  # noqa: E402

# The example on the page of the second model, with its scores.
PLANET = "Which planet is known as the Red Planet?"
PASSAGES = {
    "Venus is often called Earth's twin because of its similar size and proximity.": 6.59,
    "Mars, known for its reddish appearance, is often referred to as the Red Planet.": 10.50,
    "Jupiter, the largest planet in our solar system, has a prominent red spot.": 8.56,
    "Saturn, famous for its rings, is sometimes mistaken for the Red Planet.": 10.00,
}
MODELS = Path.home() / ".cache" / "braaaain" / "models"
THIRSTY = "Which plants get thirsty?"  # No word of it is in the sample notes.
LADDER = "Where did I put the ladder for painting the wall?"
QUESTIONS = [THIRSTY, LADDER, "Where is the spare key?", "brown crust", "locked out"]
BLOCKED = ["sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"]
CONTROL = """
import socket, time
s = socket.socket()
s.bind(("127.0.0.1", 0))
s.listen()
time.sleep(3)
"""

failed = []


def show(name, passed, extra=""):
    print(f"{'pass' if passed else 'FAIL'}: {name}{extra}")
    if not passed:
        failed.append(name)


def make_notes(folder):
    shutil.copytree(ROOT / "samples" / "notes", folder)
    # 2 long sections with the same start; only one ends with the answer.
    dough = "Feed the sourdough starter with equal weights of flour and water. "
    end = "On the last evening my passport was stolen from the hotel room."
    for name, last in (("no-end", dough), ("end", end)):
        (folder / f"{name}.md").write_text(f"# Log\n\n{dough * 180}\n\n{last}\n", encoding="utf-8")
    # All of these are in both lists for a question about a ladder and a wall.
    for number in range(60):
        (folder / f"wall-{number}.md").write_text(
            f"Painting the wall, day {number}: the ladder was put away.\n", encoding="utf-8"
        )


def start(settings, question, before=()):
    command = [*before, sys.executable, "-m", "braaaain", "search", settings, question]
    return subprocess.Popen(
        [*map(str, command), "--json"],
        cwd=ROOT,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def finish(process):
    output, messages = process.communicate()
    if process.returncode or "is off" in messages:
        sys.exit(f"the search failed: {messages}")
    return json.loads(output)


def connections(process):
    """Look until the process ends. Return (the looks, the looks that saw a connection)."""
    looks = seen = 0
    while process.poll() is None:
        found = subprocess.run(
            ["lsof", "-nP", "-a", "-i", "-p", str(process.pid)], capture_output=True, text=True
        )
        looks += 1
        seen += bool(found.stdout.strip())
    return looks, seen


def check_engine():
    """The way of use in SPEED.md, written a second time apart from `runner.py`."""
    import numpy

    model = models.MEANING["snowflake-arctic-embed-s"]
    engine = runner.load(runner.Engine, model, MODELS)

    def expected(text):
        ids = numpy.array([engine.tokenizer.encode(text).ids])
        values = {
            "input_ids": ids,
            "attention_mask": numpy.ones_like(ids),
            "token_type_ids": numpy.zeros_like(ids),
        }
        row = engine.session.run(None, values)[0][0][0]
        return row / numpy.sqrt((row * row).sum())

    def same(vector, text):
        return numpy.allclose(numpy.frombuffer(vector, "f"), expected(text), atol=1e-5)

    before = "Represent this sentence for searching relevant passages: "
    show("a note is its first token, with length 1", same(engine.vector(THIRSTY), THIRSTY))
    show("a question has its text in front", same(engine.question(THIRSTY), before + THIRSTY))
    # Each "stone" is 1 token, and 2 marks are added.
    fits = [engine.fits("stone " * count) for count in (510, 511, 5000)]
    show("the engine knows the real length of a text", fits == [True, False, False])


def check_best_part():
    """`best` names the part with the closest vector, in each section of a table."""
    engine = runner.load(runner.Engine, models.MEANING["snowflake-arctic-embed-s"], MODELS)
    dough, wall, end = "Feed the sourdough.", "Paint the wall.", "My passport was stolen."
    sections = [[dough, end, wall], [end], [wall, dough, dough, end], [end, wall]]
    table = engine.table([b"".join(map(engine.vector, parts)) for parts in sections])
    asked = engine.question("Did a thief take my travel documents?")
    best = [engine.best(table, number, asked) for number in range(len(sections))]
    show("the best part of each section", best == [1, 0, 3, 0], f": {best}")


def check_second_look():
    second = runner.load(runner.SecondLook, models.SECOND_LOOK, MODELS)
    scores = [second.score(PLANET, passage) for passage in PASSAGES]
    page = list(PASSAGES.values())
    near = all(abs(one - other) <= 0.1 for one, other in zip(scores, page))
    show("the scores of the model page", near, f": {[round(x, 2) for x in scores]}")
    order = [sorted(range(4), key=lambda n: -found[n]) for found in (scores, page)]
    show("the order of the model page", order[0] == order[1])
    # Only the text is cut: its end does not count, and the question is read whole.
    second.model = dataclasses.replace(second.model, tokens=40)
    long = [f"{next(iter(PASSAGES))} {'stone ' * 60}{end}" for end in ("", "Mars " * 20)]
    show("a long text is cut", second.score(PLANET, long[0]) == second.score(PLANET, long[1]))
    # Each " stone" is 1 token, and 2 marks are added.
    reads = [second.reads(" stone" * count) for count in (510, 511, 5000)]
    show("a question of over 512 tokens is not read", reads == [True, False, False])
    whole = " stone" * 30
    different = second.score(whole + " Mars", long[0]) != second.score(whole + " Venus", long[0])
    show("the end of a long question counts", different)


def main():
    if not MODELS.is_dir():
        sys.exit("no model: python3 -m braaaain download <settings file>")
    check_engine()
    check_best_part()
    check_second_look()
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder).resolve()
        make_notes(base / "notes")
        (base / "index").mkdir()
        shutil.copytree(MODELS, base / "index" / "models")
        settings = base / "settings.toml"
        settings.write_text('notes = ["notes"]\n[search]\nfolder = "index"\n', encoding="utf-8")
        results = {question: finish(start(settings, question)) for question in QUESTIONS}

        def places(question):
            return [(result["path"], result["line"]) for result in results[question]]

        words = subprocess.run(
            [sys.executable, "-S", "-m", "braaaain", "search", settings, THIRSTY, "--json"],
            cwd=ROOT,
            capture_output=True,
            text=True,
        )
        watering = ("balcony-garden.md", 5)
        show("AC8: found by its meaning", watering in places(THIRSTY))
        show("AC8: not found by words", json.loads(words.stdout) == [])
        stolen = finish(start(settings, "Did a thief take my travel documents?"))
        paths = [result["path"] for result in stolen]
        found = "end.md" in paths and "no-end.md" not in paths
        show("a long section is found by its end, not by its start", found)
        (base / "notes" / "steps.md").write_text(
            "The tall metal steps for decorating are behind the shed.\n", encoding="utf-8"
        )
        found = finish(start(settings, LADDER))
        show("60 notes match by words and by meaning", len(found) == 5)
        # The new note can be a result of each question.
        results = {question: finish(start(settings, question)) for question in QUESTIONS}
        if sys.platform == "darwin":
            control = subprocess.Popen([sys.executable, "-c", CONTROL])
            time.sleep(0.5)
            show("the look sees a socket of another program", connections(control)[1] > 0)
            looks = seen = 0
            for question in QUESTIONS:
                process = start(settings, question)
                now = connections(process)
                looks, seen = looks + now[0], seen + now[1]
                same = finish(process) == results[question]
                blocked = finish(start(settings, question, BLOCKED)) == results[question]
                show("the same results again, and with the network blocked", same and blocked)
            show("AC4: no connection", looks > 0 and not seen, f" in {looks} looks at 5 searches")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()

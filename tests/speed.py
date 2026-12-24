"""Time the whole search command: 19 of 20 questions take 2.0 seconds or less.

    python3 tests/speed.py                    10,000 made-up sections
    python3 tests/speed.py --sections 30000   another number of them
    python3 tests/speed.py --long             each section has 300 to 600 words
    python3 tests/speed.py <settings file>    your notes and the first 20 questions
                                              of your questions file

With the packages and both models in `.cache/braaaain` of the home folder, the made-up
notes are searched with all 3 steps, else with those that can run.

This is a check by hand, not a unit test. The time is from the start of the command
to its end. A search before the 20 brings the index up to date and is not counted.
It prints numbers only: no question, note or path. The exit code is 1 when it is too
slow.
"""

import argparse
import json
import random
import re
import subprocess
import sys
import tempfile
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUESTIONS = 20
IN_TIME = 19
LIMIT = 2.0  # seconds
SECTIONS_PER_NOTE = 7


def make_notes(folder, sections, long=False):
    """Write made-up notes, the same ones each time, and return their questions."""
    chance = random.Random(1)
    # Real words: the model reads a made-up word as many short pieces.
    texts = [ROOT / "README.md", ROOT / "LICENSE", *sorted(ROOT.glob(".harness/**/*.md"))]
    text_of_repo = " ".join(file.read_text(encoding="utf-8") for file in texts)
    words = sorted(set(re.findall(r"[a-z]{2,}", text_of_repo.lower())))
    chance.shuffle(words)
    # As in real text, some words are common and most are rare.
    weights = [1 / place for place in range(1, len(words) + 1)]

    def text(count):
        return " ".join(chance.choices(words, weights, k=count))

    folder.mkdir()
    for first in range(0, sections, SECTIONS_PER_NOTE):
        blocks = []
        for number in range(min(SECTIONS_PER_NOTE, sections - first)):
            # As in the speed test S0: middle length about 93 words, a few very long.
            length = min(3400, int(chance.lognormvariate(4.5, 1.1)) + 1)
            if long:  # Each part that the second look reads is as long as a part can be.
                length = chance.randint(300, 600)
            blocks.append(f"{'##' if number else '#'} {text(3)}\n\n{text(length)}\n")
        (folder / f"note-{first}.md").write_text("\n".join(blocks), encoding="utf-8")
    return [f"{text(8)}?" for _ in range(QUESTIONS)]


def search(settings, question):
    """Run the search command and return its seconds."""
    command = [sys.executable, "-m", "braaaain", "search", str(settings), question]
    start = time.perf_counter()
    run = subprocess.run(
        command, cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True
    )
    seconds = time.perf_counter() - start
    if run.returncode:
        sys.exit(f"the search failed: {run.stderr}")
    if "search by meaning is off" in run.stderr:
        return seconds, "search by words only"
    look = "no second look" if "is off" in run.stderr else "the second look"
    return seconds, f"search by words and by meaning, {look}"


def measure(settings, questions):
    """Print the times, and return True when the search is fast enough."""
    first, steps = search(settings, questions[0])
    print(steps)
    print(f"first search, with the index update: {first:.2f} s (not counted)")
    times = sorted(search(settings, question)[0] for question in questions)
    in_time = sum(seconds <= LIMIT for seconds in times)
    passed = in_time >= IN_TIME
    print(f"middle: {times[len(times) // 2]:.2f} s")
    print(f"{IN_TIME} of {QUESTIONS} took up to: {times[IN_TIME - 1]:.2f} s")
    print(f"slowest: {times[-1]:.2f} s")
    print(f"{in_time} of {QUESTIONS} in {LIMIT} s: {'pass' if passed else 'FAIL'}")
    return passed


def main():
    parser = argparse.ArgumentParser(description="Time the search command.")
    parser.add_argument("settings", nargs="?", type=Path)
    parser.add_argument("--sections", type=int, default=10_000)
    parser.add_argument("--long", action="store_true")
    chosen = parser.parse_args()
    if chosen.settings:
        settings = chosen.settings.resolve()
        values = tomllib.loads(settings.read_text(encoding="utf-8"))
        text = (settings.parent / values["questions"]).read_text(encoding="utf-8")
        questions = [json.loads(x)["question"] for x in text.split("\n") if x.strip()]
        if len(questions) < QUESTIONS:
            sys.exit(f"the questions file needs {QUESTIONS} questions")
        sys.exit(not measure(settings, questions[:QUESTIONS]))
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        questions = make_notes(base / "notes", chosen.sections, chosen.long)
        models = Path.home() / ".cache" / "braaaain" / "models"
        if models.is_dir():
            (base / "index").mkdir()
            (base / "index" / "models").symlink_to(models)
        settings = base / "settings.toml"
        settings.write_text(
            'notes = ["notes"]\n[search]\nfolder = "index"\n', encoding="utf-8"
        )
        print(f"{chosen.sections} made-up {'long ' if chosen.long else ''}sections")
        passed = measure(settings, questions)
    sys.exit(not passed)


if __name__ == "__main__":
    main()

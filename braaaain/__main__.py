"""`python3 -m braaaain <settings file>`: score the questions and print a table."""

import json
import re
import sys
import tomllib
from pathlib import Path

from braaaain.methods import keyword


def read_notes(folders):
    """Map each Markdown file to (its path in the notes folder, its lines)."""
    notes = {}
    for folder in folders:
        for path in sorted(folder.rglob("*.md")):
            name = path.relative_to(folder)
            hidden = any(part.startswith(".") for part in name.parts)
            if path.is_file() and not path.is_symlink() and not hidden:
                lines = path.read_text(encoding="utf-8").splitlines()
                notes[str(path)] = (name.with_suffix("").as_posix(), lines)
    return notes


def heading_at(lines, number):
    """The nearest heading at or above the line, or "" when there is none."""
    for line in reversed(lines[:number]):
        match = re.match(r"#{1,6}\s+(.*)", line)
        if match:
            return match[1].strip()
    return ""


def found(question, results, notes):
    """True when an expected section is in the first 5 results."""
    expected = {
        (section["note"].removesuffix(".md"), section["heading"].casefold())
        for section in question["expected"]
    }
    for note, line in results[:5]:
        name, lines = notes[note]
        if (name, heading_at(lines, line).casefold()) in expected:
            return True
    return False


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -m braaaain <settings file>")
    settings_file = Path(sys.argv[1])
    settings = tomllib.loads(settings_file.read_text(encoding="utf-8"))
    base = settings_file.parent
    notes = read_notes([base / folder for folder in settings["notes"]])
    text = (base / settings["questions"]).read_text(encoding="utf-8")
    questions = [json.loads(line) for line in text.splitlines() if line.strip()]
    if not questions:
        sys.exit("no questions to score")

    lines_of = {note: lines for note, (_, lines) in notes.items()}
    count = sum(
        found(question, keyword.search(lines_of, question["question"]), notes)
        for question in questions
    )
    print("| Method | As asked |")
    print("|---|---|")
    print(f"| Keyword | {count} of {len(questions)} ({count / len(questions):.0%}) |")


if __name__ == "__main__":
    main()

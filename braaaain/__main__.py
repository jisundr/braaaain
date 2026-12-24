"""`python3 -m braaaain <settings file>`: score the questions and print a table."""

import json
import sys
from pathlib import Path

from braaaain import settings
from braaaain.methods import keyword
from braaaain.questions import check


def read_notes(folders):
    """Map each Markdown file to (its path in the notes folder, its lines)."""
    notes = {}
    for folder in folders:
        for path in sorted(folder.rglob("*.md")):
            name = path.relative_to(folder)
            hidden = any(part.startswith(".") for part in name.parts)
            if path.is_file() and not path.is_symlink() and not hidden:
                lines = path.read_text(encoding="utf-8-sig").splitlines()
                notes[str(path)] = (name.with_suffix("").as_posix(), lines)
    return notes


def found(targets, results):
    """True when a result in the first 5 is in an expected section."""
    return any(
        note == file and start <= line < end
        for note, line in results[:5]
        for file, start, end in targets
    )


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -m braaaain <settings file>")
    chosen = settings.load(Path(sys.argv[1]))
    notes = read_notes(chosen.notes)
    text = chosen.questions.read_text(encoding="utf-8")
    questions = [json.loads(line) for line in text.splitlines() if line.strip()]

    lines_of = {note: lines for note, (_, lines) in notes.items()}
    scored, no_answer = [], 0
    for question in questions:
        reason, targets = check(question, notes)
        if reason:
            print(f"refused {question.get('id')}: {reason}", file=sys.stderr)
        elif targets:
            scored.append((question, targets))
        else:
            no_answer += 1
    if not scored:
        sys.exit("no questions to score")

    count = sum(
        found(targets, keyword.search(lines_of, question["question"]))
        for question, targets in scored
    )
    print("| Method | As asked |")
    print("|---|---|")
    print(f"| Keyword | {count} of {len(scored)} ({count / len(scored):.0%}) |")
    print(f"\nno-answer questions: {no_answer}")


if __name__ == "__main__":
    main()

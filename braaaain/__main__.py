"""`python3 -m braaaain <settings file>`: score the questions and print a table."""

import json
import sys
from pathlib import Path

from braaaain import report, settings
from braaaain.methods import keyword, qmd
from braaaain.questions import check
from braaaain.score import score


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


def score_qmd(folders, notes, scored):
    """Return (Scores, "incomplete" or None when not installed; the qmd version)."""
    command = qmd.installed()
    if not command:
        return None, "not run"
    version = "not run"
    try:
        version = qmd.version(command)
        qmd.index(command, folders)
        return score(qmd.searcher(command), notes, scored), version
    except qmd.QmdError as error:
        print(f"qmd incomplete: {error}", file=sys.stderr)
        return report.INCOMPLETE, version


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -m braaaain <settings file>")
    chosen = settings.load(Path(sys.argv[1]))
    notes = read_notes(chosen.notes)
    text = chosen.questions.read_text(encoding="utf-8")
    questions = [json.loads(line) for line in text.splitlines() if line.strip()]

    lines_of = {note: lines for note, (_, lines) in notes.items()}
    scored, refused, no_answer = [], 0, 0
    for question in questions:
        reason, targets = check(question, notes)
        if reason:
            refused += 1
            print(f"refused {question.get('id')}: {reason}", file=sys.stderr)
        elif targets:
            scored.append((question, targets))
        else:
            no_answer += 1
    if not scored:
        sys.exit("no questions to score")

    results = {}
    if "keyword" in chosen.methods:
        results["keyword"] = score(keyword.search, lines_of, scored)
    qmd_version = "not run"
    if "qmd" in chosen.methods:
        results["qmd"], qmd_version = score_qmd(chosen.notes, lines_of, scored)
    counts = (len(scored), refused, no_answer)
    text = report.table(results, counts, questions, notes, qmd_version)
    report.save(chosen.output, text, results)
    print(text, end="")


if __name__ == "__main__":
    main()

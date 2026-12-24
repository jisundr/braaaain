"""`python3 -m braaaain <settings file>`: score the questions and print a table."""

import json
import sys
import traceback
from collections import Counter
from pathlib import Path

from braaaain import passes, report, settings
from braaaain.methods import agent, keyword, qmd
from braaaain.questions import check
from braaaain.score import score
from braaaain.sections import split


def read_notes(folders):
    """Map each Markdown file to (its path in the notes folder, its lines)."""
    notes = {}
    for folder in folders:
        for path in sorted(folder.rglob("*.md")):
            name = path.relative_to(folder)
            hidden = any(part.startswith(".") for part in name.parts)
            inside = path.resolve().is_relative_to(folder.resolve())
            if path.is_file() and not path.is_symlink() and inside and not hidden:
                lines = split(path.read_text(encoding="utf-8-sig", errors="replace"))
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


def score_agent(config, folders, notes, scored, test, saved):
    """Return (Scores, "incomplete" or None when not run; the agent model)."""
    try:
        import anthropic  # An optional package: only the agent needs it.
    except ImportError:
        print("grep agent not run: install the anthropic package", file=sys.stderr)
        return None, "not run"
    # With no topic, both versions are the same text and take one search.
    searches = sum(2 if question.get("context") else 1 for question, _ in scored)
    searches *= config.passes
    if not agent.approved(config, searches):
        return None, "not run"
    method = agent.Agent(anthropic, config, folders, notes)
    try:
        scores = passes.run(
            method.search, notes, scored, config.passes, lambda: method.waited, Exception
        )
    # Any error: a crash here must not lose the scores and passes that are paid for.
    except Exception as error:
        if not isinstance(error, agent.Incomplete):
            traceback.print_exc()
        print(f"grep agent incomplete at ${method.cost:.2f}: {error}", file=sys.stderr)
        scores = error.finished
        if not scores:
            return report.INCOMPLETE, config.model
        print("its finished passes are in the details file, for add_to", file=sys.stderr)
    scores.cost = method.cost
    if saved:
        scores = passes.join(saved, scores)
    passes.record(scores, test)
    return scores, config.model


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 -m braaaain <settings file>")
    chosen = settings.load(Path(sys.argv[1]))
    # A model without prices stops the run before any search.
    config = agent.config(chosen.agent) if "agent" in chosen.methods else None
    notes = read_notes(chosen.notes)
    text = chosen.questions.read_text(encoding="utf-8")
    questions = [json.loads(line) for line in split(text) if line.strip()]

    lines_of = {note: lines for note, (_, lines) in notes.items()}
    scored, refused, no_answer = [], 0, 0
    copies = Counter(str(question.get("id")) for question in questions)
    for question in questions:
        reason, targets = check(question, notes)
        name = question.get("id")
        if not reason and (not isinstance(name, str) or copies[name] > 1):
            reason = "the id is missing or not unique"
        if reason:
            refused += 1
            print(f"refused {question.get('id')}: {reason}", file=sys.stderr)
        elif targets:
            scored.append((question, targets))
        else:
            no_answer += 1
    if not scored:
        sys.exit("no questions to score")

    # A saved run that does not fit stops the tool before any search.
    test, saved = None, None
    if config:
        questions_print, notes_print = report.fingerprints(questions, notes)
        test = {"questions": questions_print, "notes": notes_print, **config.test()}
        if "add_to" in chosen.agent:
            file = Path(sys.argv[1]).parent / str(chosen.agent["add_to"])
            saved = passes.load(file, test)

    results = {}
    if "keyword" in chosen.methods:
        results["keyword"] = score(keyword.search, lines_of, scored)
    qmd_version = "not run"
    if "qmd" in chosen.methods:
        results["qmd"], qmd_version = score_qmd(chosen.notes, lines_of, scored)
    agent_model = "not run"
    if config:
        results["agent"], agent_model = score_agent(
            config, chosen.notes, lines_of, scored, test, saved
        )
    counts = (len(scored), refused, no_answer)
    text = report.table(results, counts, questions, notes, qmd_version, agent_model)
    report.save(chosen.output, text, results)
    print(text, end="")


if __name__ == "__main__":
    main()

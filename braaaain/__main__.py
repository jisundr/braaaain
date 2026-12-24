"""`python3 -m braaaain <settings file>`: score the questions and print a table.

`python3 -m braaaain search <settings file> "<question>" [--json]`: print the best
sections.

`python3 -m braaaain download <settings file>`: download the models of the search.
"""

import json
import signal
import sys
import traceback
from collections import Counter
from pathlib import Path

from braaaain import passes, report, sections, settings
from braaaain.methods import agent, keyword, qmd
from braaaain.questions import check
from braaaain.score import name_places, score
from braaaain.search import index, models, output, steps
from braaaain.sections import split


class CtrlC:
    """The first Ctrl-C stops the searches. A later one must not stop the save."""

    pressed = False

    def __call__(self, *_):
        ignore_ctrl_c()
        self.pressed = True
        raise KeyboardInterrupt("interrupted")


def ignore_ctrl_c():
    signal.signal(signal.SIGINT, signal.SIG_IGN)


def read_notes(folders):
    """Map each Markdown file to (its path in the notes folder, its lines)."""
    notes = {}
    for folder in folders:
        for path, _ in sorted(index.note_files(folder)):
            name = path.relative_to(folder)
            lines = split(path.read_text(encoding="utf-8-sig", errors="replace"))
            notes[str(path)] = (name.with_suffix("").as_posix(), lines)
    return notes


def score_keyword(folders, notes, scored, test):
    """Return (Scores, None)."""
    scores = score(keyword.search, notes, scored)
    name_places(scores, folders)
    passes.record(scores, test)
    return scores, None


def score_search(name, search_settings, notes, scored, test):
    """Score the search with the steps up to `name`.

    Return (Scores or None when a model it needs is not here, None).
    """
    engines = steps.start(search_settings, name)
    if not steps.can_run(name, engines):  # Never the score of another step in its row.
        return None, None
    folders = search_settings.notes
    # The index is brought up to date once, so that is not in the time of a search.
    with steps.opened(search_settings, engines) as tools:
        if not steps.can_run(name, tools):
            return None, None

        def find(_, text):
            results = steps.STEPS[name](tools, text)
            return [(str(Path(r["folder"], r["path"])), r["line"]) for r in results]

        try:
            scores = score(find, notes, scored)
        except models.Off as reason:  # The second look cannot do one of the questions.
            steps.say_off(name, reason, meaning=False)
            return None, None
    name_places(scores, folders)
    passes.record(scores, test)
    return scores, None


def score_qmd(folders, notes, scored, test):
    """Return (Scores, "incomplete" or None when not installed; the qmd version)."""
    command = qmd.installed()
    if not command:
        return None, "not run"
    version = "not run"
    try:
        version = qmd.version(command)
        qmd.index(command, folders)
        scores = score(qmd.searcher(command), notes, scored)
        name_places(scores, folders)
        passes.record(scores, {**test, "qmd version": version})
        return scores, version
    except (qmd.QmdError, KeyboardInterrupt) as error:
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
            method.search,
            notes,
            scored,
            config.passes,
            lambda: method.waited,
            (Exception, KeyboardInterrupt),
        )
        # The agent is the last method: only the save is left.
        ignore_ctrl_c()
    # Any error: a crash here must not lose the scores and passes that are paid for.
    except (Exception, KeyboardInterrupt) as error:
        if not isinstance(error, (agent.Incomplete, KeyboardInterrupt)):
            traceback.print_exc()
        print(f"grep agent incomplete at ${method.cost:.2f}: {error}", file=sys.stderr)
        scores = error.finished
        if not scores:
            return report.INCOMPLETE, config.model
        print("its finished passes are in the details file, for add_to", file=sys.stderr)
    scores.cost = method.cost
    name_places(scores, folders)
    if saved:
        scores = passes.join(saved, scores)
    passes.record(scores, test)
    return scores, config.model


def search(settings_file, question, as_json):
    chosen = settings.load_search(settings_file)
    engines = steps.start(chosen, may_ask=True)
    with steps.opened(chosen, engines) as tools:
        results = steps.search(tools, question)
    show = output.as_json if as_json else output.as_text
    print(show(results), end="")


def download(settings_file):
    chosen = settings.load_search(settings_file)
    needed = steps.models_of(chosen)
    try:
        models.download(chosen.models_folder, needed)
    except models.Off as reason:
        sys.exit(f"stop: {reason}")
    print(f"on this computer: {models.names(needed)}, in {chosen.models_folder}")


def run(command, *arguments):
    """Run a command that saves as it goes, so Ctrl-C needs only a message."""
    try:
        command(*arguments)
    except KeyboardInterrupt:
        print("stopped", file=sys.stderr)
        sys.exit(130)  # The usual exit code after Ctrl-C.


def main():
    if sys.argv[1:2] == ["download"] and len(sys.argv) == 3:
        return run(download, Path(sys.argv[2]))
    if sys.argv[1:2] == ["search"] and len(sys.argv) >= 4:
        if sys.argv[4:] in ([], ["--json"]):
            return run(search, Path(sys.argv[2]), sys.argv[3], bool(sys.argv[4:]))
    if len(sys.argv) != 2 or sys.argv[1] in ("search", "download"):
        sys.exit(
            "usage: python3 -m braaaain <settings file>\n"
            '       python3 -m braaaain search <settings file> "<question>" [--json]\n'
            "       python3 -m braaaain download <settings file>"
        )
    chosen = settings.load(Path(sys.argv[1]))
    # A model without prices stops the run before any search.
    config = agent.config(chosen.agent) if "agent" in chosen.methods else None
    # So does an index folder that is not safe.
    search_settings = None
    if set(steps.STEPS) & set(chosen.methods):
        search_settings = settings.load_search(Path(sys.argv[1]))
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
    questions_print, notes_print = report.fingerprints(questions, notes)
    test = {
        "questions": questions_print,
        "notes": notes_print,
        # A saved place names its folder by number, so the order counts too.
        "notes folders": report.fingerprint(
            (number, name)
            for number, folder in enumerate(chosen.notes, 1)
            for note, (name, _) in notes.items()
            if Path(note).is_relative_to(folder)
        ),
        "section rule": sections.RULE,
    }
    agent_test, saved = None, None
    if config:
        agent_test = {**test, **config.test()}
        if "add_to" in chosen.agent:
            file = Path(sys.argv[1]).parent / str(chosen.agent["add_to"])
            saved = passes.load(file, agent_test)

    runs = {
        "keyword": lambda: score_keyword(chosen.notes, lines_of, scored, test),
        "search-1": lambda: score_search(
            "search-1", search_settings, lines_of, scored, test
        ),
        "search-2": lambda: score_search(
            "search-2", search_settings, lines_of, scored, test
        ),
        "search-3": lambda: score_search(
            "search-3", search_settings, lines_of, scored, test
        ),
        "qmd": lambda: score_qmd(chosen.notes, lines_of, scored, test),
        "agent": lambda: score_agent(
            config, chosen.notes, lines_of, scored, agent_test, saved
        ),
    }
    results, versions = {}, {}
    ctrl_c = CtrlC()
    signal.signal(signal.SIGINT, ctrl_c)
    for method in runs:
        if method in chosen.methods and not ctrl_c.pressed:
            try:
                results[method], versions[method] = runs[method]()
            except KeyboardInterrupt:
                results[method] = report.INCOMPLETE
    ignore_ctrl_c()
    qmd_version = versions.get("qmd", "not run")
    agent_model = versions.get("agent", "not run")
    counts = (len(scored), refused, no_answer)
    text = report.table(results, counts, questions, notes, qmd_version, agent_model)
    print(text, end="", flush=True)
    failed = 0
    try:
        report.save(chosen.output, text, results)
    except OSError as error:
        print(f"could not save the scores: {error}", file=sys.stderr)
        failed = 1
    if ctrl_c.pressed:
        print("interrupted: the scores are incomplete", file=sys.stderr)
        failed = 130  # The usual exit code after Ctrl-C.
    sys.exit(failed)


if __name__ == "__main__":
    main()

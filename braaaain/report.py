"""The score table and the details file.

The table holds numbers only: no question text, note name, heading or id.
"""

import datetime
import hashlib
import json

from braaaain.score import VERSIONS

METHODS = {"keyword": "Keyword", "agent": "Grep agent", "qmd": "qmd"}

COLUMNS = [
    "Method",
    "As asked",
    "With topic",
    "Lowest-highest, as asked",
    "Lowest-highest, with topic",
    "Time per search",
    "Cost",
]

# A method that started and failed has no score.
INCOMPLETE = "incomplete"

# The fields of a question that can change a score.
FIELDS = (
    "id",
    "question",
    "context",
    "in_notes",
    "expected",
    "answer_checked",
    "approved",
)


def fingerprint(items):
    """A short hash of the items, in any order."""
    texts = sorted(json.dumps(item, sort_keys=True) for item in items)
    return hashlib.sha256("\n".join(texts).encode()).hexdigest()[:12]


def fingerprints(questions, notes):
    """`notes` maps a file to (its path in the notes folder, its lines)."""
    return (
        fingerprint({key: item.get(key) for key in FIELDS} for item in questions),
        fingerprint(notes.values()),
    )


def row(name, scores):
    """The cells of one method; `scores` is None when it did not run, or INCOMPLETE."""
    if scores is None:
        return [name, "not run", "not run", "-", "-", "-", "-"]
    if scores == INCOMPLETE:
        return [name, INCOMPLETE, INCOMPLETE, "-", "-", "-", "-"]
    cells = [name]
    for version in VERSIONS:
        found = [line["found"] for line in scores.details if line["version"] == version]
        cells.append(f"{sum(found)} of {len(found)} ({sum(found) / len(found):.0%})")
    cost = "$0" if scores.cost is None else f"${scores.cost:.2f}"
    return cells + ["-", "-", f"{scores.seconds:.1f} s", cost]


def table(results, counts, questions, notes, qmd_version, agent_model):
    """The score table and its footer. `results` maps a method to its Scores or INCOMPLETE."""
    rows = [COLUMNS, ["---"] * len(COLUMNS)]
    rows += [row(name, results.get(method)) for method, name in METHODS.items()]
    questions_print, notes_print = fingerprints(questions, notes)
    scored, refused, no_answer = counts
    footer = {
        "date": datetime.date.today().isoformat(),
        "qmd version": qmd_version,
        "agent model": agent_model,
        "scored questions": scored,
        "refused questions": refused,
        "no-answer questions": no_answer,
        "questions fingerprint": questions_print,
        "notes fingerprint": notes_print,
    }
    lines = ["| " + " | ".join(cells) + " |" for cells in rows]
    lines.append("")
    lines += [f"- {label}: {value}" for label, value in footer.items()]
    return "\n".join(lines) + "\n"


def save(folder, text, results):
    """Write the table and the details of this run; no earlier run is replaced."""
    folder.mkdir(parents=True, exist_ok=True)
    run = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    with open(folder / f"scores-{run}.md", "x", encoding="utf-8") as file:
        file.write(text)
    with open(folder / f"details-{run}.jsonl", "x", encoding="utf-8") as file:
        for method, scores in results.items():
            if scores in (None, INCOMPLETE):
                continue
            for line in scores.details:
                file.write(json.dumps({"method": method, **line}) + "\n")

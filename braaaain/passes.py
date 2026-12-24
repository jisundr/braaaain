"""Several passes of the grep agent, and passes added to a saved run."""

import json
import sys

from braaaain.score import Scores, score


def run(search, notes, scored, passes, waited, stop):
    """Score `passes` times. The result counts its passes from 1.

    On the error `stop`, `error.finished` has the finished passes, or None.
    """
    details, seconds, searches = [], 0.0, 0
    for number in range(1, passes + 1):
        try:
            one = score(search, notes, scored, waited)
        except stop as error:
            error.finished = None
            if searches:
                error.finished = Scores(
                    details, seconds / searches, searches=searches, incomplete=True
                )
            raise
        details += [{**line, "pass": number} for line in one.details]
        seconds += one.seconds * one.searches
        searches += one.searches
    return Scores(details, seconds / searches, searches=searches)


def load(path, test):
    """The agent results of a saved details file.

    Exit when there are none, when they have no places, or when `test` differs
    from the test of that run.
    """
    try:
        lines = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        lines = [line for line in lines if line.pop("method") == "agent"]
        runs = [line.pop("run") for line in lines]
        saved, totals = runs[0]["test"], runs[0]["totals"]
        # The first version of the tool saved no rule and no places.
        if saved.get("section rule") != test["section rule"]:
            sys.exit(
                "stop: cannot add passes: the saved run has another section rule, "
                "so its scores do not compare. Start a new run without add_to"
            )
        if not all(isinstance(line.get("places"), list) for line in lines):
            sys.exit(
                "stop: cannot add passes: the saved run has no places. "
                "Start a new run without add_to"
            )
        changed = [name for name in test if saved[name] != test[name]]
        scores = Scores(lines, totals["seconds"], totals["cost"], totals["searches"])
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        sys.exit(f"stop: add_to: no saved grep agent run in {path}")
    if changed:
        sys.exit(f"stop: cannot add passes, not the same: {', '.join(changed)}")
    return scores


def join(saved, new):
    """The passes of `new` after the passes of `saved`."""
    last = max(line["pass"] for line in saved.details)
    details = saved.details + [{**line, "pass": line["pass"] + last} for line in new.details]
    searches = saved.searches + new.searches
    seconds = (saved.seconds * saved.searches + new.seconds * new.searches) / searches
    return Scores(details, seconds, saved.cost + new.cost, searches, new.incomplete)


def record(scores, test):
    """Put in each line what is needed to add passes to this run, or to score it again."""
    totals = {"seconds": scores.seconds, "cost": scores.cost, "searches": scores.searches}
    for line in scores.details:
        line["run"] = {"test": test, "totals": totals}

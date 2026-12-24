"""The steps of the search. This is the only file that lists them.

A step takes the Tools, a question and a limit, and returns the best sections.
"""

import contextlib
import sqlite3
import sys
from dataclasses import dataclass

from braaaain.search import index, join, keywords, models, runner
from braaaain.search.meaning import Meaning


@dataclass
class Tools:
    database: sqlite3.Connection
    meaning: Meaning | None


def words(tools, question, limit=5):
    return keywords.search(tools.database, question, limit)


def words_and_meaning(tools, question, limit=5):
    found = keywords.search(tools.database, question, join.DEPTH)
    return join.join([found, tools.meaning.search(question, join.DEPTH)])[:limit]


# The name in the score table and in `methods`, each with the steps up to that number.
STEPS = {"search-1": words, "search-2": words_and_meaning}
WITH_MODEL = {"search-2"}


def models_of(chosen):
    """The models that the steps need: 1 question or download is for all of them."""
    return [chosen.model]


def start(chosen, may_ask=False):
    """Start the model. None when it cannot run, with 1 message that says why."""
    try:
        runner.check_packages()
        models.get(chosen.models_folder, models_of(chosen), may_ask)
        return runner.load(chosen.model, chosen.models_folder)
    except models.Off as reason:
        print(f"search by meaning is off: {reason}", file=sys.stderr)
        return None


@contextlib.contextmanager
def opened(chosen, engine):
    """The Tools for one or more searches, with the notes as they are now.

    With no engine, or when its data cannot be written, `meaning` is None.
    """
    with index.current(chosen.folder, chosen.notes, chosen.skip) as database:
        meaning = None
        if engine:
            try:
                meaning = Meaning(database, chosen.folder / "vectors.sqlite", engine)
            except (sqlite3.Error, OSError) as error:  # For example a full disk.
                print(f"search by meaning is off: its data: {error}", file=sys.stderr)
        yield Tools(database, meaning)


def search(tools, question):
    """Search with all steps that can run."""
    names = [name for name in STEPS if tools.meaning or name not in WITH_MODEL]
    return STEPS[names[-1]](tools, question)

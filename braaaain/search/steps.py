"""The steps of the search. This is the only file that lists them.

A step takes the Tools, a question and a limit, and returns the best sections.
"""

import contextlib
import sqlite3
import sys
from dataclasses import dataclass

from braaaain.search import index, join, keywords, models, runner, second_look
from braaaain.search.meaning import Meaning


@dataclass
class Tools:
    """What the steps use. A part that cannot run is None."""

    database: sqlite3.Connection | None = None
    meaning: Meaning | runner.Engine | None = None  # The model, then with its data.
    second_look: runner.SecondLook | None = None


def words(tools, question, limit=5):
    return keywords.search(tools.database, question, limit)


def words_and_meaning(tools, question, limit=5):
    found = keywords.search(tools.database, question, join.DEPTH)
    return join.join([found, tools.meaning.search(question, join.DEPTH)])[:limit]


def with_second_look(tools, question, limit=5):
    found = words_and_meaning(tools, question, second_look.DEPTH)
    texts = tools.meaning.best_parts(question, found)
    return second_look.order(tools.second_look, question, found, texts)[:limit]


# The name in the score table and in `methods`, each with the steps up to that number.
STEPS = {"search-1": words, "search-2": words_and_meaning, "search-3": with_second_look}
ALL = "search-3"
# The parts of Tools that have a model.
NEEDS = {"search-1": [], "search-2": ["meaning"], "search-3": ["meaning", "second_look"]}


def can_run(name, tools):
    return all(getattr(tools, part) for part in NEEDS[name])


def models_of(chosen, name=ALL):
    """The models of the steps up to `name`: 1 question or download is for all of them."""
    found = {"meaning": chosen.model, "second_look": models.SECOND_LOOK}
    if not runner.right_processor():
        del found["second_look"]
    return [found[part] for part in NEEDS[name] if part in found]


def say_off(name, reason, meaning=True):
    """1 message for all that is off, of the steps up to `name`."""
    off = "search by meaning is off" if meaning else "the second look is off"
    if meaning and "second_look" in NEEDS[name]:
        off += ", and the second look too"
    print(f"{off}: {reason}", file=sys.stderr)


def start(chosen, name=ALL, may_ask=False):
    """Start the models of the steps up to `name`, with 1 message for what cannot run."""
    tools, reason, absent = Tools(), None, []
    if not NEEDS[name]:
        return tools
    try:
        runner.check_packages()
        try:
            models.get(chosen.models_folder, models_of(chosen, name), may_ask)
        except models.Off as error:  # One of the models can be here all the same.
            reason = error
            absent = models.missing(chosen.models_folder, models_of(chosen, name))
        if chosen.model in absent:
            raise reason
        tools.meaning = runner.load(runner.Engine, chosen.model, chosen.models_folder)
    except models.Off as error:
        say_off(name, error)
        return tools
    if "second_look" in NEEDS[name]:
        try:
            if not runner.right_processor():
                kind = runner.platform.machine()
                raise models.Off(f"its model is for ARM processors, and this one is {kind}")
            if models.SECOND_LOOK in absent:
                raise reason
            tools.second_look = runner.load(
                runner.SecondLook, models.SECOND_LOOK, chosen.models_folder
            )
        except models.Off as error:
            say_off(name, error, meaning=False)
    return tools


@contextlib.contextmanager
def opened(chosen, engines):
    """The Tools for one or more searches, with the notes as they are now.

    `engines` is from `start`. When the data of the search by meaning cannot be written,
    the steps with a model are off.
    """
    with index.current(chosen.folder, chosen.notes, chosen.skip) as database:
        tools = Tools(database)
        if engines.meaning:
            try:
                file = chosen.folder / "vectors.sqlite"
                tools.meaning = Meaning(database, file, engines.meaning)
                tools.second_look = engines.second_look
            except (sqlite3.Error, OSError) as error:  # For example a full disk.
                say_off(ALL if engines.second_look else "search-2", f"its data: {error}")
        yield tools


def search(tools, question):
    """Search with all steps that can run."""
    *before, last = [name for name in STEPS if can_run(name, tools)]
    try:
        return STEPS[last](tools, question)
    except models.Off as reason:  # Only the second look stops like this.
        say_off(last, reason, meaning=False)
        return STEPS[before[-1]](tools, question)

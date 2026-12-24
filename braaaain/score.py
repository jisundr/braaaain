"""Score a search method: is a right section in its first 5 sections?"""

import time
from dataclasses import dataclass
from pathlib import Path

from braaaain.sections import headings

VERSIONS = ("as asked", "with topic")


@dataclass
class Scores:
    details: list[dict]  # 1 item per id, version and pass
    seconds: float  # the average time of one search
    cost: float | None = None  # Dollars; None for a method that costs nothing.
    searches: int = 0  # how many searches ran
    incomplete: bool = False  # The method failed later: only finished passes are here.


def first_sections(notes, results, count=5):
    """The first `count` results, without repeats of a section.

    A section is (note, its first line). A result with a note or a line that
    does not exist is None: it keeps its place.
    """
    found, seen = [], set()
    starts_of = {}
    for note, line in results:
        section = None
        if note in notes and 1 <= line <= len(notes[note]):
            if note not in starts_of:
                starts_of[note] = [number for number, _, _ in headings(notes[note])]
            start = max((n for n in starts_of[note] if n <= line), default=1)
            section = (note, start)
            if section in seen:
                continue
            seen.add(section)
        found.append(section)
        if len(found) == count:
            break
    return found


def is_found(targets, sections):
    """True when one of the sections is in an expected section."""
    return any(
        section[0] == file and start <= section[1] < end
        for section in sections
        if section
        for file, start, end in targets
    )


def score(search, notes, scored, waited=lambda: 0.0):
    """Search both versions of each question. `scored` is (question, targets).

    With no topic, one search counts for both versions. `waited` gives the
    seconds so far that the method only waited: they are not search time.
    Each detail has all results of its search as `places`.
    """
    details, times = [], []
    for question, targets in scored:
        asked = question["question"]
        topic = question.get("context")
        texts = (asked, f"{asked} {topic}" if topic else asked)
        found, places = {}, {}
        for version, text in zip(VERSIONS, texts):
            if text not in found:
                start = time.perf_counter() - waited()
                results = search(notes, text)
                times.append(time.perf_counter() - waited() - start)
                found[text] = is_found(targets, first_sections(notes, results))
                places[text] = results
            details.append(
                {
                    "id": question.get("id"),
                    "version": version,
                    "pass": 1,
                    "found": found[text],
                    "places": places[text],
                }
            )
    return Scores(details, sum(times) / len(times), searches=len(times))


def name_places(scores, folders):
    """Turn each result into the number of its notes folder, its path there and its line."""
    for line in scores.details:
        line["places"] = [place(folders, *result) for result in line["places"]]


def place(folders, note, line):
    """The folder is None for a place in no notes folder: its note is what the method gave."""
    if isinstance(note, tuple):  # A text of the agent that is not a note.
        return {"folder": None, "note": note[1], "line": line}
    for number, folder in enumerate(folders, 1):
        if Path(note).is_relative_to(folder):
            name = Path(note).relative_to(folder).as_posix()
            return {"folder": number, "note": name, "line": line}
    return {"folder": None, "note": note, "line": line}

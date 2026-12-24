"""The sections of the notes, in an SQLite file that is only a copy of them."""

import sqlite3

from braaaain.sections import front_matter_end, headings


def title_of(name, lines, marks):
    """The `title` property, else the first level 1 heading, else the file name."""
    for line in lines[1 : front_matter_end(lines) - 1]:
        key, _, value = line.partition(":")
        value = value.strip().strip("\"'")
        if key == "title" and value:
            return value
    first = next((text for _, level, text in marks if level == 1 and text), None)
    return first or name.rsplit("/", 1)[-1]


def sections(lines, marks):
    """Each section as (heading path, text), up to the next heading of any level."""
    body = front_matter_end(lines) + 1
    end = marks[0][0] if marks else len(lines) + 1
    if "".join(lines[body - 1 : end - 1]).strip():
        yield "", "\n".join(lines[body - 1 : end - 1])
    above = []  # The (level, title) of this heading and of each one over it.
    for index, (start, level, title) in enumerate(marks):
        above = [mark for mark in above if mark[0] < level] + [(level, title)]
        end = marks[index + 1][0] if index + 1 < len(marks) else len(lines) + 1
        path = " > ".join(text for _, text in above)
        yield path, "\n".join(lines[start - 1 : end - 1])


def build(folder, notes):
    """Fill the index with the notes, as read now, and return it open."""
    folder.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(folder / "index.sqlite", isolation_level=None)
    # One transaction: a search sees the old index or the new one, never a part.
    database.execute("BEGIN IMMEDIATE")
    database.execute("DROP TABLE IF EXISTS sections")
    database.execute(
        "CREATE VIRTUAL TABLE sections USING fts5"
        "(title, path, text, tokenize='porter unicode61')"
    )
    for name, lines in notes.values():
        marks = headings(lines)
        title = title_of(name, lines, marks)
        database.executemany(
            "INSERT INTO sections VALUES (?, ?, ?)",
            ((title, path, text) for path, text in sections(lines, marks)),
        )
    database.execute("COMMIT")
    return database

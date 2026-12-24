"""The sections of the notes, in an SQLite file that is only a copy of them."""

import datetime
import re
import sqlite3
from pathlib import Path

from braaaain.sections import front_matter_end, headings


def property_of(lines, name):
    """The value of a property of the note, or "" when it has none."""
    # With no front matter the end is 0, and a slice to -1 would read the body.
    for line in lines[1 : max(front_matter_end(lines) - 1, 1)]:
        key, _, value = line.partition(":")
        value = value.strip().strip("\"'")
        if key == name and value:
            return value
    return ""


def title_of(name, lines, marks):
    """The `title` property, else the first level 1 heading, else the file name."""
    if title := property_of(lines, "title"):
        return title
    first = next((text for _, level, text in marks if level == 1 and text), None)
    return first or name.rsplit("/", 1)[-1]


def is_date(text):
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def date_of(file, lines):
    """Return (the date of a note, where it is from)."""
    # A time can follow the date of a property.
    written = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[T ].*)?", property_of(lines, "date"))
    if written and is_date(written[1]):
        return written[1], "properties"
    for found in re.findall(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)", file.name):
        if is_date(found):
            return found, "file name"
    # The local day.
    return datetime.date.fromtimestamp(file.stat().st_mtime).isoformat(), "file change"


def sections(lines, marks):
    """Each section as (first line, heading path, text), up to the next heading."""
    body = front_matter_end(lines) + 1
    end = marks[0][0] if marks else len(lines) + 1
    # The text before the first heading starts at its first line that is not empty.
    first = next((n for n in range(body, end) if lines[n - 1].strip()), None)
    if first:
        yield first, "", "\n".join(lines[first - 1 : end - 1]).rstrip()
    above = []  # The (level, title) of this heading and of each one over it.
    for index, (start, level, title) in enumerate(marks):
        above = [mark for mark in above if mark[0] < level] + [(level, title)]
        end = marks[index + 1][0] if index + 1 < len(marks) else len(lines) + 1
        path = " > ".join(text for _, text in above)
        yield start, path, "\n".join(lines[start - 1 : end - 1]).rstrip()


def build(folder, note_folders, notes):
    """Fill the index with the notes, as read now, and return it open."""
    folder.mkdir(parents=True, exist_ok=True)
    database = sqlite3.connect(folder / "index.sqlite", isolation_level=None)
    # One transaction: a search sees the old index or the new one, never a part.
    database.execute("BEGIN IMMEDIATE")
    database.execute("DROP TABLE IF EXISTS sections")
    database.execute(
        "CREATE VIRTUAL TABLE sections USING fts5"
        "(title, heading_path, text, date UNINDEXED, date_from UNINDEXED,"
        " folder UNINDEXED, path UNINDEXED, line UNINDEXED,"
        " tokenize='porter unicode61')"
    )
    for file, (name, lines) in notes.items():
        file = Path(file)
        home = next(f for f in note_folders if file.is_relative_to(f))
        marks = headings(lines)
        title = title_of(name, lines, marks)
        note = (*date_of(file, lines), str(home), file.relative_to(home).as_posix())
        database.executemany(
            "INSERT INTO sections VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                (title, heading_path, text, *note, line)
                for line, heading_path, text in sections(lines, marks)
            ),
        )
    database.execute("COMMIT")
    return database

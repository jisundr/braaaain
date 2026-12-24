"""The sections of the notes, in an SQLite file that is only a copy of them."""

import contextlib
import datetime
import fcntl
import hashlib
import os
import re
import sqlite3
import stat
import sys
from pathlib import Path

from braaaain.sections import front_matter_end, headings, split

# Change it when the tables, or what goes in them, change: the index is made again.
VERSION = 4
# The rows of note number N in `sections` are from N << SHIFT on.
SHIFT = 20
# The fields of a result, from `sections`.
RESULT = (
    "title, heading_path, text, date_from, folder, path, line,"
    " coalesce(date, date(changed, 'unixepoch', 'localtime')) AS date"
)

# The data of an image in a note: it is no text, and can be thousands of parts.
# It can go on over lines: no word has 60 of these characters.
IMAGE = re.compile(
    r"data:[\w.+/-]+(?:;[\w.+=-]+)*;base64,[A-Za-z0-9+/=]+(?:\s+[A-Za-z0-9+/=]{60,})*"
)
# A link, with all that is in it: [...](...), [[...]] or a bare address. The text can
# have an image in it, and the address can have a pair of brackets. A bare address
# also ends at the side of a table cell and at Chinese or Japanese punctuation.
LINK = re.compile(
    r"\[(?:[^\[\]]|\[[^\[\]]*\])*\]\((?:[^()\n]|\([^()\n]*\))*\)"
    r"|\[\[[^\[\]\n]*\]\]"
    r"|https?://[^\s<>|。，、；：！？）】」』]+"
)


def mostly_links(text):
    """True when over half of the words of the text are in links."""
    text = IMAGE.sub("", text)
    words = len(re.findall(r"\w+", text))
    # A space for each link, so the words around it do not become 1 word.
    return 2 * len(re.findall(r"\w+", LINK.sub(" ", text))) < words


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
    """Return (the date of a note, where it is from).

    The date of the last change is None: its day depends on the time zone of a search.
    """
    # A time can follow the date of a property.
    written = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[T ].*)?", property_of(lines, "date"))
    if written and is_date(written[1]):
        return written[1], "properties"
    for found in re.findall(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)", file.name):
        if is_date(found):
            return found, "file name"
    return None, "file change"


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


def note_files(folder, skip=()):
    """Each note in the folder as (path, status). Hidden folders and links are not.

    No note in a folder of `skip` is listed.
    """
    # By the folder on disk, not its spelling: macOS ignores the letter case.
    skipped = {(found.st_dev, found.st_ino) for found in map(os.stat, skip)}

    def is_skipped(path):
        found = os.stat(path)
        return (found.st_dev, found.st_ino) in skipped

    def say(error):
        print(f"cannot read: {error.filename}: {error.strerror}", file=sys.stderr)

    if skipped and any(map(is_skipped, folder.parents)):
        return
    for above, folders, names in os.walk(folder, onerror=say):
        try:
            leave_out = bool(skipped) and is_skipped(above)
        except OSError as error:  # It could be a skipped folder, so do not read it.
            say(error)
            leave_out = True
        if leave_out:
            folders.clear()
            continue
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in names:
            if name.startswith(".") or not name.endswith(".md"):
                continue
            path = Path(above, name)
            try:
                found = path.lstat()
            except FileNotFoundError:  # Deleted after it was listed.
                continue
            except OSError as error:
                say(error)
                continue
            if stat.S_ISREG(found.st_mode):
                yield path, found


def rows_of(folder, path, found):
    """The rows of one note in `sections`, with no row number.

    A section that is mostly links has no row, so no step of the search finds it.
    """
    file = Path(folder, path)
    lines = split(file.read_text(encoding="utf-8-sig", errors="replace"))
    marks = headings(lines)
    title = title_of(Path(path).with_suffix("").as_posix(), lines, marks)
    note = (*date_of(file, lines), found.st_mtime_ns // 10**9, folder, path)
    starts = {start for start, _, _ in marks}
    return [
        (title, heading_path, text, *note, line)
        for line, heading_path, text in sections(lines, marks)
        # The heading is no part of what is counted.
        if not mostly_links(text.partition("\n")[2] if line in starts else text)
    ]


def key_of(title, heading_path, text):
    """The hash of what a section says: the same for a copy in another place."""
    parts = [part.encode() for part in (title, heading_path, text)]
    # With the lengths, so a word that moves to another field gives another hash.
    lengths = " ".join(str(len(part)) for part in parts).encode()
    return hashlib.sha256(b"\n".join([lengths, *parts])).digest()


def update(database, note_folders, skip, reason=""):
    """Read the new and changed notes, and return True when the index changed.

    `reason` is why the index is made again, for the message.
    """
    known = {
        (folder, path): (number, state)
        for number, folder, path, state in database.execute("SELECT * FROM notes")
    }
    to_read = []
    for home in note_folders:
        for file, found in note_files(home, skip):
            key = str(home), file.relative_to(home).as_posix()
            # A sync can keep the size and the time of a change, not all of these.
            state = f"{found.st_size} {found.st_mtime_ns} {found.st_ctime_ns} {found.st_ino}"
            if key in known and known[key][1] == state:
                del known[key]
            else:
                to_read.append((file, found, key, state))
    if to_read:
        count = f"{len(to_read)} note{'s' if len(to_read) > 1 else ''}"
        print(f"{reason}indexing {count}", file=sys.stderr, flush=True)
    changed = []  # The (folder, path, state, rows) of each note that was read.
    for file, found, key, state in to_read:
        try:
            changed.append((*key, state, rows_of(*key, found)))
        except OSError as error:  # Not in the index, so the next search tries too.
            print(f"cannot read the note: {file}: {error.strerror}", file=sys.stderr)
    # What is left in `known` is gone, or has an old text.
    if not known and not changed:
        return False
    # One transaction: after a stop, all of the update is there or none of it.
    database.execute("BEGIN IMMEDIATE")
    for number, _ in known.values():
        rows = number << SHIFT, (number + 1) << SHIFT
        database.execute("DELETE FROM sections WHERE rowid >= ? AND rowid < ?", rows)
        database.execute("DELETE FROM keys WHERE number >= ? AND number < ?", rows)
        database.execute("DELETE FROM notes WHERE number = ?", (number,))
    for folder, path, state, rows in changed:
        number = database.execute(
            "INSERT INTO notes (folder, path, state) VALUES (?, ?, ?)",
            (folder, path, state),
        ).lastrowid
        database.executemany(
            "INSERT INTO sections (rowid, title, heading_path, text, date, date_from,"
            " changed, folder, path, line) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            ((row_number, *row) for row_number, row in enumerate(rows, number << SHIFT)),
        )
        database.executemany(
            "INSERT INTO keys VALUES (?, ?)",
            ((n, key_of(*row[:3])) for n, row in enumerate(rows, number << SHIFT)),
        )
    database.execute("COMMIT")
    return True


def create(database):
    database.execute(f"PRAGMA user_version = {int(VERSION)}")
    database.execute(
        "CREATE TABLE notes"
        " (number INTEGER PRIMARY KEY, folder TEXT, path TEXT, state TEXT)"
    )
    # The number is that of the row in `sections`.
    database.execute("CREATE TABLE keys (number INTEGER PRIMARY KEY, key BLOB)")
    database.execute("CREATE INDEX sections_of_key ON keys (key)")
    database.execute(
        "CREATE VIRTUAL TABLE sections USING fts5"
        "(title, heading_path, text, date UNINDEXED, date_from UNINDEXED,"
        " changed UNINDEXED, folder UNINDEXED, path UNINDEXED, line UNINDEXED,"
        " tokenize='porter unicode61')"
    )


def checksum(file):
    with file.open("rb") as content:
        return hashlib.file_digest(content, "sha256").hexdigest()


def is_sound(file, stamp):
    """True when the file is as the last update left it, in this version.

    SQLite does not notice all damage: some gives fewer or other results.
    """
    try:
        if checksum(file) != stamp.read_text(encoding="ascii", errors="replace"):
            return False
    except FileNotFoundError:
        return False
    with contextlib.closing(sqlite3.connect(file)) as database:
        return database.execute("PRAGMA user_version").fetchone()[0] == VERSION


def journal(file):
    return file.with_name(file.name + "-journal")


def refresh(folder, note_folders, skip):
    """Bring the index file up to date, or make it again, and return its path."""
    file, stamp = folder / "index.sqlite", folder / "index.sha256"
    sound = is_sound(file, stamp)
    target = file if sound else folder / "index.new"
    reason = ""
    if not sound and file.exists():
        reason = "the index was damaged, not complete or of another version, made again: "
    if not sound:
        target.unlink(missing_ok=True)
        journal(target).unlink(missing_ok=True)
    with contextlib.closing(sqlite3.connect(target, isolation_level=None)) as database:
        if not sound:
            create(database)
        changed = update(database, note_folders, skip, reason)
    if not sound:
        # A journal of the old file must not be played into the new one.
        journal(file).unlink(missing_ok=True)
        os.replace(target, file)
    if changed or not sound:
        # A stop before this line makes the next search build the index again.
        new = folder / "index.sha256.new"
        new.write_text(checksum(file), encoding="ascii")
        os.replace(new, stamp)
    return file


@contextlib.contextmanager
def current(folder, note_folders, skip=()):
    """The index of the notes as they are now, open for one search."""
    # Only for the user: the index has the whole text of the notes.
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    # One search at a time. The system frees the lock when a process dies.
    with (folder / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        file = refresh(folder, note_folders, skip)
        with contextlib.closing(sqlite3.connect(file)) as database:
            if not database.execute("SELECT 1 FROM notes LIMIT 1").fetchone():
                print("no notes in the notes folders", file=sys.stderr)
            yield database

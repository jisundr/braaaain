"""The vectors of the sections, in an SQLite file apart from the index.

The key of a row is the hash of the title, heading path and text of a section. So a
vector never belongs to an old text, and a stopped first index goes on where it was.
"""

import contextlib
import sqlite3
import zlib

# A normal table: with a table sorted by key, the file is 2 times as large.
CREATE = """
CREATE TABLE IF NOT EXISTS made_with (name TEXT);
CREATE TABLE IF NOT EXISTS vectors (key BLOB, vectors BLOB, checksum INTEGER);
"""


DAMAGE = sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB


def checksum(key, vectors):
    return zlib.crc32(vectors, zlib.crc32(key))


class Damaged(sqlite3.Error):
    """SQLite cannot use the file."""


@contextlib.contextmanager
def noticed():
    try:
        yield
    except sqlite3.DatabaseError as error:
        # A full disk or a missing right is not damage: a new file does not help.
        # Python gives no code when a text in the file is not valid: that is damage.
        code = getattr(error, "sqlite_errorcode", None)
        if code is None or code & 0xFF in (sqlite3.SQLITE_ERROR, *DAMAGE):
            raise Damaged(str(error)) from error
        raise


def delete(file):
    # The journal first: it must not be played into the new file.
    file.with_name(file.name + "-journal").unlink(missing_ok=True)
    file.unlink(missing_ok=True)


@contextlib.contextmanager
def opened(file):
    with noticed():
        with contextlib.closing(sqlite3.connect(file, isolation_level=None)) as database:
            database.executescript(CREATE)
            yield database


def made_with(database):
    """The model and the way of cutting of these vectors, or None in a new file."""
    names = [name for (name,) in database.execute("SELECT name FROM made_with")]
    return names[0] if len(names) == 1 else None


def begin(database, name):
    database.execute("INSERT INTO made_with VALUES (?)", (name,))


def read(database):
    """Return ({key: vectors}, the row numbers that are damaged or there twice)."""
    sound, bad = {}, []
    for number, key, vectors, written in database.execute(
        "SELECT rowid, key, vectors, checksum FROM vectors"
    ):
        right = isinstance(key, bytes) and isinstance(vectors, bytes) and vectors
        if right and key not in sound and checksum(key, vectors) == written:
            sound[key] = vectors
        else:
            bad.append((number,))
    return sound, bad


def remove(database, numbers=(), keys=()):
    database.execute("BEGIN IMMEDIATE")
    database.executemany("DELETE FROM vectors WHERE rowid = ?", numbers)
    if keys:
        gone = [
            (number,)
            for number, key in database.execute("SELECT rowid, key FROM vectors")
            if key in keys
        ]
        database.executemany("DELETE FROM vectors WHERE rowid = ?", gone)
    database.execute("COMMIT")


def add(database, rows):
    """Add {key: vectors}, all of it or none."""
    database.execute("BEGIN IMMEDIATE")
    database.executemany(
        "INSERT INTO vectors VALUES (?, ?, ?)",
        [(key, vectors, checksum(key, vectors)) for key, vectors in rows.items()],
    )
    database.execute("COMMIT")

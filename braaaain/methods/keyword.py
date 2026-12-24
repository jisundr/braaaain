"""Plain keyword search: SQLite FTS5 ranks sections by the question's words."""

import re
import sqlite3


def search(notes, question):
    """`notes` maps a note to its lines. A result's line is a section's first."""
    words = re.findall(r"\w+", question)
    if not words:
        return []
    database = sqlite3.connect(":memory:")
    database.execute(
        "CREATE VIRTUAL TABLE sections USING fts5"
        "(text, note UNINDEXED, line UNINDEXED, tokenize='porter unicode61')"
    )
    for note, lines in notes.items():
        starts = [1] + [
            number
            for number, line in enumerate(lines, 1)
            if number > 1 and re.match(r"#{1,6}\s", line)
        ]
        for start, end in zip(starts, starts[1:] + [len(lines) + 1]):
            database.execute(
                "INSERT INTO sections VALUES (?, ?, ?)",
                ("\n".join(lines[start - 1 : end - 1]), str(note), start),
            )
    rows = database.execute(
        "SELECT note, line FROM sections WHERE sections MATCH ? ORDER BY rank, rowid",
        (" OR ".join(f'"{word}"' for word in words),),
    ).fetchall()
    database.close()
    return rows

"""Step 1: rank sections by the question's words in their title, path and text."""

import re
import sqlite3


def search(database, question, limit=5):
    """The best sections, best first, each as a dict of its fields."""
    # Only the words, each in quotes: no mark in a question is a search command.
    words = re.findall(r"\w+", question)
    if not words:
        return []
    cursor = database.cursor()
    cursor.row_factory = sqlite3.Row
    rows = cursor.execute(
        "SELECT title, heading_path, text, date_from, folder, path, line,"
        " coalesce(date, date(changed, 'unixepoch', 'localtime')) AS date"
        " FROM sections WHERE sections MATCH ?"
        # Not by rowid: an updated index must order equal sections as a new one does.
        " ORDER BY rank, folder, path, line LIMIT ?",
        (" OR ".join(f'"{word}"' for word in words), limit),
    )
    return [dict(row) for row in rows]

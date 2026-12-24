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
        "SELECT * FROM sections WHERE sections MATCH ? ORDER BY rank, rowid LIMIT ?",
        (" OR ".join(f'"{word}"' for word in words), limit),
    )
    return [dict(row) for row in rows]

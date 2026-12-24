"""Step 1: rank sections by the question's words in their title, path and text."""

import re


def search(database, question, limit=5):
    """The text of each of the best sections, best first."""
    # Only the words, each in quotes: no mark in a question is a search command.
    words = re.findall(r"\w+", question)
    if not words:
        return []
    rows = database.execute(
        "SELECT text FROM sections WHERE sections MATCH ? ORDER BY rank, rowid LIMIT ?",
        (" OR ".join(f'"{word}"' for word in words), limit),
    )
    return [text for (text,) in rows]

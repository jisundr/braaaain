"""Step 1: rank sections by the question's words in their title, path and text."""

import re
import sqlite3
import unicodedata

# A word in the title or the heading path counts 2 times. The other columns are not searched.
RANK = "bm25(sections, 2.0, 2.0, 1.0)"


def search(database, question, limit=5):
    """The best sections, best first, each as a dict of its fields."""
    # Only the words, each in quotes: no mark in a question is a search command.
    # An accent can be a character of its own, as in a copied file name: join them.
    words = re.findall(r"\w+", unicodedata.normalize("NFC", question))
    if not words:
        return []
    cursor = database.cursor()
    cursor.row_factory = sqlite3.Row
    rows = cursor.execute(
        "SELECT title, heading_path, text, date_from, folder, path, line,"
        " coalesce(date, date(changed, 'unixepoch', 'localtime')) AS date"
        " FROM sections WHERE sections MATCH ?"
        # Not by rowid: an updated index must order equal sections as a new one does.
        f" ORDER BY {RANK}, folder, path, line LIMIT ?",
        (" OR ".join(f'"{word}"' for word in words), limit),
    )
    return [dict(row) for row in rows]

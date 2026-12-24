"""Step 1: rank sections by the question's words in their title, path and text."""

import re
import sqlite3
import unicodedata

# A word in the title or the heading path counts 2 times. The other columns are not searched.
RANK = "bm25(sections, 2.0, 2.0, 1.0)"

# Very common English words: they say nothing about what a question is about.
COMMON = frozenset(
    """
    a an the this that these those there
    and or but if so than then as
    of to in on at by for from with into about
    i me my we us our you your he him his she her it its they them their
    am is are was were be been being do does did have has had
    can could should would will shall
    what which who whom whose when where why how
    not no
    """.split()
)
# "don't" is common as a whole, and of "what's" only "what" is a word.
SHORT_FORMS = re.compile(r"\b\w+n['\u2019]t\b|(?<=\w)['\u2019](?:s|re|ve|ll|d|m)\b", re.I)


def words_of(question):
    """The words to search for: not the common ones, but all when there are no others."""
    # An accent can be a character of its own, as in a copied file name: join them.
    question = unicodedata.normalize("NFC", question)
    words = re.findall(r"\w+", SHORT_FORMS.sub(" ", question))
    chosen = [word for word in words if word.lower() not in COMMON]
    return chosen or re.findall(r"\w+", question)


def search(database, question, limit=5):
    """The best sections, best first, each as a dict of its fields."""
    # Only the words, each in quotes: no mark in a question is a search command.
    words = words_of(question)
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

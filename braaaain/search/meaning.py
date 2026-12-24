"""Step 2: rank sections by how close their meaning is to the question."""

import bisect
import re
import sqlite3
import sys

from braaaain.search import index, vectors

# Change it when the parts of a section change: all vectors are made again.
CUT = 2
WORDS = 300  # The words of one part of a long section ...
OVERLAP = 40  # ... of which so many are from the part before.
FRONT = 400  # The characters of the title and heading path that go before each part.
GROUP = 32  # Sections per save.
# The data of an image in a note: it is no text, and can be thousands of parts.
# It can go on over lines: no word has 60 of these characters.
IMAGE = re.compile(
    r"data:[\w.+/-]+(?:;[\w.+=-]+)*;base64,[A-Za-z0-9+/=]+(?:\s+[A-Za-z0-9+/=]{60,})*"
)
REPORT = 1000  # Sections per line of progress.


def halves(front, words, fits):
    """The words as 1 text, or cut in half until the model reads all of it."""
    text = " ".join(words)
    if fits(front + text) or len(text) < 2:
        yield front + text
    elif len(words) > 1:
        middle = len(words) // 2
        yield from halves(front, words[:middle], fits)
        yield from halves(front, words[middle:], fits)
    else:  # One very long word, or a language that has no spaces.
        middle = len(text) // 2
        yield from halves(front, [text[:middle]], fits)
        yield from halves(front, [text[middle:]], fits)


def parts(title, heading_path, text, fits):
    """The texts of a section that the model reads: together all of it."""
    front = f"{title}\n{heading_path}".strip()[:FRONT] + "\n\n"
    words = IMAGE.sub("", text).split()
    step = WORDS - OVERLAP
    for start in range(0, max(len(words) - OVERLAP, 1), step):
        yield from halves(front, words[start : start + WORDS], fits)


class Meaning:
    """Search by meaning in the open index. It first makes the vectors that are missing."""

    def __init__(self, database, file, engine):
        self.database, self.engine = database, engine
        self.asked = None, None
        self.made_with = f"{engine.model.name} {engine.model.revision} {CUT}"
        try:
            found = self.current(file)
        except vectors.Damaged:
            print("the data of search by meaning was damaged, made again", file=sys.stderr)
            vectors.delete(file)
            found = self.current(file)
        # Sorted: the order of the changes must not matter for a result.
        self.keys = sorted(found)
        self.table = engine.table([found[key] for key in self.keys])

    def current(self, file):
        """Bring the file up to date, and return {key: vectors} of the sections."""
        with vectors.opened(file) as saved:
            made_with = vectors.made_with(saved)
            if made_with == self.made_with:
                return self.update(saved)
            new = made_with is None and not saved.execute("SELECT 1 FROM vectors").fetchone()
            if new:
                vectors.begin(saved, self.made_with)
                return self.update(saved)
        # Never compare the numbers of 2 models.
        print("another model or version: its data is made again", file=sys.stderr)
        vectors.delete(file)
        return self.current(file)

    def update(self, saved):
        found, bad = vectors.read(saved)
        wanted = {key for (key,) in self.database.execute("SELECT key FROM keys")}
        old = found.keys() - wanted
        if bad or old:
            vectors.remove(saved, bad, old)
            for key in old:
                del found[key]
        missing = sorted(wanted - found.keys())
        if missing:
            count = f"{len(missing)} section{'s' if len(missing) > 1 else ''}"
            print(f"indexing {count} for search by meaning", file=sys.stderr, flush=True)
        for start in range(0, len(missing), GROUP):
            if start and start % (REPORT // GROUP * GROUP) == 0:
                print(f"{start} of {len(missing)} sections", file=sys.stderr, flush=True)
            group = {key: self.vectors_of(key) for key in missing[start : start + GROUP]}
            vectors.add(saved, group)
            found.update(group)
        return found

    def vectors_of(self, key):
        title, heading_path, text = self.database.execute(
            "SELECT title, heading_path, text FROM keys JOIN sections"
            " ON sections.rowid = keys.number WHERE key = ? LIMIT 1",
            (key,),
        ).fetchone()
        texts = parts(title, heading_path, text, self.engine.fits)
        return b"".join(map(self.engine.vector, texts))

    def vector_of(self, question):
        """The vector of the question. The last one is kept: 2 steps can ask for it."""
        if self.asked[0] != question:
            # A wrong byte in a command line is no valid text for a model.
            text = question.encode("utf-8", "replace").decode()
            self.asked = question, self.engine.question(text)
        return self.asked[1]

    def best_parts(self, question, rows):
        """For each section, the text of its part that is closest to the question."""
        found = []
        for row in rows:
            section = row["title"], row["heading_path"], row["text"]
            number = bisect.bisect_left(self.keys, index.key_of(*section))
            best = self.engine.best(self.table, number, self.vector_of(question))
            # Cut again as for the vectors, so the parts have the same numbers.
            found.append(list(parts(*section, self.engine.fits))[best])
        return found

    def search(self, question, limit=5):
        """The closest sections, best first, each as a dict of its fields."""
        if not re.search(r"\w", question):
            return []
        scores = self.engine.scores(self.table, self.vector_of(question))
        cursor = self.database.cursor()
        cursor.row_factory = sqlite3.Row
        found, last = [], None
        for number in sorted(range(len(scores)), key=lambda number: -scores[number]):
            # Equal sections are ordered by place, so take all of them.
            if len(found) >= limit and scores[number] != last:
                break
            last = scores[number]
            # Copies of a section in other places have the same key.
            for row in cursor.execute(
                f"SELECT {index.RESULT} FROM keys JOIN sections"
                " ON sections.rowid = keys.number WHERE key = ?",
                (self.keys[number],),
            ):
                found.append((-last, row["folder"], row["path"], row["line"], dict(row)))
        found.sort(key=lambda row: row[:4])
        return [row[4] for row in found[:limit]]

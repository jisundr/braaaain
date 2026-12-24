"""CH5: a section that is mostly links is not a result of the search.

Count the words of the text of a section, without its heading. If over half of them
are in links, the search leaves the section out. Exactly half stays, and so does a
section with no words. The rule goes by the text, never by the name of a heading.

`keyword` in the scoring tool finds these sections as before.
"""

import sqlite3
import subprocess
import sys
import time
import unittest

from braaaain.search import index
from tests.test_index import IndexTest
from tests.test_meaning import MeaningTest
from tests.test_models import ROOT, STAND_IN
from tests.test_search_scoring import SearchScoringTest, question

LINKS = "- [[Kumquat]]\n- [[Damson]]\n- [[Papaya tree]]\n"

# Runs the tool as it was before the rule: the version of its index was 3.
OLD = """
import runpy, sys

from braaaain.search import index

index.VERSION = 3
index.mostly_links = lambda text: False
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


class RuleTest(unittest.TestCase):
    def check(self, *cases):
        for text, expected in cases:
            with self.subTest(text):
                self.assertIs(index.mostly_links(text), expected)

    def test_only_over_half_is_mostly_links(self):
        self.check(
            ("one two [[three four five]]", True),
            ("one two three [[four five six]]", False),
            ("one two three [[four five]]", False),
        )

    def test_a_text_with_no_words_is_not_mostly_links(self):
        self.check(("", False), ("\n\n", False), ("[[]] - []() ...", False))

    def test_each_kind_of_link_counts_with_its_text_and_address(self):
        self.check(
            ("one two [[note]]", False),
            ("one two [[folder/note#part|shown text]]", True),
            ("one [shown](note.md)", True),
            ("one two three [shown](note.md)", False),
            ("one two http://example.org/a", True),
            ("one two https://example.org/a-b?c=d", True),
            ("one two three four https://example.org/a", False),
            ("one two <https://example.org/a>", True),
        )

    def test_a_link_ends_where_it_ends(self):
        self.check(
            ("[[a]] one two three [[b]]", False),
            ("[a](b) one two three four five [c](d)", False),
            ("one [a](b_(c)_d_(e)/f)", True),
            ("|https://example.org|plum|red|sweet|", False),
            ("请看 https://example.org/a。李子，很甜，很大，很红", False),
            ("See the guide [[1]](notes/plum/tree/care.md)", True),
            ("x[[a]]y", False),  # 2 words are left, not 1.
        )

    def test_brackets_that_are_no_link_are_text(self):
        self.check(("[one two] (three four)", False), ("- [ ] one\n- [x] two", False))

    def test_the_data_of_an_embedded_picture_does_not_count(self):
        picture = f"![](data:image/png;base64,{'iVBORw0KGgo/' * 500}==)"
        self.check(
            (picture, False),
            (f"{picture}\n\nA damson is by the wall.", False),
            (f"{picture}\n\n{LINKS}", True),
            (f"{picture}\n\none two [[three four]]", False),
        )

    def test_many_open_brackets_take_no_time(self):
        start = time.monotonic()
        for text in ("[" * 50000, "[a" * 50000, "[a](" * 50000, "[[a" * 50000, "[a](b" * 50000):
            index.mostly_links(text)
        self.assertLess(time.monotonic() - start, 5)


class WordsTest(IndexTest):
    def test_only_the_sections_that_are_mostly_links_are_left_out(self):
        self.add_note(
            "fruit.md",
            f"{LINKS}\n# Kumquat\n\nA kumquat is a small fruit.\n\n## Trees\n\n{LINKS}\n"
            "## Related\n\nThe kumquat is related to the lime.\n\n## Kumquat\n",
        )
        lines = {result["line"] for result in self.results("kumquat")}
        self.assertEqual(lines, {5, 15, 19})

    def test_the_words_of_the_heading_do_not_count(self):
        self.add_note("long.md", "# One long heading about the kumquat\n\n[[Lime]]\n")
        self.add_note("half.md", "# Kumquat\n\nFruit [[Lime]]\n")
        self.assertEqual(self.paths("kumquat"), {"half.md"})

    def test_a_note_that_is_only_links_is_left_out_and_read_once(self):
        self.add_note("links.md", LINKS)
        self.assertIn("links.md", self.reads("kumquat"))
        self.assertEqual(self.results("kumquat"), [])
        self.assertEqual(self.reads("kumquat"), set())

    def test_a_list_that_becomes_text_is_found_and_the_other_way_round(self):
        text = "A kumquat is a small fruit.\n"
        self.add_note("fruit.md", LINKS)
        self.assertEqual(self.results("kumquat"), [])
        self.add_note("fruit.md", text)
        self.assertEqual(self.paths("kumquat"), {"fruit.md"})
        self.add_note("fruit.md", LINKS)
        self.assertEqual(self.results("kumquat"), [])


class ModelTest(MeaningTest):
    def test_no_step_has_a_list_and_other_sections_fill_the_places(self):
        # More lists than the 50 that each step takes, and all are better.
        for number in range(60):
            self.add_note(f"links-{number}.md", f"[[Damson]] [[Damson]] [[n{number}]]\n")
        self.add_note("text.md", f"A damson is by the wall. {'A stone. ' * 60}\n")
        for asked in ("damson", "plum"):
            paths = self.paths(asked)
            self.assertIn("text.md", paths)
            self.assertFalse([path for path in paths if path.startswith("links")])

    def test_only_links_in_all_notes_give_no_results(self):
        for file in self.notes.iterdir():
            file.unlink()
        self.add_note("links.md", LINKS)
        self.assertEqual(self.paths("plum"), [])

    def test_an_edit_makes_only_the_vector_that_is_missing(self):
        self.add_note("fruit.md", f"# Fruit\n\n{LINKS}")
        self.assertNotIn("fruit.md", self.paths("plum"))
        self.add_note("fruit.md", "# Fruit\n\nA damson is by the wall.\n")
        self.assertEqual(self.paths("plum")[0], "fruit.md")
        self.assertEqual(len(self.logged("text")), 2)  # The section and the question.
        self.add_note("fruit.md", f"# Fruit\n\n{LINKS}")
        self.assertNotIn("fruit.md", self.paths("plum"))
        self.assertEqual(len(self.logged("text")), 1)

    def test_an_old_index_is_brought_up_to_date_and_keeps_its_vectors(self):
        self.add_note("links.md", LINKS)
        subprocess.run(
            [sys.executable, "-S", "-c", OLD, STAND_IN, "search", self.settings, "plum"],
            cwd=ROOT,
            env=self.environment({}),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            check=True,
            timeout=60,
        )
        self.assertEqual(self.saved_vectors(), 10)
        results, messages = self.search("plum")
        self.assertNotIn("links.md", [result["path"] for result in results])
        self.assertIn("indexing 4 notes", messages)
        self.assertNotIn("for search by meaning", messages)
        self.assertEqual(self.logged("text"), ["question: plum"])
        self.assertEqual(self.saved_vectors(), 9)
        self.assertEqual(results, self.new_index("plum"))

    def saved_vectors(self):
        with sqlite3.connect(self.vectors_file()) as database:
            count = database.execute("SELECT count(*) FROM vectors").fetchone()[0]
        database.close()
        return count


class KeywordTest(SearchScoringTest):
    def test_the_keyword_method_still_finds_a_list_of_links(self):
        (self.notes / "links.md").write_text(f"# Fruit\n\n{LINKS}", encoding="utf-8")
        self.write_questions(question("q1", "kumquat papaya", "links.md", "Fruit"))
        self.write_settings("keyword", "search-1")
        _, _, details = self.score()
        self.assertIn("links.md", str(details["keyword"][0]))
        self.assertEqual(details["search-1"][0]["places"], [])


# Only the classes of this file: the imported ones run in their own files.
def load_tests(loader, tests, pattern):
    chosen = (RuleTest, WordsTest, ModelTest, KeywordTest)
    return unittest.TestSuite(map(loader.loadTestsFromTestCase, chosen))

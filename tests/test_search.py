"""T1: `python3 -m braaaain search <settings file> "<question>"` finds sections.

Each test runs on a temporary copy of `samples/`, with its own index folder: the
`folder` setting in the `[search]` table, relative to the settings file. A test
that needs a word in only one place adds its own made-up note. The tool runs with
no installed packages, and each network call raises an error.

The tests look for the text of a section in the output. The other fields and the
layout belong to T2.
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Runs the command like `python3 -m braaaain`, but each network call raises an error.
OFFLINE = """
import runpy, sys

def no_network(event, args):
    if event.startswith("socket."):
        raise OSError("network call in an offline test: " + event)

sys.addaudithook(no_network)
runpy.run_module("braaaain", run_name="__main__", alter_sys=True)
"""

WATERING = "Water the basil every morning."
STARTER = "Feed the sourdough starter with equal weights of flour and water."
OVEN = "Bake the loaf in a covered pot"
SPARE_KEY = "The spare key is in the blue jar by the door."


def checksums(folder):
    """Map each file in the folder to its checksum, so a new file shows too."""
    return {
        str(file): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in folder.rglob("*")
        if file.is_file()
    }


def without_off(messages):
    """The messages of a search without the one that the search by meaning is off."""
    off = r"search by meaning is off(, and the second look too)?: no package .*\n"
    return re.sub(rf"\A{off}", "", messages)


def sqlite_files(folder):
    return [
        file
        for file in folder.rglob("*")
        if file.is_file() and file.read_bytes().startswith(b"SQLite format 3\0")
    ]


class SearchTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.samples = self.base / "samples"
        shutil.copytree(ROOT / "samples", self.samples)
        self.notes = self.samples / "notes"
        # The sample settings can get their own [search] table, so write new ones.
        self.settings = self.write_settings('[search]\nfolder = "../index"\n')

    def write_settings(self, search=""):
        path = self.samples / "test-settings.toml"
        path.write_text(
            'notes = ["notes"]\nquestions = "questions.jsonl"\noutput = "results"\n'
            + search,
            encoding="utf-8",
        )
        return path

    def add_note(self, name, text):
        (self.notes / name).write_text(text, encoding="utf-8")

    def search(self, question):
        """Run the search command and return its output."""
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PYTHON", "XDG_"))
        }
        env.update(HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        run = subprocess.run(
            # -S: no installed packages.
            [sys.executable, "-S", "-c", OFFLINE, "search", str(self.settings), question],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        return run.stdout

    # By text

    def test_a_word_in_the_text_finds_the_sample_section(self):
        for question, text in (("rosemary", WATERING), ("jar", SPARE_KEY), ("lid", OVEN)):
            with self.subTest(question):
                output = self.search(question)
                self.assertIn(text, output)
                for other in {WATERING, SPARE_KEY, OVEN, STARTER} - {text}:
                    self.assertNotIn(other, output)

    def test_the_section_with_more_of_the_words_is_first(self):
        output = self.search("sourdough flour water")
        self.assertIn(STARTER, output)
        self.assertIn(WATERING, output)
        self.assertLess(output.index(STARTER), output.index(WATERING))

    def test_more_than_5_matches_give_5_results(self):
        for number in range(7):
            self.add_note(f"fruit-{number}.md", f"A kumquat in bowl{number}.\n")
        output = self.search("kumquat")
        found = [number for number in range(7) if f"in bowl{number}." in output]
        self.assertEqual(len(found), 5, output)

    def test_a_word_that_is_in_no_note_finds_nothing(self):
        output = self.search("zzqxv")
        for text in (WATERING, STARTER, OVEN, SPARE_KEY):
            self.assertNotIn(text, output)

    def test_marks_in_a_question_are_not_search_commands(self):
        for question in ('Where is the "jar?', "jar AND (", "text:jar*", "jar's - NOT ^"):
            with self.subTest(question):
                self.assertIn(SPARE_KEY, self.search(question))

    # By note title: the `title` property, else the first level 1 heading, else
    # the file name

    def test_a_word_only_in_the_sample_title_finds_a_section_below_it(self):
        self.assertIn(STARTER, self.search("bread"))

    def test_a_word_only_in_the_title_property_finds_the_section(self):
        self.add_note(
            "one.md",
            "---\ntitle: Quokka facts\n---\n\n# Animals\n\n## Food\n\nIt eats leaves.\n",
        )
        self.assertIn("It eats leaves.", self.search("quokka"))

    def test_a_word_only_in_the_file_name_finds_a_note_with_no_other_title(self):
        self.add_note("marzipan.md", "Grind the almonds.\n")
        self.assertIn("Grind the almonds.", self.search("marzipan"))

    def test_the_file_name_is_not_the_title_when_the_note_has_one(self):
        self.add_note("marzipan.md", "# Sweets\n\nGrind the almonds.\n")
        self.add_note("nougat.md", "---\ntitle: Sweets\n---\n\nWhip the honey.\n")
        self.assertNotIn("Grind the almonds.", self.search("marzipan"))
        self.assertNotIn("Whip the honey.", self.search("nougat"))

    # By heading path

    def test_a_word_only_in_a_heading_above_finds_the_section(self):
        self.add_note(
            "trips.md",
            "# Trips\n\n## Norway\n\n### Packing\n\nTake wool socks.\n\n"
            "## Spain\n\n### Packing\n\nTake sandals.\n",
        )
        output = self.search("norway")
        self.assertIn("Take wool socks.", output)
        self.assertNotIn("Take sandals.", output)

    # Common words, a change after the approval of the design

    def test_a_common_word_does_not_decide_the_order(self):
        # The first note has each common word of the question, and only those.
        self.add_note("a.md", "What is the way to do it? How is it? What do the others do?\n")
        self.add_note("b.md", "A long text about many things, and one is a kumquat.\n")
        output = self.search("What is the kumquat, and how do I do it?")
        self.assertIn("one is a kumquat", output)
        self.assertNotIn("What do the others do?", output)

    def test_a_question_of_only_common_words_uses_all_of_them(self):
        self.add_note("band.md", "The Who\n")
        for question in ("Who is it?", "WHAT IS THE"):
            with self.subTest(question):
                self.assertTrue(self.search(question))
        self.assertIn("The Who", self.search("who"))

    def test_a_short_form_is_common_as_a_whole(self):
        # The search splits "don't" in 2 words: "t" must not find a section.
        self.add_note("a.md", "Plan T is here, and so is plan S.\n")
        self.add_note("b.md", "One kumquat.\n")
        for question in ("Why don't I see what's a kumquat?", "Why don\u2019t I see a kumquat?"):
            with self.subTest(ascii(question)):
                output = self.search(question)
                self.assertIn("One kumquat.", output)
                self.assertNotIn("Plan T", output)

    def test_a_word_with_a_meaning_is_not_common(self):
        self.add_note("a.md", "Not now.\n")
        self.assertIn("Not now.", self.search("is it now"))

    # Through an index file

    def test_the_index_is_a_file_in_the_folder_of_the_settings(self):
        before = checksums(self.samples)
        first = self.search("rosemary")
        self.assertIn(WATERING, first)
        self.assertTrue(sqlite_files(self.base / "index"), "no index file")
        self.assertEqual(self.search("rosemary"), first)
        self.assertEqual(checksums(self.samples), before)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_the_index_is_in_the_home_folder_when_no_folder_is_set(self):
        self.settings = self.write_settings()
        before = checksums(self.samples)
        self.assertIn(WATERING, self.search("rosemary"))
        self.assertTrue(sqlite_files(self.home / ".cache" / "braaaain"), "no index file")
        self.assertEqual(checksums(self.samples), before)

    # An installed copy

    def test_the_search_folder_is_in_the_package_list(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        self.assertIn("braaaain.search", project["tool"]["setuptools"]["packages"])

    def test_a_word_in_the_title_or_a_heading_counts_more_than_in_the_text(self):
        # Equal in all but the place of the word; by path alone, the text is first.
        self.add_note("a.md", "---\ntitle: Plum\n---\nThe kumquat is ripe.\n")
        self.add_note("b.md", "---\ntitle: Kumquat\n---\nThe plum is ripe.\n")
        self.assertRegex(self.search("kumquat"), r"(?ms)\Ab\.md:4$.*^a\.md:4$")

    def test_an_accent_as_a_character_of_its_own_is_the_same_word(self):
        self.add_note("trip.md", "The r\u00e9sum\u00e9 is in the drawer.\n")
        for word in ("r\u00e9sum\u00e9", "re\u0301sume\u0301"):
            with self.subTest(ascii(word)):
                self.assertIn("in the drawer", self.search(word))

    def test_a_wrong_command_line_shows_both_commands(self):
        run = subprocess.run(
            [sys.executable, "-m", "braaaain", "search"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("braaaain <settings file>", run.stderr)
        self.assertIn('braaaain search <settings file> "<question>"', run.stderr)


if __name__ == "__main__":
    unittest.main()

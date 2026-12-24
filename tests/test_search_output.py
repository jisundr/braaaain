"""T2: the output of `python3 -m braaaain search <settings file> "<question>"`.

With `--json` at the end, the output is one JSON list, best result first. Each
result is an object with these fields:

    text          the section with its heading line; over 4,000 characters it is the
                  first 4,000 and then a mark with the word "cut"
    title         the note title
    heading_path  the headings from the top one to its own, joined with " > "; ""
                  for the text before the first heading
    date          YYYY-MM-DD
    date_from     "properties", "file name" or "file change"
    folder        the notes folder, as a full path
    path          the path of the note in that folder, with its ending
    line          the first line of the section; 1 is the first line of the note

Without `--json`, the output has the same results in the same order. The layout is
free, but the place of a result is written as `<path>:<line>`.
"""

import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_search import OFFLINE, ROOT, SPARE_KEY, STARTER, WATERING

FIELDS = {
    "text",
    "title",
    "heading_path",
    "date",
    "date_from",
    "folder",
    "path",
    "line",
}
LIMIT = 4000


class OutputTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.samples = self.base / "samples"
        shutil.copytree(ROOT / "samples", self.samples)
        self.notes = self.samples / "notes"
        self.write_settings("notes")

    def write_settings(self, *folders):
        self.settings = self.samples / "test-settings.toml"
        self.settings.write_text(
            f"notes = {json.dumps(folders)}\n"
            'questions = "questions.jsonl"\noutput = "results"\n'
            '[search]\nfolder = "../index"\n',
            encoding="utf-8",
        )

    def add_note(self, name, text, changed="2021-06-15T12:00:00"):
        """Write a note that last changed at this local time."""
        path = self.notes / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        seconds = datetime.datetime.fromisoformat(changed).timestamp()
        os.utime(path, (seconds, seconds))
        return path

    def run_search(self, question, *options, **variables):
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PYTHON", "XDG_"))
        }
        env.update(HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        env.update(variables)
        command = [sys.executable, "-S", "-c", OFFLINE, "search", str(self.settings)]
        run = subprocess.run(
            [*command, question, *options],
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

    def results(self, question, **variables):
        """The results of a search with `--json`."""
        results = json.loads(self.run_search(question, "--json", **variables))
        self.assertIsInstance(results, list)
        return results

    def only(self, question, **variables):
        """The one result of a search."""
        results = self.results(question, **variables)
        self.assertEqual(len(results), 1, results)
        return results[0]


class FieldsTest(OutputTest):
    def test_a_sample_result_has_each_field(self):
        # A fresh clone has no known change time.
        note = self.notes / "balcony-garden.md"
        self.add_note(note.name, note.read_text(encoding="utf-8"))
        result = self.only("rosemary")
        self.assertEqual(set(result), FIELDS)
        text = result.pop("text")
        self.assertTrue(text.startswith("## Watering\n"), text)
        self.assertIn(WATERING, text)
        self.assertNotIn("## Soil", text)
        self.assertEqual(
            result,
            {
                "title": "Balcony garden",
                "heading_path": "Balcony garden > Watering",
                "date": "2021-06-15",
                "date_from": "file change",
                "folder": str(self.notes),
                "path": "balcony-garden.md",
                "line": 5,
            },
        )

    def test_a_note_with_no_headings_has_an_empty_heading_path(self):
        result = self.only("jar")
        self.assertIn(SPARE_KEY, result["text"])
        self.assertEqual(result["title"], "spare-key")
        self.assertEqual(result["heading_path"], "")
        self.assertEqual(result["line"], 1)

    def test_the_line_counts_the_properties_of_the_note(self):
        self.add_note(
            "tea.md",
            "---\ntitle: Tea\n---\nWarm the teapot.\n\n# Green\n\nSteep the sencha.\n",
        )
        self.assertEqual(self.only("teapot")["line"], 4)
        self.assertEqual(self.only("sencha")["line"], 6)

    def test_sections_with_the_same_heading_have_their_own_lines(self):
        self.assertEqual(self.only("summer")["line"], 13)
        self.assertEqual(self.only("winter")["line"], 17)

    def test_the_folder_and_path_name_the_note(self):
        other = self.samples / "more"
        other.mkdir()
        self.add_note("trips/plan.md", "Pack the kumquat.\n")
        (other / "trips").mkdir()
        (other / "trips" / "plan.md").write_text("Pack the tamarind.\n", encoding="utf-8")
        self.write_settings("notes", "more")
        for question, folder in (("kumquat", self.notes), ("tamarind", other)):
            with self.subTest(question):
                result = self.only(question)
                self.assertEqual(result["folder"], str(folder))
                self.assertEqual(result["path"], "trips/plan.md")

    def test_a_section_is_there_once(self):
        # The word is in the title, the heading and the text.
        self.add_note("kumquat.md", "# Kumquat\n\nA kumquat is a kumquat.\n")
        self.assertEqual(self.only("kumquat Kumquat")["line"], 1)


class DateTest(OutputTest):
    def date(self, name, text):
        """The date of a new note, and where it is from."""
        note = self.add_note(name, text)
        try:
            result = self.only("kumquat")
        finally:
            note.unlink()
        return result["date"], result["date_from"]

    def test_the_date_in_the_properties_is_first(self):
        for value in ("2024-03-05", '"2024-03-05"', "'2024-03-05'", "2024-03-05T23:30:00"):
            with self.subTest(value):
                text = f"---\ntitle: Fruit\ndate: {value}\n---\n\nA kumquat.\n"
                self.assertEqual(
                    self.date("2023-01-02 fruit.md", text), ("2024-03-05", "properties")
                )

    def test_the_date_in_the_file_name_is_second(self):
        for name in ("2023-01-02.md", "2023-01-02 fruit.md", "fruit-2023-01-02.md"):
            with self.subTest(name):
                self.assertEqual(
                    self.date(name, "A kumquat.\n"), ("2023-01-02", "file name")
                )

    def test_the_day_of_the_last_change_is_third(self):
        self.assertEqual(
            self.date("fruit.md", "A kumquat.\n"), ("2021-06-15", "file change")
        )

    def test_a_date_in_the_text_or_the_folder_name_does_not_count(self):
        self.assertEqual(
            self.date("2023-01-02/fruit.md", "# Fruit\n\ndate: 2024-03-05\n\nA kumquat.\n"),
            ("2021-06-15", "file change"),
        )

    def test_a_value_that_is_no_date_goes_to_the_next_rule(self):
        for value in ("", "soon", "2024-13-45"):
            with self.subTest(value):
                text = f"---\ndate: {value}\n---\n\nA kumquat.\n"
                self.assertEqual(
                    self.date("2023-01-02.md", text), ("2023-01-02", "file name")
                )
        self.assertEqual(
            self.date("2023-02-30.md", "A kumquat.\n"), ("2021-06-15", "file change")
        )

    def test_the_day_of_the_last_change_is_the_local_day(self):
        note = self.add_note("fruit.md", "A kumquat.\n")
        noon = datetime.datetime(2021, 6, 15, 12, tzinfo=datetime.timezone.utc)
        os.utime(note, (noon.timestamp(), noon.timestamp()))
        # In a TZ value, the sign is the other way around: these are UTC+14 and UTC-13.
        for zone, day in (("AAA-14", "2021-06-16"), ("BBB13", "2021-06-14")):
            with self.subTest(zone):
                self.assertEqual(self.only("kumquat", TZ=zone)["date"], day)


class CutTest(OutputTest):
    def test_a_text_of_4000_characters_is_whole(self):
        # Characters, not bytes: each é is 2 bytes.
        text = "kumquat " + "é" * (LIMIT - 8)
        self.add_note("long.md", text + "\n")
        self.assertEqual(self.only("kumquat")["text"].rstrip("\n"), text)
        self.assertIn(text, self.run_search("kumquat"))

    def test_a_longer_text_is_cut_with_a_mark(self):
        text = "kumquat " + "é" * (LIMIT - 8)
        self.add_note("long.md", text + "ü and more\n")
        shown = self.only("kumquat")["text"]
        self.assertEqual(shown[:LIMIT], text)
        mark = shown[LIMIT:]
        self.assertIn("cut", mark)
        self.assertLess(len(mark), 100)
        self.assertNotIn("ü", mark)
        output = self.run_search("kumquat")
        self.assertIn(text + mark.rstrip(), output)
        self.assertNotIn("ü", output)

    def test_the_search_uses_the_text_after_the_cut(self):
        self.add_note("long.md", "word " * LIMIT + "tamarind\n")
        result = self.only("tamarind")
        self.assertEqual(result["path"], "long.md")
        self.assertNotIn("tamarind", result["text"])


class FormatsTest(OutputTest):
    def test_the_output_has_the_fields_and_order_of_the_json(self):
        for number in range(1, 8):
            self.add_note(
                f"2023-01-0{number} fruit.md",
                f"---\ntitle: Bowl {number}\n---\n\n# Fruit {number}\n\n"
                f"## Kind {number}\n\n" + "A kumquat.\n" * number,
            )
        results = self.results("kumquat")
        self.assertEqual(len(results), 5)
        places = [f"{result['path']}:{result['line']}" for result in results]
        self.assertEqual(len(set(places)), 5)
        output = self.run_search("kumquat")
        found = [output.index(place) for place in places]
        self.assertEqual(found, sorted(found))
        for result in results:
            for field in FIELDS - {"line"}:
                with self.subTest(place=result["path"], field=field):
                    self.assertIn(result[field].strip(), output)
        # Nothing from the 2 notes that are not in the JSON.
        texts = "".join(result["text"] for result in results)
        self.assertEqual(output.count("A kumquat."), texts.count("A kumquat."))

    def test_the_best_result_is_first_in_the_json(self):
        results = self.results("sourdough flour water")
        self.assertIn(STARTER, results[0]["text"])
        self.assertGreater(len(results), 1)
        self.assertLessEqual(len(results), 5)

    def test_no_match_is_an_empty_list(self):
        self.assertEqual(self.results("zzqxv"), [])


if __name__ == "__main__":
    unittest.main()

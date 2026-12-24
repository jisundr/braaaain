"""T4: the first 5 results, both versions of a question, the table, the details file.

The tests run the command with a stand-in for `keyword.search`. The stand-in logs
the text of each search and returns the results that the test chose for that text:
a list of (path of the note, line).

A run saves 2 files in the output folder, which may not exist yet:
- one `.md` file: the score table and its footer, the same as on stdout
- one `.jsonl` file: the details, 1 line per `id`, version and pass, with
  `id`, `version` ("as asked" or "with topic"), `pass` (from 1), `found`, and
  `places`: all that the method returned, in order, each with the number of its
  notes folder in the settings, the path of the note in it and the line. The
  folder is null when the place is in no notes folder.

The footer has one line for each label in FOOTER, as "<label>: <value>".
"""

import datetime
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Runs the command like `python3 -m braaaain`, with a stand-in for keyword search.
STAND_IN = """
import json, runpy, sys, time
from braaaain.methods import keyword

log = open(sys.argv.pop(1), "a", buffering=1, encoding="utf-8")
results = json.loads(sys.argv.pop(1))
seconds = float(sys.argv.pop(1))

def search(notes, question, *more, **named):
    log.write(json.dumps(question) + "\\n")
    time.sleep(seconds)
    return [tuple(result) for result in results.get(question, [])]

keyword.search = search
runpy.run_module("braaaain", run_name="__main__", alter_sys=True)
"""

COLUMNS = [
    "Method",
    "As asked",
    "With topic",
    "Lowest-highest, as asked",
    "Lowest-highest, with topic",
    "Time per search",
    "Cost",
]

FOOTER = [
    "date",
    "qmd version",
    "agent model",
    "scored questions",
    "refused questions",
    "no-answer questions",
    "questions fingerprint",
    "notes fingerprint",
    "section rule",
]

GARDEN = """\
Text before the first heading.

# Garden

Text under Garden.
More text under Garden.

## Roses

Text under Roses.

## Tulips

Text under Tulips.

## Ferns

Text under Ferns.

## Mosses

Text under Mosses.

## Herbs

Text under Herbs.

## Roses

Text under the other Roses.
"""

NOTES = {
    "garden.md": GARDEN,
    "deep/shed.md": "# Shed\n\n## Roses\n\nText under Roses in the shed.\n",
}


def at(text, note="garden.md"):
    """The result (note, line) for the line with exactly this text."""
    return note, NOTES[note].splitlines().index(text) + 1


HERBS = at("Text under Herbs.")


def section(heading, note="garden", **more):
    return {"note": note, "heading": heading, **more}


def question(name="good", **changes):
    """A question that is ready to score, with the right section Herbs."""
    item = {
        "id": name,
        "question": f"Words of {name}?",
        "context": "",
        "in_notes": True,
        "expected": [section("Herbs")],
        "answer_checked": True,
        "approved": True,
    }
    item.update(changes)
    return item


def table(text):
    """The rows of the score table, each a list of cells."""
    return [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in text.splitlines()
        if line.startswith("|")
    ]


class ScoreTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.notes = self.base / "notes"
        self.output = self.base / "new" / "out"
        for name, text in NOTES.items():
            path = self.notes / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def run_tool(self, results, *questions, seconds=0):
        """`results` maps a searched text to its results.

        Return (stdout, the texts that were searched).
        """
        (self.base / "questions.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
        )
        settings = self.base / "settings.toml"
        # A JSON string or list of strings is also valid TOML.
        settings.write_text(
            f"notes = {json.dumps([str(self.notes)])}\n"
            'questions = "questions.jsonl"\n'
            f"output = {json.dumps(str(self.output))}\n",
            encoding="utf-8",
        )
        paths = {
            text: [(str(self.notes / note), line) for note, line in found]
            for text, found in results.items()
        }
        log = self.base / "searches.log"
        log.write_text("", encoding="utf-8")
        run = subprocess.run(
            [
                sys.executable,
                "-c",
                STAND_IN,
                str(log),
                json.dumps(paths),
                str(seconds),
                str(settings),
            ],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        texts = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        return run.stdout, texts

    def row(self, text, method="Keyword"):
        """Map each column of the table to its cell in the row of the method."""
        rows = table(text)
        self.assertTrue(rows, "no table")
        found = [row for row in rows if row[0].split(",")[0] == method]
        self.assertEqual(len(found), 1, f"not 1 row for {method}: {rows}")
        self.assertEqual(len(found[0]), len(rows[0]))
        return dict(zip(rows[0], found[0]))

    def footer(self, text):
        """Map each label under the table to its value."""
        values = {}
        for label in FOOTER:
            found = re.findall(rf"^\W*{label}: *(.*?)\W*$", text, re.MULTILINE | re.IGNORECASE)
            self.assertEqual(len(found), 1, f"not 1 footer line for {label!r}: {text}")
            values[label] = found[0]
        return values

    def saved(self, suffix):
        """The text of the one saved file of this kind."""
        files = list(self.output.rglob(f"*{suffix}"))
        self.assertEqual(len(files), 1, f"not 1 saved {suffix} file")
        return files[0].read_text(encoding="utf-8")


class FirstFiveTest(ScoreTest):
    """AC6"""

    def assert_found(self, answer, *results, expected=None):
        item = question(expected=expected or [section("Herbs")])
        with self.subTest(expected=item["expected"], results=results):
            stdout, _ = self.run_tool({item["question"]: results}, item)
            score = "1 of 1 (100%)" if answer else "0 of 1 (0%)"
            self.assertEqual(self.row(stdout)["As asked"], score)

    def test_place_5_counts_and_place_6_does_not(self):
        others = [
            at("Text under Garden."),
            at("Text under Roses."),
            at("Text under Tulips."),
            at("Text under Ferns."),
            at("Text under Mosses."),
        ]
        self.assert_found(True, *others[:4], HERBS)
        self.assert_found(False, *others, HERBS)

    def test_repeats_of_a_section_are_dropped_before_the_places_are_counted(self):
        garden = [
            at("Text under Garden."),
            at("More text under Garden."),
            at("# Garden"),
            at("Text under Garden."),
        ]
        roses = [at("Text under Roses."), at("## Roses")]
        tulips, ferns = at("Text under Tulips."), at("Text under Ferns.")
        self.assert_found(True, *garden, *roses, tulips, roses[0], ferns, HERBS)
        mosses = at("Text under Mosses.")
        self.assert_found(False, *garden, *roses, tulips, ferns, garden[1], mosses, HERBS)

    def test_sections_that_only_look_the_same_are_not_repeats(self):
        # The text before the first heading, a section, its sub-section, the other
        # copy of that heading, and the same heading in another note: 5 places.
        self.assert_found(
            False,
            at("Text before the first heading."),
            at("Text under Garden."),
            at("Text under Roses."),
            at("Text under the other Roses."),
            at("Text under Roses in the shed.", "deep/shed.md"),
            HERBS,
        )

    def test_1_of_2_expected_sections_is_enough(self):
        expected = [section("Herbs"), section("Roses", "deep/shed")]
        shed = at("Text under Roses in the shed.", "deep/shed.md")
        other = at("Text under Tulips.")
        self.assert_found(True, other, HERBS, expected=expected)
        self.assert_found(True, other, shed, expected=expected)
        self.assert_found(True, shed, HERBS, expected=expected)
        self.assert_found(False, other, expected=expected)


class VersionsTest(ScoreTest):
    """AC7, for the keyword method."""

    def test_the_searched_texts_are_the_exact_words_and_the_words_with_the_topic(self):
        words = "wich  POTS do i put teh café-herbs in??"
        _, texts = self.run_tool({}, question(question=words, context="Balcony, südseite"))
        self.assertCountEqual(texts, [words, words + " Balcony, südseite"])

    def test_with_no_topic_one_search_counts_for_both_versions(self):
        item = question()
        stdout, texts = self.run_tool({item["question"]: [HERBS]}, item)
        self.assertEqual(texts, [item["question"]])
        row = self.row(stdout)
        self.assertEqual(row["As asked"], "1 of 1 (100%)")
        self.assertEqual(row.get("With topic"), "1 of 1 (100%)")

    def test_each_version_has_its_own_score(self):
        plain = question("plain")
        better = question("better", context="topic one")
        worse = question("worse", context="topic two")
        also = question("also", context="topic three")
        stdout, _ = self.run_tool(
            {
                better["question"] + " topic one": [HERBS],
                also["question"] + " topic three": [HERBS],
                worse["question"]: [HERBS],
            },
            plain,
            better,
            worse,
            also,
        )
        row = self.row(stdout)
        self.assertEqual(row["As asked"], "1 of 4 (25%)")
        self.assertEqual(row.get("With topic"), "2 of 4 (50%)")


class TableTest(ScoreTest):
    """AC15"""

    def test_the_table_has_each_column_and_1_pass_has_no_range(self):
        items = [question(name) for name in ("one", "two", "three")]
        stdout, _ = self.run_tool({items[0]["question"]: [HERBS]}, *items)
        self.assertEqual(table(stdout)[0], COLUMNS)
        row = self.row(stdout)
        self.assertEqual(row["As asked"], "1 of 3 (33%)")
        self.assertEqual(row["With topic"], "1 of 3 (33%)")
        self.assertEqual(row["Lowest-highest, as asked"], "-")
        self.assertEqual(row["Lowest-highest, with topic"], "-")
        self.assertRegex(row["Time per search"], r"^\d+(\.\d+)? s$")
        self.assertEqual(row["Cost"], "$0")

    def test_the_time_is_for_one_search(self):
        items = [question("one", context="topic"), question("two", context="topic")]
        stdout, texts = self.run_tool({}, *items, seconds=0.5)
        self.assertEqual(len(texts), 4)
        time = self.row(stdout).get("Time per search", "")
        self.assertRegex(time, r"^\d+(\.\d+)? s$")
        self.assertGreaterEqual(float(time.split()[0]), 0.4)
        self.assertLess(float(time.split()[0]), 1)

    def test_methods_that_are_not_chosen_show_not_run(self):
        stdout, _ = self.run_tool({}, question())
        for method in ("Grep agent", "qmd"):
            with self.subTest(method):
                cells = list(self.row(stdout, method).values())[1:]
                self.assertEqual(cells, ["not run"] * 2 + ["-"] * 4)

    def test_the_footer_has_the_date_and_the_counts(self):
        days = [datetime.date.today().isoformat()]
        stdout, _ = self.run_tool(
            {},
            *[question(f"scored-{number}") for number in range(4)],
            *[question(f"refused-{number}", approved=False) for number in range(3)],
            *[question(f"none-{number}", in_notes=False, expected=[]) for number in range(2)],
        )
        days.append(datetime.date.today().isoformat())
        footer = self.footer(stdout)
        self.assertIn(footer["date"], days)
        self.assertEqual(footer["scored questions"], "4")
        self.assertEqual(footer["refused questions"], "3")
        self.assertEqual(footer["no-answer questions"], "2")
        self.assertEqual(footer["qmd version"], "not run")
        self.assertEqual(footer["agent model"], "not run")

    def fingerprints(self, *questions):
        stdout, _ = self.run_tool({}, *questions)
        footer = self.footer(stdout)
        prints = footer["questions fingerprint"], footer["notes fingerprint"]
        for value in prints:
            self.assertRegex(value, r"^[0-9a-f]{8,64}$")
        return prints

    def test_the_fingerprints_stay_the_same_for_the_same_questions_and_notes(self):
        first = self.fingerprints(question())
        self.assertEqual(self.fingerprints(question()), first)
        # The same notes in another place, for example on another computer.
        self.notes = Path(shutil.copytree(self.notes, self.base / "copy"))
        self.output = self.base / "other-out"
        self.assertEqual(self.fingerprints(question()), first)

    def test_a_changed_question_changes_only_the_questions_fingerprint(self):
        questions, notes = self.fingerprints(question())
        for changes in (
            {"question": "Other words?"},
            {"context": "a topic"},
            {"expected": [section("Ferns")]},
        ):
            with self.subTest(**changes):
                other_questions, same_notes = self.fingerprints(question(**changes))
                self.assertNotEqual(other_questions, questions)
                self.assertEqual(same_notes, notes)

    def test_a_changed_note_changes_only_the_notes_fingerprint(self):
        shed = self.notes / "deep" / "shed.md"
        seen = [self.fingerprints(question())]
        for name, change in (
            ("text", lambda: shed.write_text("# Shed\n\nOther text.\n", encoding="utf-8")),
            ("name", lambda: shed.rename(shed.with_name("barn.md"))),
            ("new note", lambda: shed.write_text("# New\n", encoding="utf-8")),
        ):
            with self.subTest(name):
                change()
                questions, notes = self.fingerprints(question())
                self.assertEqual(questions, seen[0][0])
                self.assertNotIn(notes, [other for _, other in seen])
                seen.append((questions, notes))

    def test_the_printed_table_is_saved(self):
        item = question()
        stdout, _ = self.run_tool({item["question"]: [HERBS]}, item)
        saved = self.saved(".md")
        self.assertEqual(table(saved), table(stdout))
        self.assertEqual(self.footer(saved), self.footer(stdout))

    def test_the_table_has_no_private_item(self):
        (self.notes / "zebrafile.md").write_text(
            "# Quokkahead\n\nThe text.\n", encoding="utf-8"
        )
        private = {
            "question": "Where is the wombatword?",
            "context": "narwhaltopic",
            "expected": [section("Quokkahead", "zebrafile")],
        }
        gone = {**private, "expected": [section("Quokkagone", "zebrafile")]}
        stdout, _ = self.run_tool(
            {private["question"]: [("zebrafile.md", 3)]},
            question("lemurid-1", **private),
            question("lemurid-2", **{**private, "approved": False}),
            question("lemurid-3", **gone),
            question("lemurid-4", **{**private, "in_notes": False, "expected": []}),
        )
        self.assertEqual(self.row(stdout)["As asked"], "1 of 1 (100%)")
        self.assertIn("zebrafile.md", self.saved(".jsonl"))
        printed = stdout[stdout.index("| Method") :]
        for place, text in (("printed", printed), ("saved", self.saved(".md"))):
            for item in ("wombat", "narwhal", "zebrafile", "quokka", "lemurid"):
                with self.subTest(place, item=item):
                    self.assertNotIn(item, text.lower())


class DetailsFileTest(ScoreTest):
    """AC16, for 1 pass."""

    def test_the_details_file_has_1_line_per_id_and_version(self):
        plain = question("plain")
        better = question("better", context="topic")
        never = question("never", context="topic")
        self.run_tool(
            {plain["question"]: [HERBS], better["question"] + " topic": [HERBS]},
            plain,
            better,
            never,
        )
        lines = [json.loads(line) for line in self.saved(".jsonl").splitlines()]
        self.assertCountEqual(
            [(line["id"], line["version"], line["pass"], line["found"]) for line in lines],
            [
                ("plain", "as asked", 1, True),
                ("plain", "with topic", 1, True),
                ("better", "as asked", 1, False),
                ("better", "with topic", 1, True),
                ("never", "as asked", 1, False),
                ("never", "with topic", 1, False),
            ],
        )

    def places(self, name, version):
        lines = [json.loads(line) for line in self.saved(".jsonl").splitlines()]
        [found] = [x["places"] for x in lines if (x["id"], x["version"]) == (name, version)]
        self.assertEqual({place["folder"] for place in found} - {1}, set())
        return [(place["note"], place["line"]) for place in found]

    def test_all_places_are_saved_in_order_before_repeats_and_the_cut(self):
        item = question(context="topic")
        roses, shed = at("Text under Roses."), at("## Roses", "deep/shed.md")
        asked = [roses, roses, shed, ("gone.md", 7), ("garden.md", 999), ("garden.md", 0)]
        asked += [at("Text under Tulips."), at("Text under Ferns."), HERBS]
        self.run_tool({item["question"]: asked, item["question"] + " topic": [HERBS]}, item)
        self.assertEqual(self.places("good", "as asked"), asked)
        self.assertEqual(self.places("good", "with topic"), [HERBS])

    def test_one_search_for_both_versions_saves_its_places_twice(self):
        self.run_tool({question()["question"]: [HERBS]}, question(), question("none"))
        for version in ("as asked", "with topic"):
            self.assertEqual(self.places("good", version), [HERBS])
            self.assertEqual(self.places("none", version), [])

    def test_the_details_file_names_the_test_that_it_belongs_to(self):
        stdout, _ = self.run_tool({}, question())
        footer = self.footer(stdout)
        for line in self.saved(".jsonl").splitlines():
            test = json.loads(line)["run"]["test"]
            self.assertEqual(test["questions"], footer["questions fingerprint"])
            self.assertEqual(test["notes"], footer["notes fingerprint"])
            self.assertEqual(str(test["section rule"]), footer["section rule"])


if __name__ == "__main__":
    unittest.main()

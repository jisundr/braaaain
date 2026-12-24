"""T3: the section rules, the question checks, and a sample for each case.

Most tests run the command with a stand-in for `keyword.search`. The stand-in
logs the text of each search and returns the results that the test chose: a list
of (path of the note, line). So a test sees which section the tool gives a line.

What the tool shows, on stdout or stderr:
- a refused question: one line with its `id` and the reason
- the no-answer questions: their count, as "1 no-answer" or "no-answer questions: 1"
"""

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
import json, runpy, sys
from braaaain.methods import keyword

log = open(sys.argv.pop(1), "a", buffering=1, encoding="utf-8")
results = [tuple(result) for result in json.loads(sys.argv.pop(1))]

def search(notes, question, *more, **named):
    log.write(json.dumps(question) + "\\n")
    return list(results)

keyword.search = search
runpy.run_module("braaaain", run_name="__main__", alter_sys=True)
"""

HERBS = """\
Text before the first heading.

# Herbs

Text under Herbs.

## Watering  the Basil

Text under Watering.

### In summer

Text under In summer.

###### At noon

Text under At noon.

## Soil

Text under Soil.

# Tools

Text under Tools.
"""

TWICE = """\
# Repairs

## Parts

First copy.

## Steps

Text under Steps.

## Parts

Second copy.
"""

PLAIN = "A note with no headings.\n\nIts last line.\n"

CODE = """\
---
title: Scripts
# front matter comment
---
Text before the first heading.

## Backup

```sh
# backtick comment
```

After the backtick block.

~~~
# tilde comment
```
# still in the tilde block
~~~

After the tilde block.

````
```
# in the longer block
```
# still in the longer block
````

After the longer block.

    # indented comment

After the indented block.

#tag

After the tag.

---

## Restore

Text under Restore.

---
"""

NOTES = {
    "herbs.md": HERBS,
    "twice.md": TWICE,
    "plain.md": PLAIN,
    "code.md": CODE,
    "deep/shed.md": "# Shed\n\n## Soil\n\nText under Soil in the shed.\n",
}


def line_of(note, text, copy=1):
    """The number of the line with exactly this text; 1 is the first line."""
    lines = NOTES[note].splitlines()
    return [number for number, line in enumerate(lines, 1) if line == text][copy - 1]


def section(note, heading, **more):
    return {"note": note, "heading": heading, **more}


def question(name="good", **changes):
    """A question that is ready to score. A change to None leaves the field out."""
    item = {
        "id": name,
        "question": f"Words of {name}?",
        "context": "",
        "in_notes": True,
        "expected": [section("herbs", "Soil")],
        "answer_checked": True,
        "approved": True,
    }
    item.update(changes)
    return {key: value for key, value in item.items() if value is not None}


def score(run):
    """The Keyword score in the column "As asked", or None with no table."""
    rows = [
        [cell.strip() for cell in line.strip().strip("|").split("|")]
        for line in run.stdout.splitlines()
        if line.startswith("|")
    ]
    header = next((row for row in rows if row[0] == "Method"), None)
    keyword = next((row for row in rows if row[0] == "Keyword"), None)
    if header is None or keyword is None:
        return None
    return keyword[header.index("As asked")]


def shown(run):
    return (run.stdout + "\n" + run.stderr).splitlines()


def lines_with(run, name):
    return [
        line for line in shown(run) if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", line)
    ]


class ToolTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.notes = self.base / "notes"
        for name, text in NOTES.items():
            path = self.notes / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        self.settings = self.base / "settings.toml"
        self.settings.write_text(
            'notes = ["notes"]\nquestions = "questions.jsonl"\noutput = "out"\n',
            encoding="utf-8",
        )

    def run_command(self, *arguments):
        return subprocess.run(
            [sys.executable, *arguments],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )

    def write_questions(self, *questions):
        (self.base / "questions.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
        )

    def run_tool(self, results, *questions):
        """Return (the finished process, the texts that were searched)."""
        self.write_questions(*questions)
        paths = [(str(self.notes / note), line) for note, line in results]
        log = self.base / "searches.log"
        log.write_text("", encoding="utf-8")
        run = self.run_command(
            "-c", STAND_IN, str(log), json.dumps(paths), str(self.settings)
        )
        self.assertNotIn("Traceback", run.stderr)
        texts = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        return run, texts


class SectionRulesTest(ToolTest):
    def assert_found(self, answer, expected, *results):
        """Score one question; the results are the only ones of its search."""
        with self.subTest(expected=expected, results=results):
            run, _ = self.run_tool(results, question(expected=[expected]))
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(score(run), "1 of 1 (100%)" if answer else "0 of 1 (0%)")

    def test_rule_1_a_line_belongs_to_the_nearest_heading_above(self):
        noon = section("herbs", "At noon")
        self.assert_found(True, noon, ("herbs.md", line_of("herbs.md", "###### At noon")))
        self.assert_found(True, noon, ("herbs.md", line_of("herbs.md", "Text under At noon.")))
        self.assert_found(False, noon, ("herbs.md", line_of("herbs.md", "Text under In summer.")))
        self.assert_found(False, noon, ("herbs.md", line_of("herbs.md", "## Soil")))

    def test_the_note_counts_too_and_md_is_optional(self):
        shed = ("deep/shed.md", line_of("deep/shed.md", "Text under Soil in the shed."))
        self.assert_found(True, section("deep/shed", "Soil"), shed)
        self.assert_found(True, section("deep/shed.md", "Soil"), shed)
        self.assert_found(False, section("herbs", "Soil"), shed)

    def test_rule_2_a_hash_line_in_code_or_front_matter_is_not_a_heading(self):
        for text in (
            "# backtick comment",
            "After the backtick block.",
            "# still in the tilde block",
            "After the tilde block.",
            "# still in the longer block",
            "After the longer block.",
            "After the indented block.",
            "After the tag.",
        ):
            self.assert_found(True, section("code", "Backup"), ("code.md", line_of("code.md", text)))
        before = ("code.md", line_of("code.md", "Text before the first heading."))
        self.assert_found(True, section("code", ""), before)

    def test_rule_2_a_code_block_can_start_on_a_list_line(self):
        for mark, end in (("- ", "  "), ("1. ", "   "), ("10. ", "    "), ("- ", ""), ("* 2) ", "  ")):
            note = f"# First\n\n{mark}```sh\n# no heading\n{end}```\n\n# Second\n\nText.\n"
            (self.notes / "list.md").write_text(note, encoding="utf-8")
            self.assert_found(True, section("list", "First"), ("list.md", 4))
            self.assert_found(True, section("list", "Second"), ("list.md", 9))

    def test_only_a_line_break_starts_a_new_line(self):
        # Other tools, qmd too, count lines by the line break only.
        note = "One\u2028line\x0cwith\x85odd marks.\n\n# First\n\nText.\n\n# Second\n\nText.\n"
        (self.notes / "odd.md").write_text(note, encoding="utf-8")
        answer = section("odd", "Second")
        self.assert_found(True, answer, ("odd.md", 7))
        self.assert_found(False, answer, ("odd.md", 6))

    def test_a_question_can_hold_an_odd_line_mark(self):
        item = question(question="Where\u2028is it?", expected=[section("herbs", "Soil")])
        file = self.base / "questions.jsonl"
        file.write_text(json.dumps(item, ensure_ascii=False) + "\n", encoding="utf-8")
        run = self.run_command("-m", "braaaain", str(self.settings))
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_a_note_that_is_not_utf_8_does_not_stop_the_run(self):
        (self.notes / "old.md").write_bytes(b"# Caf\xe9\n\nText.\n")
        place = ("herbs.md", line_of("herbs.md", "Text under Soil."))
        self.assert_found(True, section("herbs", "Soil"), place)

    def test_rule_2_a_line_of_dashes_later_in_a_note_is_not_front_matter(self):
        restore = ("code.md", line_of("code.md", "Text under Restore."))
        self.assert_found(True, section("code", "Restore"), restore)
        self.assert_found(False, section("code", "Backup"), restore)

    def test_rule_2_holds_for_the_real_keyword_search(self):
        self.write_questions(
            question(expected=[section("code", "Backup")], question="tilde comment")
        )
        run = self.run_command("-m", "braaaain", str(self.settings))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(score(run), "1 of 1 (100%)")

    def test_rule_3_a_title_ends_at_the_next_heading_and_others_keep_their_sub_sections(self):
        texts = {
            text: ("herbs.md", line_of("herbs.md", text))
            for text in (
                "Text under Herbs.",
                "Text under Watering.",
                "Text under In summer.",
                "Text under At noon.",
                "Text under Soil.",
                "Text under Tools.",
            )
        }
        for heading, inside in (
            ("Herbs", list(texts)[:1]),
            ("Watering the Basil", list(texts)[1:4]),
            ("In summer", list(texts)[2:4]),
            ("Soil", list(texts)[4:5]),
            ("Tools", list(texts)[5:]),
        ):
            for text, result in texts.items():
                self.assert_found(text in inside, section("herbs", heading), result)

    def test_rule_3_a_title_with_no_other_heading_is_the_whole_note(self):
        lines = ["", "# Jam", "", "Boil the plums.", "", "Stir.", "", "The last line."]
        (self.notes / "jam.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        for line in range(2, len(lines) + 1):
            self.assert_found(True, section("jam", "Jam"), ("jam.md", line))
        # The text before the title is another section.
        self.assert_found(False, section("jam", "Jam"), ("jam.md", 1))

    def test_rule_3_a_title_ends_at_a_second_title(self):
        text = "# Jam\n\nBoil.\n\n# Jelly\n\nStrain.\n\n## Jars\n\nWash.\n"
        (self.notes / "jam.md").write_text(text, encoding="utf-8")
        for heading, right in (("Jam", 3), ("Jelly", 7)):
            for line in (3, 7, 11):
                self.assert_found(line == right, section("jam", heading), ("jam.md", line))

    def test_rule_3_the_real_keyword_search_can_find_a_title(self):
        for words, answer in (("text under herbs", "1 of 1 (100%)"), ("noon", "0 of 1 (0%)")):
            with self.subTest(words):
                item = question(expected=[section("herbs", "Herbs")], question=words)
                self.write_questions(item)
                run = self.run_command("-m", "braaaain", str(self.settings))
                self.assertEqual(score(run), answer, run.stderr)

    def test_rule_4_letter_case_and_extra_spaces_do_not_matter(self):
        result = ("herbs.md", line_of("herbs.md", "Text under Watering."))
        for heading in ("Watering the Basil", "  WATERING the   basil "):
            self.assert_found(True, section("herbs", heading), result)

    def test_rule_5_an_empty_heading_is_the_text_before_the_first_heading(self):
        empty = section("herbs", "")
        self.assert_found(True, empty, ("herbs.md", 1))
        self.assert_found(False, empty, ("herbs.md", line_of("herbs.md", "# Herbs")))
        self.assert_found(False, empty, ("herbs.md", line_of("herbs.md", "Text under Tools.")))

    def test_rule_5_an_empty_heading_is_the_whole_note_with_no_headings(self):
        for line in (1, line_of("plain.md", "Its last line.")):
            self.assert_found(True, section("plain", ""), ("plain.md", line))

    def test_rule_6_occurrence_says_which_copy_is_right(self):
        first = ("twice.md", line_of("twice.md", "First copy."))
        second = ("twice.md", line_of("twice.md", "Second copy."))
        self.assert_found(True, section("twice", "Parts", occurrence=1), first)
        self.assert_found(False, section("twice", "Parts", occurrence=1), second)
        self.assert_found(False, section("twice", "Parts", occurrence=2), first)
        self.assert_found(True, section("twice", "Parts", occurrence=2), second)

    def test_rule_7_a_result_that_does_not_exist_is_wrong(self):
        after = len(HERBS.splitlines()) + 1
        self.assert_found(False, section("herbs", "Tools"), ("herbs.md", after))
        for line in (0, -1):
            self.assert_found(False, section("herbs", ""), ("herbs.md", line))
            self.assert_found(False, section("herbs", "Tools"), ("herbs.md", line))
        self.assert_found(False, section("herbs", ""), ("gone.md", 1))

    def test_rule_7_a_result_that_does_not_exist_keeps_its_place(self):
        soil = section("herbs", "Soil")
        right = ("herbs.md", line_of("herbs.md", "Text under Soil."))
        wrong = [("gone.md", 1), ("plain.md", 999), ("deep/gone.md", 7), ("twice.md", 0)]
        self.assert_found(True, soil, *wrong, right)
        self.assert_found(False, soil, *wrong, ("gone-too.md", 1), right)


class QuestionChecksTest(ToolTest):
    RIGHT = ("herbs.md", line_of("herbs.md", "Text under Soil."))

    def assert_refused(self, reason, **changes):
        """The question gets no search and no score; its id and the reason show."""
        with self.subTest(**changes):
            bad = question("q-7", **changes)
            run, texts = self.run_tool([self.RIGHT], question(), bad)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(set(texts), {question()["question"]})
            self.assertEqual(score(run), "1 of 1 (100%)")
            lines = lines_with(run, "q-7")
            self.assertEqual(len(lines), 1, "no single line with the id")
            self.assertFalse(lines[0].startswith("|"), "the id is in the table")
            self.assertRegex(lines[0].replace("q-7", "").lower(), reason)
            self.assertEqual(lines_with(run, "good"), [])
            return lines[0].replace("q-7", "")

    # AC3

    def test_a_question_that_is_not_approved_is_refused(self):
        self.assert_refused("approved", approved=False)
        self.assert_refused("approved", approved=None)

    def test_a_question_with_an_unchecked_answer_is_refused(self):
        self.assert_refused("checked", answer_checked=False)
        self.assert_refused("checked", answer_checked=None)

    def test_a_question_with_no_text_is_refused(self):
        for text in (None, "", "  ", 5):
            self.assert_refused("question", question=text)
        self.assert_refused("context", context=5)

    def test_a_question_with_an_id_that_is_not_unique_is_refused(self):
        place = ("herbs.md", line_of("herbs.md", "Text under Soil."))
        ready = [question(name, expected=[section("herbs", "Soil")]) for name in ("a", "b", "a")]
        run, texts = self.run_tool([place], *ready)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(len(texts), 1)
        self.assertEqual(run.stderr.count("refused a: "), 2)
        run, _ = self.run_tool([place], *ready[:2], question(None))
        self.assertIn("refused None: ", run.stderr)

    def test_a_question_with_no_expected_section_is_refused(self):
        self.assert_refused("expected", expected=[])
        self.assert_refused("expected", expected=None)

    def test_an_expected_note_that_is_not_in_the_notes_is_refused(self):
        self.assert_refused("note", expected=[section("gone", "Soil")])
        self.assert_refused("note", expected=[section("gone", "")])
        # One right section does not make up for a missing one.
        self.assert_refused(
            "note", expected=[section("herbs", "Soil"), section("gone", "Soil")]
        )

    def test_an_expected_heading_that_is_not_in_the_note_is_refused(self):
        for expected in (
            section("herbs", "Roof"),
            section("plain", "Soil"),
            section("code", "tilde comment"),
            section("code", "front matter comment"),
            section("twice", "Parts", occurrence=3),
            section("twice", "Parts", occurrence=0),
            section("herbs", "Soil", occurrence=2),
        ):
            self.assert_refused("heading|occurrence", expected=[expected])

    def test_a_heading_that_is_there_twice_needs_an_occurrence(self):
        copies = [line_of("twice.md", "## Parts", copy) for copy in (1, 2)]
        for heading in ("Parts", " parts"):
            reason = self.assert_refused(
                "twice|occurrence|copies", expected=[section("twice", heading)]
            )
            if reason is not None:
                numbers = [int(number) for number in re.findall(r"\d+", reason)]
                for copy in copies:
                    self.assertIn(copy, numbers)

    def test_a_copy_in_a_code_block_does_not_make_a_heading_ambiguous(self):
        text = "# Jam\n\n```\n# Jam\n```\n\nBoil the plums.\n"
        (self.notes / "jam.md").write_text(text, encoding="utf-8")
        run, texts = self.run_tool(
            [("jam.md", 7)], question(expected=[section("jam", "Jam")])
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(set(texts), {question()["question"]})
        self.assertEqual(score(run), "1 of 1 (100%)")

    def test_a_run_with_only_refused_questions_is_an_error(self):
        run, texts = self.run_tool(
            [self.RIGHT],
            question("q-7", approved=False),
            question("q-8", answer_checked=False),
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertEqual(texts, [])
        self.assertIsNone(score(run))
        for name in ("q-7", "q-8"):
            self.assertEqual(len(lines_with(run, name)), 1, run.stderr)

    # AC4

    def test_a_no_answer_question_is_counted_and_not_searched(self):
        for count in (1, 2):
            with self.subTest(count):
                empty = [
                    question(f"none-{number}", in_notes=False, expected=[])
                    for number in range(count)
                ]
                run, texts = self.run_tool([self.RIGHT], question(), *empty)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(set(texts), {question()["question"]})
                self.assertEqual(score(run), "1 of 1 (100%)")
                match = re.search(
                    r"(\d+) no[- ]answer|no[- ]answer[^\d\n|]*(\d+)",
                    "\n".join(shown(run)),
                    re.IGNORECASE,
                )
                self.assertIsNotNone(match, "no count of no-answer questions")
                self.assertEqual(int(match[1] or match[2]), count)

    def test_a_no_answer_question_that_is_not_checked_or_approved_is_refused(self):
        self.assert_refused("checked", in_notes=False, answer_checked=False)
        self.assert_refused("approved", in_notes=False, approved=False)


class SampleCasesTest(ToolTest):
    """AC17: the samples hold each case in "Sample cases" of the requirements."""

    def setUp(self):
        super().setUp()
        text = (ROOT / "samples" / "questions.jsonl").read_text(encoding="utf-8")
        self.questions = [json.loads(line) for line in text.splitlines() if line.strip()]
        self.ready = [
            item
            for item in self.questions
            if item.get("approved") is True and item.get("answer_checked") is True
        ]
        self.headings = [
            [
                " ".join(line.lstrip("#").split()).casefold()
                for line in path.read_text(encoding="utf-8").splitlines()
                if re.match(r"#{1,6}\s", line)
            ]
            for path in (ROOT / "samples" / "notes").rglob("*.md")
        ]

    def test_a_note_has_no_headings(self):
        self.assertIn([], self.headings)

    def test_a_note_has_the_same_heading_twice(self):
        self.assertTrue(any(len(set(names)) < len(names) for names in self.headings))

    def test_a_question_has_a_context(self):
        self.assertTrue(
            any(item.get("context") and item["in_notes"] for item in self.ready)
        )

    def test_a_question_has_no_answer_in_the_notes(self):
        self.assertTrue(any(item["in_notes"] is False for item in self.ready))

    def test_questions_to_refuse_are_there_and_the_tool_refuses_them(self):
        cases = {
            "unchecked": [
                item
                for item in self.questions
                if item.get("approved") is True and item.get("answer_checked") is not True
            ],
            "approved false": [
                item for item in self.questions if item.get("approved") is False
            ],
            "no approved": [item for item in self.questions if "approved" not in item],
        }
        samples = self.base / "samples"
        shutil.copytree(ROOT / "samples", samples)
        run = self.run_command("-m", "braaaain", str(samples / "settings.toml"))
        self.assertEqual(run.returncode, 0, run.stderr)
        for name, items in cases.items():
            with self.subTest(name):
                self.assertTrue(items, "no sample question for this case")
                for item in items:
                    self.assertTrue(lines_with(run, item["id"]), "not shown as refused")


if __name__ == "__main__":
    unittest.main()

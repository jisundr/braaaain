"""T8: the scoring tool takes steps 1 and 2 together as the method `search-2`.

Its row has the results of the search command. With no model or package it shows "not
run", never the score of step 1, and the scoring tool never asks for a download.
"""

import json
import shutil
import unittest

from tests.test_meaning import MeaningTest
from tests.test_models import OFF, THIRSTY, StandInTest
from tests.test_score import table
from tests.test_search import OFFLINE, checksums
from tests.test_search_scoring import question

NOT_RUN = ["not run"] * 2 + ["-"] * 4


class RowTest(MeaningTest):
    """AC12"""

    def score(self, **variables):
        shutil.rmtree(self.samples / "results", ignore_errors=True)
        run = self.run_tool(self.settings, **variables)
        header, _, *rows = table(run.stdout)
        [file] = (self.samples / "results").glob("*.jsonl")
        lines = map(json.loads, file.read_text(encoding="utf-8").splitlines())
        return {row[0]: dict(zip(header, row)) for row in rows}, list(lines), run.stderr

    def write_questions(self, *questions):
        (self.samples / "questions.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
        )

    def test_one_run_has_a_row_for_keyword_and_each_step(self):
        self.write_questions(
            question("meaning", THIRSTY, "balcony-garden", "Watering"),
            question("words", "jar", "spare-key", ""),
        )
        before = checksums(self.notes)
        rows, _, messages = self.score()
        self.assertEqual(rows["Keyword"]["As asked"], "1 of 2 (50%)")
        self.assertEqual(rows["search-1"]["As asked"], "1 of 2 (50%)")
        self.assertEqual(rows["search-2"]["As asked"], "2 of 2 (100%)")
        self.assertEqual(rows["search-2"]["Cost"], "$0")
        self.assertNotIn(OFF, messages)
        self.assertEqual(checksums(self.notes), before)

    def test_its_places_are_the_results_of_the_command_with_no_second_look(self):
        _, lines, _ = self.score()
        found = [line for line in lines if line["method"] == "search-2"]
        self.assertEqual(len(found), 10)
        text = (self.samples / "questions.jsonl").read_text(encoding="utf-8")
        asked = {item["id"]: item["question"] for item in map(json.loads, text.splitlines())}
        for line in found:
            if line["version"] == "as asked":
                results, _ = self.search(asked[line["id"]], STAND_IN_FAULT="judge")
                places = [(result["path"], result["line"]) for result in results]
                self.assertEqual([(p["note"], p["line"]) for p in line["places"]], places)

    def test_a_changed_model_or_one_that_does_not_start_shows_not_run(self):
        [file] = self.index.rglob("network.onnx")
        for variables in ({"STAND_IN_FAULT": "1"}, {}):
            with self.subTest(variables):
                rows, lines, messages = self.score(**variables)
                self.assertEqual(list(rows["search-2"].values())[1:], NOT_RUN)
                self.assertRegex(rows["search-1"]["As asked"], r"^[1-5] of 5 ")
                self.assertEqual({x["method"] for x in lines}, {"keyword", "search-1"})
                self.assertEqual(messages.count(OFF), 1)
                self.assertEqual(self.logged("url"), [])
                file.write_bytes(b"changed")


    def test_data_that_cannot_be_written_shows_not_run_and_keeps_the_other_rows(self):
        self.search("jar")
        self.add_note("fruit.md", "A kumquat.\n")
        (self.index / "vectors.sqlite").chmod(0o444)
        rows, _, messages = self.score()
        self.assertEqual(list(rows["search-2"].values())[1:], NOT_RUN)
        self.assertRegex(rows["search-1"]["As asked"], r"^[1-5] of 5 ")
        self.assertEqual(messages.count(OFF), 1)


class NoModelTest(StandInTest):
    """AC13"""

    def test_it_shows_not_run_and_never_asks_in_a_terminal(self):
        for code in (None, ("-S", "-c", OFFLINE)):  # No model, then no package.
            with self.subTest(code):
                extra = {"code": code} if code else {}
                shown = self.in_terminal(self.settings, **extra)
                rows = {row[0]: row[1:] for row in table(shown.replace("\r\n", "\n"))}
                self.assertEqual(rows["search-2"], NOT_RUN)
                self.assertRegex(rows["search-1"][0], r"^[1-5] of 5 ")
                self.assertEqual(shown.count(OFF), 1)
                self.assertEqual(self.logged("url"), [])

    def test_when_it_is_not_chosen_it_shows_not_run_with_no_message(self):
        text = self.settings.read_text(encoding="utf-8")
        self.settings.write_text(text.replace(', "search-2"', ""), encoding="utf-8")
        run = self.run_tool(self.settings)
        self.assertIn("| search-2 | not run |", run.stdout)
        self.assertNotIn(OFF, run.stderr)


if __name__ == "__main__":
    unittest.main()

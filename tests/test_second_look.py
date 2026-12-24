"""T9: the second look and its row `search-3`, with the stand-in models.

It only changes the order of the best 50 of steps 1 and 2 joined. The checks with the
real model are in `real_model.py`.
"""

import json
import random
import unittest
from unittest import mock

from braaaain.search import join, models, runner, second_look, steps
from tests.test_meaning import FILLER, MeaningTest
from tests.test_meaning_scoring import NOT_RUN, RowTest
from tests.test_models import OFF, SECOND_OFF, THIRSTY, StandInTest
from tests.test_score import table
from tests.test_search import OFFLINE, SPARE_KEY, checksums
from tests.test_search_scoring import question


def rows_of(*names):
    return [{"folder": "", "path": name, "line": 1} for name in names]


def names_of(rows):
    return [row["path"] for row in rows]


def engine_of(scores):
    """A model that gives these scores to these texts."""
    return mock.Mock(**{"score.side_effect": lambda _, text: scores[text]})


class OrderTest(unittest.TestCase):
    def test_it_gives_the_same_sections_in_the_order_of_their_scores(self):
        """AC9, R9"""
        chance = random.Random(4)
        for count in (1, 2, 5, 50):
            rows = rows_of(*(f"n{number}" for number in range(count)))
            scores = {f"text {number}": chance.uniform(-9, 9) for number in range(count)}
            found = second_look.order(engine_of(scores), "q", rows, list(scores))
            self.assertCountEqual(names_of(found), names_of(rows))
            in_order = [scores[f"text {row['path'][1:]}"] for row in found]
            self.assertEqual(in_order, sorted(scores.values(), reverse=True))

    def test_equal_scores_keep_the_order_from_before(self):
        engine = engine_of({"a": 1, "b": 2, "c": 1})
        found = second_look.order(engine, "q", rows_of("x", "y", "z"), ["a", "b", "c"])
        self.assertEqual(names_of(found), ["y", "x", "z"])

    def test_a_question_that_is_too_long_is_not_read(self):
        engine = mock.Mock(**{"reads.return_value": False})
        with self.assertRaisesRegex(models.Off, "too long"):
            second_look.order(engine, "long", rows_of("x", "y"), ["a", "b"])
        engine.score.assert_not_called()

    def test_ctrl_c_is_not_a_fault_of_the_model(self):
        engine = mock.Mock(**{"score.side_effect": KeyboardInterrupt})
        with self.assertRaises(KeyboardInterrupt):
            second_look.order(engine, "q", rows_of("x", "y"), ["a", "b"])

    def test_no_sections_need_no_model(self):
        self.assertEqual(second_look.order(None, "q", [], []), [])


class DepthTest(unittest.TestCase):
    def test_it_gets_the_best_50_of_the_joined_list(self):
        # 2 lists with no section in both: 100 together.
        lists = [rows_of(*(f"{kind}{n:02}" for n in range(50))) for kind in "ab"]
        joined = names_of(join.join(lists))
        # The higher the joined place, the better the second look: 50 is the best one.
        engine = engine_of({name: place for place, name in enumerate(joined)})
        meaning = mock.Mock(
            **{
                "search.side_effect": lambda _, limit: lists[1][:limit],
                "best_parts.side_effect": lambda _, rows: names_of(rows),
            }
        )
        tools = steps.Tools(None, meaning, engine)
        with mock.patch(
            "braaaain.search.keywords.search", side_effect=lambda _, __, limit: lists[0][:limit]
        ):
            found = steps.search(tools, "q")
        self.assertEqual(engine.score.call_count, 50)
        self.assertEqual(names_of(found), joined[49:44:-1])


class SearchTest(MeaningTest):
    def test_it_changes_the_order(self):
        self.add_note("a.md", f"# Kumquat\n\nKumquat kumquat.\n\n{FILLER * 60}\n")
        self.add_note("b.md", "A kumquat.\n")
        before, messages = self.search("kumquat", STAND_IN_FAULT="judge")
        self.assertEqual(before[0]["path"], "a.md")
        self.assertEqual(messages.count(SECOND_OFF), 1)
        after, messages = self.search("kumquat")
        self.assertEqual(after[0]["path"], "b.md")
        self.assertNotIn(" off", messages)
        # Fewer than 50 sections in all, but each one that it got is still there once.
        self.assertEqual(len(self.logged("pair")), 11)

    def test_it_reads_the_best_part_and_makes_no_vector_again(self):
        self.add_note(
            "long.md", f"# Walls\n\n{FILLER * 900}\n\nThe damson is behind it.\n\n{FILLER * 900}\n"
        )
        self.search("jar")
        parts = self.logged("text")[:-1]
        self.assertEqual(self.paths("plum")[0], "long.md")
        self.assertEqual(self.logged("text"), ["question: plum"])
        pairs = self.logged("pair")
        self.assertEqual({asked for asked, _ in pairs}, {"plum"})
        # Each text is a part that has a vector, with its title and heading path in front.
        self.assertLessEqual({text for _, text in pairs}, set(parts))
        [text] = [text for _, text in pairs if text.startswith("Walls\nWalls\n\n")]
        self.assertIn("damson", text)
        self.assertLess(len(text.split()), 310)

    def test_a_question_with_a_wrong_byte_gives_results(self):
        self.assertIn("spare-key.md", self.paths("jar \udcff"))
        self.assertTrue(self.logged("pair"))

    def test_the_notes_stay_as_they_are_and_an_update_gives_the_same_as_a_new_index(self):
        before = checksums(self.samples)
        self.search(THIRSTY)
        self.assertEqual(checksums(self.samples), before)
        self.add_note("fruit.md", "A damson and a door.\n")
        self.assert_as_new(THIRSTY, "plum doorway")


class FaultTest(MeaningTest):
    """When it cannot finish, the results of the steps before it are not lost."""

    CASES = (("jar", {"STAND_IN_FAULT": "score"}, "made-up"), ("jar " * 400, {}, "too long"))

    def test_the_command_gives_the_results_of_steps_1_and_2_and_says_so(self):
        for asked, variables, reason in self.CASES:
            with self.subTest(reason):
                expected, _ = self.search(asked, STAND_IN_FAULT="judge")
                self.assertTrue(expected)
                results, messages = self.search(asked, **variables)
                self.assertEqual(results, expected)
                self.assertEqual(messages.count(" off"), 1)
                self.assertRegex(messages, rf"{SECOND_OFF}: .*{reason}")

    def test_the_data_that_cannot_be_written_turns_off_what_was_on(self):
        for variables, both in (({}, True), ({"STAND_IN_FAULT": "judge"}, False)):
            self.search("jar")
            self.add_note(f"fruit{both}.md", "A kumquat.\n")
            self.vectors_file().chmod(0o444)
            _, messages = self.search("kumquat", **variables)
            self.vectors_file().chmod(0o644)
            with self.subTest(both=both):
                self.assertRegex(messages, OFF + ".*: its data: ")
                self.assertEqual(f"{OFF}, and the second look too: its data" in messages, both)


class MissingTest(StandInTest):
    """AC10, AC11: someone who already has the model of step 2, and other cases."""

    def setUp(self):
        super().setUp()
        self.download()

    def remove(self, name):
        for folder in (self.index / "models").glob(f"{name}-*"):
            for file in folder.rglob("*.*"):
                if file.is_file():
                    file.unlink()

    def test_without_it_the_steps_before_it_work_and_1_message_says_so(self):
        expected, _ = self.search(THIRSTY, STAND_IN_FAULT="judge")
        self.assertTrue(expected)
        self.remove("judge")
        results, messages = self.search(THIRSTY)
        self.assertEqual(results, expected)
        self.assertEqual(messages.count(" off"), 1)
        self.assertRegex(messages, rf"{SECOND_OFF}: no model judge\..*braaaain download")
        self.assertEqual(self.logged("url"), [])

    def test_with_only_the_second_model_1_message_names_both_steps(self):
        self.remove("small-a")
        results, messages = self.search("jar")
        self.assertIn(SPARE_KEY, results[0]["text"])
        self.assertEqual(self.logged("pair"), [])
        self.assertEqual(messages.count(" off"), 1)
        self.assertRegex(messages, rf"{OFF}, and the second look too: no model small-a\.")

    def test_it_asks_only_for_what_is_missing(self):
        both = self.base / "both"
        self.index.rename(both)
        whole = self.in_terminal("search", self.settings, THIRSTY, answer="n")
        self.index.rename(self.base / "refused")
        both.rename(self.index)
        self.remove("judge")
        shown = self.in_terminal("search", self.settings, THIRSTY, answer="y")
        self.assertEqual(shown.count("[y/N]"), 1)
        self.assertRegex(whole, r"needs: small-a and judge, 11 MB")
        self.assertRegex(shown, r"needs: judge, 6 MB")
        self.assertNotIn(" off", shown)
        self.assertEqual([("/judge/" in url) for url in self.logged("url")], [True] * 3)

    def test_a_no_keeps_the_search_by_meaning_and_is_not_asked_again(self):
        self.remove("judge")
        for answer in ("n", None):
            shown = self.in_terminal("search", self.settings, THIRSTY, answer=answer)
            self.assertEqual(shown.count("[y/N]"), 1 if answer else 0)
            self.assertIn(SECOND_OFF, shown)
            self.assertNotIn(OFF, shown)
            self.assertIn("balcony-garden.md", shown)
            self.assertEqual(self.logged("url"), [])

    def test_a_no_from_before_step_3_still_counts(self):
        self.remove("small-a")
        self.remove("judge")
        [folder] = (self.index / "models").glob("small-a-*")
        (self.index / "models" / f"no-{folder.name}").touch()
        self.assertIn(OFF, self.in_terminal("search", self.settings, "jar"))

    def test_a_no_to_it_does_not_stop_the_question_for_another_model(self):
        self.remove("judge")
        self.in_terminal("search", self.settings, "jar", answer="n")
        self.write_settings('model = "small-b"\n')
        shown = self.in_terminal("search", self.settings, THIRSTY, answer="y")
        self.assertRegex(shown, r"needs: small-b, 4 MB")
        self.assertIn(SECOND_OFF, shown)
        self.assertNotIn(OFF, shown)
        self.assertFalse([url for url in self.logged("url") if "/judge/" in url])

    def test_a_failed_download_of_it_keeps_the_search_by_meaning(self):
        self.remove("small-a")
        self.remove("judge")
        shown = self.in_terminal(
            "search", self.settings, THIRSTY, answer="y", STAND_IN_NET="judge"
        )
        self.assertIn("balcony-garden.md", shown)
        self.assertRegex(shown, rf"{SECOND_OFF}: the download failed")
        self.assertNotIn(OFF, shown)

    def test_another_processor_does_not_download_or_use_it(self):
        self.remove("judge")
        other = {"STAND_IN_MACHINE": "x86_64"}
        self.run_tool("download", self.settings, **other)
        self.assertEqual(self.logged("url"), [])
        shown = self.in_terminal("search", self.settings, THIRSTY, **other)
        self.assertIn("balcony-garden.md", shown)
        self.assertEqual(shown.count(" off"), 1)
        self.assertRegex(shown, rf"{SECOND_OFF}: .*ARM.*x86_64")

    def test_the_processor_of_a_mac_and_of_linux(self):
        for name, right in (("arm64", True), ("aarch64", True), ("x86_64", False)):
            with mock.patch("platform.machine", return_value=name):
                self.assertEqual(runner.right_processor(), right)


class SecondRowTest(RowTest):
    """AC12, AC13: the row `search-3`. The tests of `search-2` run again beside it."""

    def write_settings(self, extra="", index="../index"):
        super().write_settings(extra, index)
        text = self.settings.read_text(encoding="utf-8")
        text = text.replace('"search-2"', '"search-2", "search-3"')
        self.settings.write_text(text, encoding="utf-8")

    def test_it_has_its_own_row_and_the_others_keep_theirs(self):
        self.add_note("a.md", f"# Fruit\n\n## One\n\nKumquat. {FILLER * 60}\n")
        for number in range(6):
            self.add_note(f"b{number}.md", f"Kumquat kumquat {FILLER * 9}\n")
        self.write_questions(question("words", "jar", "spare-key", ""))
        rows, with_it, _ = self.score()
        self.assertRegex(rows["search-3"]["As asked"], r"^1 of 1 ")
        self.assertEqual(rows["search-3"]["Cost"], "$0")
        text = self.settings.read_text(encoding="utf-8")
        self.settings.write_text(text.replace(', "search-3"', ""), encoding="utf-8")
        rows, without, _ = self.score()
        self.assertEqual(list(rows["search-3"].values())[1:], NOT_RUN)

        def places(lines):
            return [(x["method"], x["version"], x["places"]) for x in lines]

        self.assertEqual(places(without), places(with_it)[: len(without)])
        self.assertEqual({x["method"] for x in with_it[len(without) :]}, {"search-3"})

    def test_its_places_are_the_results_of_the_command(self):
        _, lines, _ = self.score()
        found = [line for line in lines if line["method"] == "search-3"]
        self.assertEqual(len(found), 10)
        text = (self.samples / "questions.jsonl").read_text(encoding="utf-8")
        asked = {item["id"]: item["question"] for item in map(json.loads, text.splitlines())}
        for line in found:
            if line["version"] == "as asked":
                results, messages = self.search(asked[line["id"]])
                self.assertNotIn(" off", messages)
                places = [(result["path"], result["line"]) for result in results]
                self.assertEqual([(p["note"], p["line"]) for p in line["places"]], places)

    def test_without_the_second_model_only_its_row_shows_not_run(self):
        [file] = self.index.rglob("judge.onnx")
        for variables in ({"STAND_IN_FAULT": "judge"}, {"STAND_IN_MACHINE": "x86_64"}, {}):
            with self.subTest(variables):
                rows, lines, messages = self.score(**variables)
                self.assertEqual(list(rows["search-3"].values())[1:], NOT_RUN)
                self.assertRegex(rows["search-2"]["As asked"], r"^[1-5] of 5 ")
                self.assertNotIn("search-3", {line["method"] for line in lines})
                self.assertEqual(messages.count(SECOND_OFF), 1)
                self.assertNotIn(OFF, messages)
                self.assertEqual(self.logged("url"), [])
                file.write_bytes(b"changed")

    def test_a_changed_model_or_one_that_does_not_start_shows_not_run(self):
        rows, lines, _ = self.score(STAND_IN_FAULT="1")
        for name in ("search-2", "search-3"):
            self.assertEqual(list(rows[name].values())[1:], NOT_RUN)
        self.assertEqual({line["method"] for line in lines}, {"keyword", "search-1"})

    def test_data_that_cannot_be_written_shows_not_run_and_keeps_the_other_rows(self):
        self.search("jar")
        self.add_note("fruit.md", "A kumquat.\n")
        (self.index / "vectors.sqlite").chmod(0o444)
        rows, _, _ = self.score()
        self.assertEqual(list(rows["search-3"].values())[1:], NOT_RUN)
        self.assertRegex(rows["search-1"]["As asked"], r"^[1-5] of 5 ")

    def test_a_question_that_it_cannot_score_shows_not_run(self):
        """R13: never the score of step 2 in its row."""
        long = question("long", "jar " * 400, "spare-key", "")
        for variables, asked in (({"STAND_IN_FAULT": "score"}, []), ({}, [long])):
            with self.subTest(variables):
                self.write_questions(question("words", "jar", "spare-key", ""), *asked)
                rows, lines, messages = self.score(**variables)
                self.assertEqual(list(rows["search-3"].values())[1:], NOT_RUN)
                self.assertNotIn("not run", rows["search-2"].values())
                self.assertNotIn("search-3", {line["method"] for line in lines})
                self.assertEqual(messages.count(SECOND_OFF), 1)

    def test_with_nothing_installed_it_never_asks_in_a_terminal(self):
        shown = self.in_terminal(self.settings, code=("-S", "-c", OFFLINE))
        rows = {row[0]: row[1:] for row in table(shown.replace("\r\n", "\n"))}
        self.assertEqual(rows["search-3"], NOT_RUN)
        self.assertIn("pip install", shown)


class ModelFilesTest(unittest.TestCase):
    def test_the_last_layers_count_in_the_size_and_the_check(self):
        second = models.SECOND_LOOK
        self.assertEqual(len(second.files), 5)
        self.assertEqual(models.megabytes([second]), "21 MB")


if __name__ == "__main__":
    unittest.main()

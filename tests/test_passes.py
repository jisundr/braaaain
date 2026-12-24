"""T7: several passes of the grep agent, and passes added to a saved run.

The tests use the stand-in model of T6; see `tests/test_agent.py`. The names here:
- `passes` in the `[agent]` settings is the number of passes that this run makes.
  When it is not set, the run makes 1.
- `add_to` in `[agent]` is the details file (`.jsonl`) of a saved run. Its path is
  relative to the settings file. The new passes join the passes of that run. The
  result is a new table and a new details file with all passes; the saved run
  stays as it is.

The tool adds passes only when the test is the same: the questions, the notes, the
model, its effort and the prompt. If not, it stops before any search.
"""

import json
import re
import shutil
import unittest
from unittest import mock

from tests import test_agent
from tests.test_agent import (
    HERBS,
    ONE_DOLLAR,
    AgentTest,
    answers,
    checksums,
    finds,
    question,
)

AS_ASKED, WITH_TOPIC = "as asked", "with topic"
RANGES = ("Lowest-highest, as asked", "Lowest-highest, with topic")


def ten():
    """10 questions: 6 are always found, 3 never, and number 6 has a topic."""
    items = [question(f"number-{number}") for number in range(10)]
    items[6]["context"] = "topic"
    return items


def plan(*changing):
    """The plan for `ten()`: `changing` is number 6 as asked, in each pass."""
    items = ten()
    turns = {item["question"]: finds(HERBS) for item in items[:6]}
    turns[items[6]["question"]] = tuple(finds(HERBS) if found else answers() for found in changing)
    turns[items[6]["question"] + " topic"] = finds(HERBS)
    return turns


class PassesTest(AgentTest):
    def details(self, method="agent"):
        """The saved results of a method, as (id, version, pass, found)."""
        lines = [json.loads(line) for line in self.saved(".jsonl").splitlines()]
        return [
            (line["id"], line["version"], line["pass"], line["found"])
            for line in lines
            if line["method"] == method
        ]

    def label(self):
        return self.row()["Method"]

    def keep(self, name="first"):
        """Move the saved run, because the next run of the test clears the output.

        Return its details file as the setting `add_to` names it.
        """
        self.saved(".jsonl")
        folder = self.output.rename(self.base / name)
        [details] = folder.glob("*.jsonl")
        return f"../{name}/{details.name}"

    def assert_ten(self):
        """The row and the details of 3 passes that find 6, 7 and 6 of 10."""
        row = self.row()
        self.assertEqual(row["Method"], "Grep agent, 3 passes")
        self.assertEqual(row["As asked"], "6.3 of 10 (63%)")
        self.assertEqual(row["With topic"], "7.0 of 10 (70%)")
        self.assertEqual([row[name] for name in RANGES], ["6-7", "7-7"])
        lines = self.details()
        self.assertCountEqual(
            [line[:3] for line in lines],
            [
                (item["id"], version, number)
                for item in ten()
                for version in (AS_ASKED, WITH_TOPIC)
                for number in (1, 2, 3)
            ],
        )
        for version, wanted in ((AS_ASKED, [6, 7, 6]), (WITH_TOPIC, [7, 7, 7])):
            found = [
                sum(line[3] for line in lines if line[1:3] == (version, number))
                for number in (1, 2, 3)
            ]
            self.assertEqual(found, wanted)


class SeveralPassesTest(PassesTest):
    """AC11, and AC16 for the passes."""

    def test_3_passes_show_the_average_and_the_lowest_and_highest(self):
        self.run_tool(plan(False, True, False), *ten(), agent={"passes": 3})
        self.assert_ten()

    def test_by_default_1_pass_runs_with_no_range(self):
        _, calls = self.run_tool({question()["question"]: answers()}, question())
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.label(), "Grep agent")
        self.assertEqual([self.row()[name] for name in RANGES], ["-", "-"])
        self.assertEqual({line[2] for line in self.details()}, {1})

    def test_each_pass_searches_again_and_only_the_agent_has_passes(self):
        item = question()
        _, calls = self.run_tool({item["question"]: answers()}, item, agent={"passes": 2})
        # With no topic, 1 search in each pass counts for both versions.
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.label(), "Grep agent, 2 passes")
        keyword = self.row("Keyword")
        self.assertEqual(keyword["Method"], "Keyword")
        self.assertEqual([keyword[name] for name in RANGES], ["-", "-"])
        self.assertCountEqual(
            [line[:3] for line in self.details("keyword")],
            [("good", AS_ASKED, 1), ("good", WITH_TOPIC, 1)],
        )

    def test_the_searches_and_the_cost_of_all_passes_are_shown_before_the_yes(self):
        items = question("one", context="topic"), question("two")
        costs = []
        for passes, searches in ((1, 3), (3, 9)):
            with self.subTest(passes=passes):
                run, calls = self.run_tool({}, *items, agent={"passes": passes}, answer="no\n")
                self.assertEqual(calls, [])
                self.assert_not_run()
                self.assertRegex(run.stderr, rf"\b{searches} searches\b")
                # The other amount is the cap.
                costs.append(min(map(float, re.findall(r"\$(\d+(?:\.\d+)?)", run.stderr))))
        self.assertAlmostEqual(costs[1], 3 * costs[0], delta=0.03)

    def test_the_cost_is_for_all_passes(self):
        item = question()
        self.run_tool({item["question"]: answers(usage=ONE_DOLLAR)}, item, agent={"passes": 3})
        self.assertAlmostEqual(self.cost(), 3)

    def test_the_cap_is_for_all_passes(self):
        items = question("one"), question("two")
        turns = {item["question"]: answers(usage=ONE_DOLLAR) for item in items}
        _, calls = self.run_tool(turns, *items, agent={"passes": 3, "cap_usd": 3})
        self.assertEqual(len(calls), 3)
        self.assert_incomplete()

    def test_a_failure_in_a_later_pass_is_incomplete(self):
        item = question()
        turns = (finds(HERBS), answers(stop_reason="refusal"))
        self.run_tool({item["question"]: turns}, item, agent={"passes": 2})
        self.assert_incomplete()

    def test_a_wrong_number_of_passes_stops_before_the_run(self):
        for passes in (0, -1, 1.5, "two"):
            with self.subTest(passes=passes):
                run, calls = self.start_tool({}, question(), agent={"passes": passes})
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("passes", run.stderr)
                self.assertNotIn("Traceback", run.stderr)
                self.assertEqual(calls, [])


class InterruptedTest(PassesTest):
    """Ctrl-C ends the run, and keeps what is finished and paid."""

    def interrupt(self, *before, press="once", **agent):
        """Press Ctrl-C in the search after `before`. Return the process."""
        item = question()
        turns = (*before, [{"press": press}])
        run, calls = self.start_tool({item["question"]: turns}, item, agent=agent)
        # The searches stop: the one with the Ctrl-C has no second try.
        self.assertEqual(sum(len(c["request"]["messages"]) == 1 for c in calls), len(turns))
        self.assertEqual(run.returncode, 130, run.stderr)
        self.assertIn("interrupted", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn("| Grep agent | incomplete | incomplete |", run.stdout)
        self.assert_incomplete()
        return run

    def test_ctrl_c_keeps_the_finished_passes_and_the_other_scores(self):
        paid = finds(HERBS, usage=ONE_DOLLAR)
        for press in ("once", "again and again"):
            with self.subTest(press):
                self.interrupt(paid, paid, press=press, passes=3)
                self.assertEqual({line[2] for line in self.details()}, {1, 2})
                self.assertEqual(len(self.details("keyword")), 2)
        item = question()
        saved = self.keep()
        self.run_tool({item["question"]: finds(HERBS)}, item, agent={"add_to": saved})
        self.assertEqual(self.label(), "Grep agent, 3 passes")
        self.assertAlmostEqual(self.cost(), 2)

    def test_ctrl_c_in_the_first_pass_keeps_the_other_scores(self):
        self.interrupt(passes=2)
        self.assertEqual(self.details(), [])
        self.assertEqual(len(self.details("keyword")), 2)

    def test_ctrl_c_in_added_passes_keeps_the_saved_and_the_finished_ones(self):
        self.run_tool({question()["question"]: finds(HERBS)}, question())
        saved = self.keep()
        before = checksums(self.base / "first")
        self.interrupt(finds(HERBS), passes=2, add_to=saved)
        self.assertEqual({line[2] for line in self.details()}, {1, 2})
        self.assertEqual(checksums(self.base / "first"), before)

    def test_an_interrupted_run_that_cannot_be_saved_still_ends_as_interrupted(self):
        self.output.mkdir()
        item = question()
        # The output folder turns into a file while the search runs.
        with mock.patch.object(shutil, "rmtree"):
            turns = [{"press": "once", "break": str(self.output)}]
            run, _ = self.start_tool({item["question"]: turns}, item)
        self.assertEqual(run.returncode, 130, run.stderr)
        self.assertIn("incomplete", run.stdout)
        self.assertIn("could not save", run.stderr)


class AddedPassesTest(PassesTest):
    """Choice C4: later passes join the saved run, when the test is the same."""

    def test_finished_passes_of_an_incomplete_run_are_kept(self):
        item = question()
        refused = answers(stop_reason="refusal", usage=ONE_DOLLAR)
        turns = (finds(HERBS), finds(HERBS), refused)
        self.run_tool({item["question"]: turns}, item, agent={"passes": 3})
        self.assert_incomplete()
        self.assertEqual({line[2] for line in self.details()}, {1, 2})
        saved = self.keep()
        self.run_tool({item["question"]: finds(HERBS)}, item, agent={"add_to": saved})
        self.assertEqual(self.label(), "Grep agent, 3 passes")
        self.assertEqual({line[2] for line in self.details()}, {1, 2, 3})
        # The 2 failed tries of the third pass were paid too.
        self.assertAlmostEqual(self.cost(), 2)

    def save_1_pass(self, turns=None, item=None):
        """Save a run of 1 pass. Return the value of `add_to` for it."""
        item = item or question()
        self.run_tool({item["question"]: turns or finds(HERBS)}, item)
        return self.keep()

    def test_2_passes_added_to_1_give_the_same_score_as_3_passes(self):
        self.run_tool(plan(False), *ten())
        self.assertEqual(self.row()["As asked"], "6 of 10 (60%)")
        saved = self.keep()
        before = checksums(self.base / "first")
        _, calls = self.run_tool(
            plan(True, False), *ten(), agent={"passes": 2, "add_to": saved}
        )
        # Only the new passes are paid: 11 searches each.
        searches = [call for call in calls if len(call["request"]["messages"]) == 1]
        self.assertEqual(len(searches), 22)
        self.assert_ten()
        self.assertEqual(checksums(self.base / "first"), before)

    def test_1_pass_can_be_added_again_and_again(self):
        item = question()
        saved = self.save_1_pass()
        self.run_tool({item["question"]: answers()}, item, agent={"add_to": saved})
        self.assertEqual(self.label(), "Grep agent, 2 passes")
        saved = self.keep("second")
        self.run_tool({item["question"]: finds(HERBS)}, item, agent={"add_to": saved})
        self.assertEqual(self.label(), "Grep agent, 3 passes")
        self.assertEqual(self.row()["As asked"], "0.7 of 1 (67%)")
        self.assertEqual(self.row()[RANGES[0]], "0-1")
        self.assertCountEqual(
            [line[2:] for line in self.details() if line[1] == AS_ASKED],
            [(1, True), (2, False), (3, True)],
        )

    def test_the_cost_is_for_the_saved_and_the_new_passes(self):
        item = question()
        saved = self.save_1_pass(answers(usage=ONE_DOLLAR))
        self.run_tool(
            {item["question"]: answers(usage=ONE_DOLLAR)},
            item,
            agent={"passes": 2, "add_to": saved},
        )
        self.assertAlmostEqual(self.cost(), 3)

    def test_added_passes_need_a_new_yes_for_only_the_new_searches(self):
        saved = self.save_1_pass()
        before = checksums(self.base / "first")
        run, calls = self.run_tool(
            {}, question(), agent={"passes": 2, "add_to": saved}, answer="no\n"
        )
        self.assertEqual(calls, [])
        self.assertRegex(run.stderr, r"\b2 searches\b")
        self.assertEqual(checksums(self.base / "first"), before)

    def test_a_failure_in_an_added_pass_is_incomplete_and_keeps_the_saved_run(self):
        saved = self.save_1_pass()
        before = checksums(self.base / "first")
        item = question()
        self.run_tool(
            {item["question"]: answers(stop_reason="refusal")}, item, agent={"add_to": saved}
        )
        self.assert_incomplete()
        self.assertEqual(checksums(self.base / "first"), before)

    def test_an_added_pass_that_fails_after_a_finished_one_is_incomplete(self):
        saved = self.save_1_pass()
        item = question()
        turns = (finds(HERBS), answers(stop_reason="refusal"))
        self.run_tool({item["question"]: turns}, item, agent={"passes": 2, "add_to": saved})
        self.assert_incomplete()
        self.assertEqual({line[2] for line in self.details()}, {1, 2})

    def assert_refused(self, saved, *items, reason, agent=None, **more):
        run, calls = self.start_tool(
            {}, *items or [question()], agent={**(agent or {}), "add_to": saved}, **more
        )
        self.assertNotEqual(run.returncode, 0)
        self.assertRegex(run.stderr, rf"(?i){reason}")
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(calls, [])
        # It stops before the question about the yes, and saves nothing.
        self.assertNotIn("Anthropic", run.stderr)
        self.assertFalse(self.output.exists())

    def test_changed_questions_are_refused(self):
        saved = self.save_1_pass()
        for name, items in (
            ("words", [question(question="Other words?")]),
            ("topic", [question(context="topic")]),
            ("expected", [question(heading="Roses")]),
            ("one more", [question(), question("new")]),
        ):
            with self.subTest(name):
                self.assert_refused(saved, *items, reason="questions")

    def test_changed_notes_are_refused(self):
        saved = self.save_1_pass()
        self.write_notes(self.notes, {"new.md": "# New\n\nNew text.\n"})
        self.assert_refused(saved, reason="notes")

    def test_another_model_or_effort_is_refused(self):
        saved = self.save_1_pass()
        prices = {"input": 4, "cache_write": 5, "cache_read": 0.2, "output": 20}
        self.assert_refused(
            saved, reason="model", agent={"model": "claude-opus-5-6"}, prices=prices
        )
        self.assert_refused(saved, reason="effort", agent={"effort": "high"})

    def test_a_changed_prompt_is_refused(self):
        saved = self.save_1_pass()
        # A later version of the tool, with other words in its prompt.
        tool = self.base / "tool"
        shutil.copytree(
            test_agent.ROOT / "braaaain",
            tool / "braaaain",
            ignore=shutil.ignore_patterns("__pycache__"),
        )
        code = tool / "braaaain" / "methods" / "agent.py"
        text = code.read_text(encoding="utf-8")
        changed = text.replace("Find where the user's notes", "Show where the user's notes")
        self.assertNotEqual(changed, text)
        code.write_text(changed, encoding="utf-8")
        with mock.patch.object(test_agent, "ROOT", tool):
            self.assert_refused(saved, reason="prompt")

    def change(self, saved, change):
        """Change each line of the saved run, as another version would have written it."""
        file = self.work / saved
        lines = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()]
        for line in lines:
            change(line)
        file.write_text("".join(json.dumps(line) + "\n" for line in lines), encoding="utf-8")

    def test_a_run_under_another_section_rule_is_refused(self):
        saved = self.save_1_pass()
        self.change(saved, lambda line: line["run"]["test"].update({"section rule": 1}))
        self.assert_refused(saved, reason="section rule")

    def test_a_run_without_places_is_refused(self):
        saved = self.save_1_pass()
        self.change(saved, lambda line: line.pop("places"))
        self.assert_refused(saved, reason="no places")

    def test_a_run_of_the_first_version_is_refused_for_its_rule(self):
        def first_version(line):
            del line["places"], line["run"]["test"]["section rule"]
            del line["run"]["test"]["notes folders"]

        saved = self.save_1_pass()
        self.change(saved, first_version)
        self.assert_refused(saved, reason="section rule")

    def test_notes_folders_in_another_order_are_refused(self):
        # The number of a folder in the saved places would name another folder.
        second = self.base / "more"
        self.write_notes(second, {"shed.md": "# Shed\n"})
        item = question()
        folders = [self.notes, second]
        self.run_tool({item["question"]: finds(HERBS)}, item, notes=folders)
        self.assert_refused(self.keep(), reason="notes folders", notes=folders[::-1])

    def test_added_passes_keep_the_places_of_each_pass(self):
        item = question()
        saved = self.save_1_pass()
        self.run_tool({item["question"]: finds("Text under Roses")}, item, agent={"add_to": saved})
        lines = [json.loads(line) for line in self.saved(".jsonl").splitlines()]
        found = {
            line["pass"]: [(place["note"], place["line"]) for place in line["places"]]
            for line in lines
            if line["method"] == "agent"
        }
        places = {
            number: [("garden.md", test_agent.line_of(text))]
            for number, text in ((1, HERBS), (2, "Text under Roses"))
        }
        self.assertEqual(found, places)

    def test_a_file_without_a_saved_agent_run_is_refused(self):
        self.assert_refused("../first/gone.jsonl", reason="add_to")
        self.run_tool({}, question(), methods=["keyword"])
        self.assert_refused(self.keep(), reason="add_to")


if __name__ == "__main__":
    unittest.main()

"""T6: the grep agent, with its yes, its cap and its read-only tools.

No test calls the API. `tests/fixtures/anthropic.py` stands in for the `anthropic`
package, and the tool runs without the installed packages (`python3 -S`), so a
real one is never imported. The stand-in needs these names:
- `methods = ["agent"]` in the settings chooses the method. An `[agent]` table can
  have `model`, `effort` and `cap_usd`, and `[agent.prices]` has `input`,
  `cache_write`, `cache_read` and `output`, in dollars per million tokens.
- The tool `grep` takes a `pattern` and gives lines like `<path>:<line>:<text>`.
- The tool `read` takes a `path`, as grep shows it, and gives the text of the note.
- The answer of the model is `{"places": [{"path": ..., "line": ...}]}`, best first.

Before the first call, the tool says "<n> searches", the estimated cost, and that
note text goes to Anthropic. Then it reads the answer from stdin.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
STAND_IN = ROOT / "tests" / "fixtures" / "anthropic.py"

GARDEN = """\
# Garden

Text under Garden.

## Roses

Text under Roses.

## Herbs

Text under Herbs.
"""

NOTES = {
    "garden.md": GARDEN,
    "deep folder/Töpfe (2).md": "# Pots\n\nText under Pots.\n",
    **{f"other-{number}.md": f"# Other\n\nOther text {number}.\n" for number in range(6)},
}

HERBS, ROSES, POTS = "Text under Herbs", "Text under Roses", "Text under Pots"
FOUND, MISSED = "1 of 1 (100%)", "0 of 1 (0%)"
SECRET = "quokkasecret"
KEY = "made-up-key-of-the-test"

# $1 at $2.50 per million tokens.
ONE_DOLLAR = {"cache_creation_input_tokens": 400_000}


def question(name="good", note="garden", heading="Herbs", **changes):
    item = {
        "id": name,
        "question": f"Words of {name}?",
        "context": "",
        "in_notes": True,
        "expected": [{"note": note, "heading": heading}],
        "answer_checked": True,
        "approved": True,
    }
    item.update(changes)
    return item


def line_of(text):
    """The line number of the line with this text, in the one note that has it."""
    found = [
        number
        for note in NOTES.values()
        for number, line in enumerate(note.splitlines(), 1)
        if text in line
    ]
    assert len(found) == 1, text
    return found[0]


def grep(*texts):
    return {"tools": [["grep", {"pattern": text}] for text in texts]}


def finds(*texts, **more):
    """A search that greps each text and answers with their places, in this order."""
    places = [[{"of": text}, line_of(text)] for text in texts]
    return [grep(*texts), {"places": places, **more}]


def answers(**more):
    """A search of 1 call: it answers at once, and finds nothing."""
    return [{"places": [], **more}]


def checksums(folder):
    return {
        str(file): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in folder.rglob("*")
        if file.is_file()
    }


def results_in(call):
    """The tool results in the last message of a call, as (is it an error, text)."""
    found = []
    for block in call["request"]["messages"][-1]["content"]:
        if block["type"] == "tool_result":
            content = block.get("content") or ""
            if not isinstance(content, str):
                content = "\n".join(part["text"] for part in content)
            found.append((bool(block.get("is_error")), content))
    return found


def toml(dumps):
    def write(value, **options):
        text = dumps(value, **options)
        return {"NaN": "nan", "Infinity": "inf"}.get(text, text)

    return write


class AgentTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.work = self.base / "work"
        self.notes = self.work / "notes"
        self.write_notes(self.notes, NOTES)
        self.output = self.base / "out"
        self.model = self.base / "model"
        self.packages = self.base / "packages"
        for path in (self.model, self.packages):
            path.mkdir()
        shutil.copy(STAND_IN, self.packages)

    def write_notes(self, folder, notes):
        for name, text in notes.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def start_tool(
        self, plan, *questions, agent=None, prices=None, notes=None,
        methods=("keyword", "agent"), answer="yes\n",
    ):
        """Run the tool. `plan` maps the text of a search to 1 attempt, a list of
        turns, or to a tuple of attempts.

        Return (the finished process, the calls of the model).
        """
        (self.work / "questions.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
        )
        folders = [str(folder) for folder in notes or [self.notes]]
        # A JSON string, number or list of strings is also valid TOML.
        lines = [
            f"notes = {json.dumps(folders)}",
            'questions = "questions.jsonl"',
            'output = "../out"',
            f"methods = {json.dumps(list(methods))}",
        ]
        for name, values in (("agent", agent), ("agent.prices", prices)):
            if values:
                lines.append(f"[{name}]")
                lines += [f"{key} = {json.dumps(value)}" for key, value in values.items()]
        settings = self.work / "settings.toml"
        settings.write_text("\n".join(lines) + "\n", encoding="utf-8")
        attempts = {
            text: list(turns) if isinstance(turns, tuple) else [turns]
            for text, turns in plan.items()
        }
        (self.model / "plan.json").write_text(json.dumps(attempts), encoding="utf-8")
        log = self.model / "log.jsonl"
        log.write_text("", encoding="utf-8")
        shutil.rmtree(self.output, ignore_errors=True)
        before = checksums(self.work)
        run = subprocess.run(
            [sys.executable, "-S", "-m", "braaaain", str(settings)],
            cwd=ROOT,
            env={
                "HOME": str(self.base),
                "PATH": "",
                "PYTHONPATH": os.pathsep.join([str(ROOT), str(self.packages)]),
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUTF8": "1",
                "STAND_IN_MODEL": str(self.model),
                "ANTHROPIC_API_KEY": KEY,
            },
            input=answer,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(checksums(self.work), before, "the notes or questions changed")
        calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        for call in calls:
            self.assertEqual(call["problems"], [])
        return run, calls

    def run_tool(self, plan, *questions, **more):
        """Like `start_tool`, for a run that ends well."""
        run, calls = self.start_tool(plan, *questions, **more)
        self.assertEqual(run.returncode, 0, run.stderr)
        return run, calls

    def saved(self, suffix):
        """The text of the one saved file of this kind."""
        files = list(self.output.glob(f"*{suffix}"))
        self.assertEqual(len(files), 1, f"not 1 saved {suffix} file")
        return files[0].read_text(encoding="utf-8")

    def row(self, method="Grep agent"):
        """Map each column of the saved table to its cell in the row of the method."""
        rows = [
            [cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in self.saved(".md").splitlines()
            if line.startswith("|")
        ]
        found = [row for row in rows if row[0].split(",")[0] == method]
        self.assertEqual(len(found), 1, rows)
        return dict(zip(rows[0], found[0]))

    def agent_model(self):
        """The agent model in the footer."""
        found = re.findall(r"^\W*agent model: *(.*)$", self.saved(".md"), re.MULTILINE)
        self.assertEqual(len(found), 1)
        return found[0].strip()

    def cost(self):
        return float(self.row()["Cost"].removeprefix("$"))

    def assert_score(self, score, turns, item=None, **more):
        """Score 1 question. Return the calls of the model."""
        item = item or question()
        _, calls = self.run_tool({item["question"]: turns}, item, **more)
        self.assertEqual(self.row()["As asked"], score)
        return calls

    def assert_incomplete(self):
        row = self.row()
        self.assertEqual((row["As asked"], row["With topic"]), ("incomplete", "incomplete"))
        self.assertRegex(self.row("Keyword")["As asked"], r"^\d+ of \d+ ")

    def assert_not_run(self):
        self.assertEqual(list(self.row().values())[1:], ["not run"] * 2 + ["-"] * 4)
        self.assertEqual(self.agent_model(), "not run")
        self.assertRegex(self.row("Keyword")["As asked"], r"^\d+ of \d+ ")


class ResultsTest(AgentTest):
    """AC5: the answer of the agent gives a note and a heading."""

    def test_a_place_counts_for_the_section_of_its_line(self):
        self.assert_score(FOUND, finds(HERBS))
        self.assert_score(MISSED, finds(ROSES))
        self.assert_score(MISSED, finds("Other text 1"))

    def test_a_title_can_be_right(self):
        title = question(heading="Garden")
        self.assert_score(FOUND, finds("Text under Garden"), title)
        self.assert_score(MISSED, finds(HERBS), title)

    def test_no_place_is_a_miss_and_not_a_failure(self):
        calls = self.assert_score(MISSED, answers())
        self.assertEqual(len(calls), 1)

    def test_a_note_with_special_characters_in_its_path_is_found(self):
        item = question(note="deep folder/Töpfe (2)", heading="Pots")
        self.assert_score(FOUND, finds(POTS), item)

    def test_a_notes_folder_behind_a_link_is_found(self):
        link = self.base / "link"
        link.symlink_to(self.notes, target_is_directory=True)
        self.assert_score(FOUND, finds(HERBS), notes=[link])

    def test_the_order_of_the_answer_gives_the_places(self):
        others = [f"Other text {number}" for number in range(5)]
        self.assert_score(FOUND, finds(*others[:4], HERBS))
        self.assert_score(MISSED, finds(*others, HERBS))

    def test_a_repeated_section_does_not_take_a_place(self):
        self.assert_score(FOUND, finds(*[ROSES] * 5, HERBS))

    def test_a_folder_with_dots_in_its_path_is_shown_once(self):
        more = self.base / "more"
        self.write_notes(more, {"shed.md": "# Shed\n\nText under Shed.\n"})
        turns = [grep("Text under Shed"), {"places": []}]
        folders = [self.notes, self.notes / ".." / ".." / "more"]
        calls = self.assert_score(MISSED, turns, notes=folders)
        [(_, lines)] = results_in(calls[1])
        self.assertEqual(lines, "2/shed.md:3:Text under Shed.")

    def test_a_place_that_does_not_exist_keeps_its_place_and_is_wrong(self):
        right = [{"of": HERBS}, line_of(HERBS)]
        wrong = [["gone.md", 1], [{"of": HERBS}, 999], [{"of": HERBS}, 0], ["", 1], ["..", 1]]
        self.assert_score(FOUND, [grep(HERBS), {"places": [*wrong[:4], right]}])
        self.assert_score(MISSED, [grep(HERBS), {"places": [*wrong, right]}])

    def test_notes_with_the_same_name_in_2_folders_are_kept_apart(self):
        second = self.base / "more" / "notes"
        self.write_notes(second, {"garden.md": "# Shed\n\nText under Shed.\n"})
        turns = [
            grep(HERBS, "Text under Shed"),
            {
                "tools": [
                    ["read", {"path": {"of": HERBS}}],
                    ["read", {"path": {"of": "Text under Shed"}}],
                ]
            },
            {"places": []},
        ]
        calls = self.assert_score(
            MISSED, turns, question(note="other-1", heading="Other"), notes=[self.notes, second]
        )
        (first_error, first), (second_error, other) = results_in(calls[2])
        self.assertFalse(first_error or second_error)
        self.assertIn(HERBS, first)
        self.assertNotIn("Text under Shed", first)
        self.assertIn("Text under Shed", other)
        self.assertNotIn(HERBS, other)


class SentTest(AgentTest):
    """AC7 for the agent, and the first half of AC10."""

    def test_the_agent_gets_the_same_text_as_the_other_methods(self):
        words = "wich  POTS do i put teh café-herbs in??"
        item = question(question=words, context="Balcony, südseite")
        both = words + " Balcony, südseite"
        _, calls = self.run_tool({words: answers(), both: answers()}, item)
        self.assertCountEqual([call["text"] for call in calls], [words, both])
        for call in calls:
            if call["text"] == words:
                self.assertNotIn("südseite", json.dumps(call, ensure_ascii=False))

    def test_with_no_topic_one_search_counts_for_both_versions(self):
        calls = self.assert_score(FOUND, finds(HERBS))
        self.assertEqual(len(calls), 2)
        self.assertEqual(self.row()["With topic"], FOUND)

    def test_the_agent_gets_only_the_question(self):
        self.write_notes(self.notes, {"zebrafile.md": "# Quokkahead\n\nThe text.\n"})
        item = question(
            "lemurid-1", "zebrafile", "Quokkahead", question="Words of one?", context="narwhaltopic"
        )
        other = question("lemurid-2", question="Where is the wombat?")
        plan = {item["question"]: answers(), other["question"]: answers()}
        _, calls = self.run_tool(plan, item, other)
        self.assertEqual(len(calls), 3)
        for call in calls:
            sent = json.dumps(call["request"], ensure_ascii=False).lower()
            for private in ("zebrafile", "quokkahead", "lemurid", "garden", "answer_checked"):
                with self.subTest(private):
                    self.assertNotIn(private, sent)
            if "words of one" in sent:
                self.assertNotIn("wombat", sent)

    def test_the_model_and_the_effort_are_settings(self):
        prices = {"input": 4, "cache_write": 5, "cache_read": 0.2, "output": 20}
        for agent, model, effort in (
            (None, "claude-sonnet-5-6", "medium"),
            ({"model": "claude-opus-5-6", "effort": "high"}, "claude-opus-5-6", "high"),
        ):
            with self.subTest(model):
                calls = self.assert_score(
                    FOUND, finds(HERBS), agent=agent, prices=prices if agent else None
                )
                for call in calls:
                    self.assertEqual(call["request"]["model"], model)
                    self.assertEqual(call["request"]["output_config"]["effort"], effort)
                self.assertEqual(self.agent_model(), model)

    def test_a_search_has_at_most_20_calls_and_the_last_one_has_to_answer(self):
        calls = self.assert_score(FOUND, [grep(HERBS)] * 30 + finds(HERBS)[1:])
        self.assertEqual(len(calls), 20)
        choices = [call["request"].get("tool_choice", {}).get("type") for call in calls]
        self.assertEqual(choices[-1], "none")
        self.assertNotIn("none", choices[:-1])


class ToolsTest(AgentTest):
    """The second half of AC10: a write, and a read outside the notes, both fail."""

    def use(self, *tools):
        """Let the agent grep HERBS and then use the tools. Return their results."""
        turns = [grep(HERBS), {"tools": list(tools)}, *finds(HERBS)[1:]]
        # The search goes on after a tool that fails.
        calls = self.assert_score(FOUND, turns)
        self.assertEqual(len(calls), 3)
        return results_in(calls[2])

    def test_the_agent_can_grep_and_read_and_nothing_else(self):
        calls = self.assert_score(FOUND, finds(HERBS))
        for call in calls:
            tools = [tool["name"] for tool in call["request"]["tools"]]
            self.assertCountEqual(tools, ["grep", "read"])

    def test_grep_gives_each_line_and_read_gives_the_text(self):
        (grep_error, lines), (read_error, text) = self.use(
            ["grep", {"pattern": "Text under"}], ["read", {"path": {"of": HERBS}}]
        )
        self.assertFalse(grep_error or read_error)
        self.assertEqual(len(re.findall(r"^.+:\d+:.*Text under", lines, re.MULTILINE)), 4)
        self.assertRegex(lines, rf"garden\.md:{line_of(HERBS)}:.*{HERBS}")
        for line in GARDEN.splitlines():
            self.assertIn(line, text)

    def test_a_write_fails(self):
        new = str(self.notes / "new.md")
        # `start_tool` checks that no file in the notes changed.
        results = self.use(
            ["write", {"path": {"of": HERBS}, "content": "changed"}],
            ["write", {"path": new, "content": "changed"}],
            ["bash", {"command": f"touch '{new}'"}],
        )
        self.assertEqual([error for error, _ in results], [True] * 3)

    def test_a_read_outside_the_notes_fails(self):
        for folder in (self.work, self.work / "notes-private"):
            self.write_notes(folder, {"secret.md": f"# Secret\n\n{SECRET}\n"})
        secret = self.work / "secret.md"
        for path in (
            str(secret),
            str(self.work / "notes-private" / "secret.md"),
            str(self.notes / ".." / "secret.md"),
            "../secret.md",
            {"of": HERBS, "swap": "../secret.md"},
            {"of": HERBS, "swap": "../notes-private/secret.md"},
            {"of": HERBS, "swap": "deep folder/../../secret.md"},
            str(self.work / "questions.jsonl"),
            {"of": HERBS, "swap": "../questions.jsonl"},
        ):
            with self.subTest(path):
                [(error, text)] = self.use(["read", {"path": path}])
                self.assertTrue(error)
                self.assertNotIn(SECRET, text)
                self.assertNotIn("answer_checked", text)

    def test_a_link_that_leads_outside_fails(self):
        outside = self.base / "outside"
        self.write_notes(outside, {"secret.md": f"# Secret\n\n{SECRET}\n"})
        (self.notes / "link.md").symlink_to(outside / "secret.md")
        (self.notes / "linked").symlink_to(outside, target_is_directory=True)
        for name in ("link.md", "linked/secret.md"):
            with self.subTest(name):
                [(error, text)] = self.use(["read", {"path": {"of": HERBS, "swap": name}}])
                self.assertTrue(error)
                self.assertNotIn(SECRET, text)
        [(_, text)] = self.use(["grep", {"pattern": "secret"}])
        self.assertNotIn(SECRET, text)

    def test_a_tool_that_fails_does_not_stop_the_search(self):
        results = self.use(
            ["grep", {"pattern": "(["}],
            ["read", {"path": "gone.md"}],
            ["read", {"path": ""}],
            ["read", {"path": {"of": HERBS, "swap": ""}}],
            ["read", {"path": "a\0b"}],
            ["read", {}],
        )
        self.assertEqual([error for error, _ in results], [True] * 6)


class YesTest(AgentTest):
    """AC12"""

    def test_without_a_yes_there_are_0_calls_and_keyword_has_a_score(self):
        for answer in ("no\n", "\n", "", "n\n", "not yes\n"):
            with self.subTest(answer):
                _, calls = self.run_tool({}, question(), answer=answer)
                self.assertEqual(calls, [])
                self.assert_not_run()

    def test_the_searches_the_cost_and_the_provider_are_shown_first(self):
        run, calls = self.run_tool(
            {},
            question("one", context="topic"),
            question("two"),
            question("refused", approved=False),
            question("none", in_notes=False, expected=[]),
            answer="no\n",
        )
        self.assertEqual(calls, [])
        shown = run.stdout + run.stderr
        self.assertRegex(shown, r"\b3 searches\b")
        amounts = [float(amount) for amount in re.findall(r"\$(\d+(?:\.\d+)?)", shown)]
        self.assertTrue(any(amount > 0 for amount in amounts), shown)
        self.assertRegex(shown, r"(?i)note")
        self.assertIn("Anthropic", shown)

    def test_the_agent_does_not_start_when_the_settings_do_not_choose_it(self):
        run, calls = self.run_tool({}, question(), methods=["keyword"])
        self.assertEqual(calls, [])
        self.assertNotIn("Anthropic", run.stdout + run.stderr)
        self.assert_not_run()

    def test_without_the_package_the_agent_is_not_run_and_keyword_has_a_score(self):
        (self.packages / STAND_IN.name).unlink()
        self.run_tool({}, question())
        self.assert_not_run()

    def test_a_model_without_prices_stops_before_the_run(self):
        run, calls = self.start_tool({}, question(), agent={"model": "claude-opus-5-6"})
        self.assertNotEqual(run.returncode, 0)
        self.assertRegex(run.stderr, r"(?i)price")
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(calls, [])


class CapTest(AgentTest):
    """AC13"""

    def ask(self, count, turns, **more):
        """Ask `count` questions with the same plan. Return the calls."""
        items = [question(f"number-{number}") for number in range(count)]
        _, calls = self.run_tool({item["question"]: turns for item in items}, *items, **more)
        return calls

    def test_at_1_dollar_per_search_a_cap_of_3_stops_after_3_searches(self):
        calls = self.ask(5, answers(usage=ONE_DOLLAR), agent={"cap_usd": 3})
        self.assertEqual(len(calls), 3)
        self.assert_incomplete()

    def test_the_cap_is_25_dollars_when_it_is_not_set(self):
        calls = self.ask(27, answers(usage=ONE_DOLLAR))
        self.assertEqual(len(calls), 25)
        self.assert_incomplete()

    def test_a_run_that_stays_under_the_cap_has_a_score(self):
        calls = self.ask(3, answers(usage=ONE_DOLLAR), agent={"cap_usd": 4})
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.row()["As asked"], "0 of 3 (0%)")

    def test_a_call_that_could_pass_the_cap_is_not_made(self):
        self.assertEqual(self.ask(1, answers(), agent={"cap_usd": 0.0001}), [])
        self.assert_incomplete()

    def test_the_cost_stays_under_the_cap_when_each_call_costs_the_most(self):
        prices = {"input": 2, "cache_write": 2.5, "cache_read": 0.1, "output": 100}
        turns = [{**grep("Text under"), "usage": "most"}] * 20 + answers(usage="most")
        calls = self.ask(10, turns, agent={"cap_usd": 15}, prices=prices)
        self.assertTrue(calls)
        cost = sum(
            call["usage"]["cache_creation_input_tokens"] * 2.5
            + call["usage"]["output_tokens"] * 100
            for call in calls
        )
        self.assertLessEqual(cost / 1_000_000, 15)
        self.assert_incomplete()

    def test_a_call_without_a_response_counts_toward_the_cap(self):
        # 16,000 tokens of output at $100 per million: a call can cost $1.60 and more.
        prices = {"input": 2, "cache_write": 2.5, "cache_read": 0.1, "output": 100}
        for name in ("APIConnectionError", "APITimeoutError"):
            with self.subTest(name):
                calls = self.ask(1, [{"raise": name}], agent={"cap_usd": 3}, prices=prices)
                self.assertEqual(len(calls), 1)
                self.assert_incomplete()

    def test_the_cap_uses_the_highest_input_price(self):
        for highest in ("input", "cache_write", "cache_read"):
            with self.subTest(highest):
                # At $1000 per million, the request alone can cost more than $0.50.
                prices = {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}
                prices[highest] = 1000
                calls = self.ask(1, answers(), agent={"cap_usd": 0.5}, prices=prices)
                self.assertEqual(calls, [])
                self.assert_incomplete()

    def test_a_search_that_fails_twice_is_incomplete_and_not_a_miss(self):
        valid = finds(HERBS)
        for name, turns in (
            ("connection", [{"raise": "APIConnectionError"}]),
            ("rate limit", [{"raise": "RateLimitError"}]),
            ("refusal", answers(stop_reason="refusal")),
            ("max_tokens", answers(stop_reason="max_tokens")),
            ("schema", answers(stop_reason="schema_enforcement_failed")),
            ("another stop", answers(stop_reason="made_up_reason")),
            ("not JSON", [{"text": "It is under Herbs."}]),
            ("other JSON", [{"text": '{"answer": []}'}]),
        ):
            with self.subTest(name):
                first, second = question("first"), question("second")
                _, calls = self.run_tool(
                    {first["question"]: turns, second["question"]: valid}, first, second
                )
                # 1 try and 1 retry, and then no more paid calls.
                self.assertEqual([call["text"] for call in calls], [first["question"]] * 2)
                self.assert_incomplete()

    def test_a_search_that_fails_once_is_tried_again(self):
        for name, failed in (
            ("at the start", [{"raise": "APIConnectionError"}]),
            ("after a tool", [grep(HERBS), {"raise": "InternalServerError"}]),
            ("refusal", answers(stop_reason="refusal")),
        ):
            with self.subTest(name):
                self.assert_score(FOUND, (failed, finds(HERBS)))

    def test_the_retry_waits_when_the_api_is_busy(self):
        waits = self.model / "waits.jsonl"
        for name, failed, busy in (
            ("rate limit", [{"raise": "RateLimitError"}], True),
            ("overload", [{"raise": "InternalServerError"}], True),
            ("connection", [{"raise": "APIConnectionError"}], True),
            ("refusal", answers(stop_reason="refusal"), False),
        ):
            with self.subTest(name):
                waits.write_text("", encoding="utf-8")
                self.assert_score(FOUND, (failed, finds(HERBS)))
                waited = [json.loads(line) for line in waits.read_text().splitlines()]
                self.assertEqual(len(waited), 1 if busy else 0)
                self.assertTrue(all(seconds >= 30 for seconds in waited))

    def test_the_wait_is_not_in_the_time_per_search(self):
        self.assert_score(FOUND, ([{"raise": "RateLimitError"}], finds(HERBS)))
        self.assertLess(float(self.row()["Time per search"].removesuffix(" s")), 30)

    def test_a_pattern_that_breaks_or_hangs_grep_does_not_stop_the_run(self):
        self.write_notes(self.notes, {"long.md": "a" * 60 + "!\n"})
        for pattern in ("a{99999999999999999999}", "(" * 5000 + ")" * 5000, "(a+)+$"):
            with self.subTest(pattern[:30]):
                bad = {"tools": [["grep", {"pattern": pattern}]]}
                calls = self.assert_score(FOUND, [bad, *finds(HERBS)])
                self.assertTrue(results_in(calls[1])[0][0], "not an error for the model")

    def test_a_crash_of_the_agent_keeps_the_other_scores(self):
        run, _ = self.run_tool({question()["question"]: [{"raise": "KeyError"}]}, question())
        self.assert_incomplete()
        self.assertIn("KeyError", run.stderr)

    def test_a_cap_that_is_no_limit_stops_before_the_run(self):
        item = question()
        for cap in (float("nan"), float("inf"), 0, -1, "ten", True):
            with self.subTest(cap=cap):
                # JSON writes NaN and Infinity, TOML reads nan and inf.
                with mock.patch.object(json, "dumps", toml(json.dumps)):
                    run, calls = self.start_tool({}, item, agent={"cap_usd": cap})
                self.assertEqual((calls, run.stdout), ([], ""))
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("cap_usd", run.stderr)
                self.assertNotIn("Traceback", run.stderr)

    def test_a_call_has_room_for_thinking_and_the_answer(self):
        # The model's thinking counts too, and a cut-off answer is a failed search.
        for call in self.assert_score(FOUND, finds(HERBS)):
            self.assertGreaterEqual(call["request"]["max_tokens"], 16_000)

    def test_a_retry_counts_toward_the_cap(self):
        failed = answers(stop_reason="refusal", usage=ONE_DOLLAR)
        calls = self.ask(2, (failed, answers(usage=ONE_DOLLAR)), agent={"cap_usd": 2})
        self.assertEqual(len(calls), 2)
        self.assert_incomplete()


class TableTest(AgentTest):
    def test_the_row_when_the_agent_runs(self):
        first, second = question("first", context="topic"), question("second")
        self.run_tool({first["question"] + " topic": finds(HERBS)}, first, second)
        row = self.row()
        self.assertEqual(row["As asked"], "0 of 2 (0%)")
        self.assertEqual(row["With topic"], "1 of 2 (50%)")
        self.assertEqual(row["Lowest-highest, as asked"], "-")
        self.assertEqual(row["Lowest-highest, with topic"], "-")
        self.assertRegex(row["Time per search"], r"^\d+(\.\d+)? s$")
        self.assertRegex(row["Cost"], r"^\$\d+(\.\d+)?$")

    def test_the_cost_counts_each_kind_of_token_and_each_call(self):
        # $1 for each kind, at the prices of Sonnet 5.6.
        each = {
            "input_tokens": 500_000,
            "cache_creation_input_tokens": 400_000,
            "cache_read_input_tokens": 10_000_000,
            "output_tokens": 100_000,
        }
        for kind, tokens in each.items():
            with self.subTest(kind):
                self.assert_score(MISSED, answers(usage={kind: tokens}))
                self.assertAlmostEqual(self.cost(), 1)
        with self.subTest("2 calls"):
            self.assert_score(FOUND, [{**grep(HERBS), "usage": each}, *finds(HERBS, usage=each)[1:]])
            self.assertAlmostEqual(self.cost(), 8)
        with self.subTest("a failed try"):
            failed = answers(stop_reason="refusal", usage=ONE_DOLLAR)
            self.assert_score(FOUND, (failed, finds(HERBS, usage=ONE_DOLLAR)))
            self.assertAlmostEqual(self.cost(), 2)

    def test_the_prices_are_settings(self):
        prices = {"input": 4, "cache_write": 5, "cache_read": 0.2, "output": 20}
        self.assert_score(
            MISSED,
            answers(usage=ONE_DOLLAR),
            agent={"model": "claude-opus-5-6"},
            prices=prices,
        )
        self.assertAlmostEqual(self.cost(), 2)

    def test_the_details_file_has_the_results_of_the_agent(self):
        self.assert_score(FOUND, finds(HERBS))
        lines = [json.loads(line) for line in self.saved(".jsonl").splitlines()]
        self.assertCountEqual(
            [
                (line["id"], line["version"], line["pass"], line["found"])
                for line in lines
                if line["method"] == "agent"
            ],
            [("good", "as asked", 1, True), ("good", "with topic", 1, True)],
        )

    def test_the_places_of_the_agent_are_saved(self):
        # The full path of a real note is not a path that grep shows: it is wrong.
        full = str(self.notes / "garden.md")
        wrong = [["1/gone.md", 1], [full, line_of(HERBS)], ["", 1], [{"of": HERBS}, 999]]
        places = [*wrong, [{"of": ROSES}, line_of(ROSES)]]
        self.assert_score(MISSED, [grep(HERBS, ROSES), {"places": places}])
        for line in map(json.loads, self.saved(".jsonl").splitlines()):
            if line["method"] == "agent":
                self.assertEqual(
                    [(place["folder"], place["note"], place["line"]) for place in line["places"]],
                    [
                        (None, "1/gone.md", 1),
                        (None, full, line_of(HERBS)),
                        (None, "", 1),
                        (1, "garden.md", 999),
                        (1, "garden.md", line_of(ROSES)),
                    ],
                )

    def test_the_api_key_is_not_printed_sent_or_saved(self):
        run, calls = self.run_tool({question()["question"]: finds(HERBS)}, question())
        self.assertEqual(self.row()["As asked"], FOUND)
        for text in (run.stdout, run.stderr, json.dumps(calls)):
            self.assertNotIn(KEY, text)
        for file in self.output.iterdir():
            self.assertNotIn(KEY, file.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()

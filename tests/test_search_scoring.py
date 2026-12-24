"""T5: the scoring tool takes step 1 of the search as the method `search-1`.

`search-1` in `methods` gives a row with that name, under the same rules as the
other methods. It scores the search that a user runs: the same sections in the same
order as `python3 -m braaaain search` with the same settings file, whose `[search]`
table counts too. When it is not chosen, its row shows "not run".

The `keyword` method stays as it was before the search was made. Its places and its
table row on the samples were saved from commit 5f49fb6, in `fixtures/`.

The tool runs with no installed packages, and each network call raises an error.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests.test_score import COLUMNS, table
from tests.test_search import OFFLINE, ROOT, checksums

BEFORE = ROOT / "tests" / "fixtures" / "keyword-5f49fb6.json"


def question(name, text, note, heading, context=""):
    return {
        "id": name,
        "question": text,
        "context": context,
        "in_notes": True,
        "expected": [{"note": note, "heading": heading}],
        "answer_checked": True,
        "approved": True,
    }


class SearchScoringTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.home = self.base / "home"
        self.home.mkdir()
        self.samples = self.base / "samples"
        shutil.copytree(
            ROOT / "samples", self.samples, ignore=shutil.ignore_patterns("results")
        )
        self.notes = self.samples / "notes"
        self.output = self.samples / "results"
        self.settings = self.samples / "test-settings.toml"

    def write_settings(self, *methods, notes=("notes",), index="../index"):
        self.settings.write_text(
            f"notes = {json.dumps(notes)}\n"
            'questions = "questions.jsonl"\noutput = "results"\n'
            f"methods = {json.dumps(methods)}\n"
            f"[search]\nfolder = {json.dumps(index)}\n",
            encoding="utf-8",
        )

    def write_questions(self, *questions):
        (self.samples / "questions.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
        )

    def run_tool(self, *arguments):
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PYTHON", "XDG_"))
        }
        env.update(HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        return subprocess.run(
            # -S: no installed packages.
            [sys.executable, "-S", "-c", OFFLINE, *arguments],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )

    def score(self):
        """Run the scoring tool.

        Return (its output, the table rows by method, the details lines by method).
        """
        shutil.rmtree(self.output, ignore_errors=True)
        run = self.run_tool(str(self.settings))
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        header, _, *rows = table(run.stdout)
        self.assertEqual(header, COLUMNS)
        names = [row[0] for row in rows]
        self.assertEqual(len(set(names)), len(names), names)
        [file] = self.output.glob("*.jsonl")
        details = {}
        for text in file.read_text(encoding="utf-8").splitlines():
            line = json.loads(text)
            details.setdefault(line["method"], []).append(line)
        return run.stdout, {row[0]: dict(zip(header, row)) for row in rows}, details

    def command_places(self, text, folders):
        """What the search command finds, as the places of a details line."""
        run = self.run_tool("search", str(self.settings), text, "--json")
        self.assertEqual(run.returncode, 0, run.stderr)
        return [
            {
                "folder": folders.index(result["folder"]) + 1,
                "note": result["path"],
                "line": result["line"],
            }
            for result in json.loads(run.stdout)
        ]


class RowTest(SearchScoringTest):
    """AC12, for step 1."""

    def test_one_run_on_the_samples_scores_keyword_and_step_1(self):
        self.write_settings("keyword", "search-1")
        before = checksums(self.notes)
        _, rows, details = self.score()
        self.assertIn("search-1", rows)
        self.assertEqual(set(details), {"keyword", "search-1"})
        for name in ("Keyword", "search-1"):
            with self.subTest(name):
                for column in ("As asked", "With topic"):
                    self.assertRegex(rows[name][column], r"^[1-5] of 5 \(\d+%\)$")
                self.assertRegex(rows[name]["Time per search"], r"^\d+\.\d s$")
                self.assertEqual(rows[name]["Cost"], "$0")
        # The same questions and the same test, so the 2 rows can be compared.
        for one, other in zip(details["keyword"], details["search-1"], strict=True):
            for field in ("id", "version", "pass"):
                self.assertEqual(one[field], other[field])
            self.assertEqual(one["run"]["test"], other["run"]["test"])
        self.assertEqual(checksums(self.notes), before)

    def test_step_1_can_be_the_only_method(self):
        self.write_settings("search-1")
        _, rows, details = self.score()
        self.assertRegex(rows["search-1"]["As asked"], r"^[1-5] of 5 ")
        self.assertEqual(rows["Keyword"]["As asked"], "not run")
        self.assertEqual(set(details), {"search-1"})

    def test_step_1_shows_not_run_when_it_is_not_chosen(self):
        self.write_settings("keyword")
        _, rows, details = self.score()
        self.assertIn("search-1", rows)
        cells = list(rows["search-1"].values())[1:]
        self.assertEqual(cells, ["not run"] * 2 + ["-"] * 4)
        self.assertEqual(set(details), {"keyword"})

    def test_step_1_scores_its_own_results_and_not_those_of_keyword(self):
        # Only step 1 knows that the title belongs to each section of the note.
        (self.notes / "facts.md").write_text(
            "---\ntitle: Quokka\n---\n\n# Animals\n\n## Food\n\nIt eats leaves.\n",
            encoding="utf-8",
        )
        self.write_questions(
            question("title", "quokka", "facts", "Food"),
            question("topic", "zzqxv", "facts", "Food", context="quokka"),
        )
        self.write_settings("keyword", "search-1")
        _, rows, _ = self.score()
        self.assertEqual(rows["Keyword"]["With topic"], "0 of 2 (0%)")
        self.assertEqual(rows["search-1"]["As asked"], "1 of 2 (50%)")
        self.assertEqual(rows["search-1"]["With topic"], "2 of 2 (100%)")


class SameSearchTest(SearchScoringTest):
    def test_the_places_are_the_results_of_the_search_command(self):
        more = self.samples / "more"
        (more / "deep").mkdir(parents=True)
        (more / "deep" / "herbs.md").write_text(
            "Basil on a sill.\n\n# Herbs\n\nFeed the basil.\n\n## Water\n\nA little.\n",
            encoding="utf-8",
        )
        self.write_settings("search-1", notes=("notes", "more"))
        _, _, details = self.score()
        self.assertIn("search-1", details)
        texts = {}
        file = self.samples / "questions.jsonl"
        for item in map(json.loads, file.read_text(encoding="utf-8").splitlines()):
            asked, topic = item["question"], item["context"]
            texts[item["id"], "as asked"] = asked
            texts[item["id"], "with topic"] = f"{asked} {topic}" if topic else asked
        folders = set()
        for line in details["search-1"]:
            with self.subTest(line["id"], version=line["version"]):
                found = self.command_places(
                    texts[line["id"], line["version"]], [str(self.notes), str(more)]
                )
                self.assertTrue(found)
                # Only the first 5 sections count in a score.
                self.assertEqual(line["places"][:5], found)
                folders.update(place["folder"] for place in found)
        self.assertEqual(folders, {1, 2})

    def test_a_skipped_folder_is_not_in_the_score_of_step_1(self):
        (self.notes / "old").mkdir()
        (self.notes / "old" / "basil.md").write_text("Water the basil.\n", encoding="utf-8")
        for skip, found in (([], True), (["notes/old"], False)):
            with self.subTest(skip=skip):
                self.write_settings("keyword", "search-1")
                with self.settings.open("a", encoding="utf-8") as file:
                    file.write(f"skip = {json.dumps(skip)}\n")
                _, _, details = self.score()
                notes = {p["note"] for line in details["search-1"] for p in line["places"]}
                self.assertEqual("old/basil.md" in notes, found)

    def test_an_unsafe_index_folder_stops_before_any_search(self):
        self.write_settings("keyword", "search-1", index="notes/index")
        before = checksums(self.base)
        run = self.run_tool(str(self.settings))
        self.assertNotEqual(run.returncode, 0, "the run did not stop")
        self.assertEqual(run.stdout, "")
        self.assertIn("index folder", run.stderr)
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(checksums(self.base), before)
        self.assertFalse((self.notes / "index").exists())


class KeywordTest(SearchScoringTest):
    """AC14"""

    def test_keyword_gives_the_same_as_before_the_search_was_made(self):
        saved = json.loads(BEFORE.read_text(encoding="utf-8"))
        for methods in (["keyword"], ["keyword", "search-1"]):
            with self.subTest(methods):
                self.write_settings(*methods)
                output, rows, details = self.score()
                row = dict(rows["Keyword"])
                del row["Time per search"]
                self.assertEqual(row, saved["row"])
                self.assertIn(f"- section rule: {saved['section rule']}\n", output)
                fields = ("id", "version", "found", "places")
                self.assertEqual(
                    [{field: line[field] for field in fields} for line in details["keyword"]],
                    saved["details"],
                )


if __name__ == "__main__":
    unittest.main()

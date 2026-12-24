"""T5: the qmd method, on a current index of its own, with a stand-in `qmd` command.

`tests/fixtures/qmd.py` is the stand-in. Each test puts it on a PATH of its own,
with a home folder of its own, so no test can start a real qmd or touch its index.
The settings choose the method with `methods = ["keyword", "qmd"]`.
"""

import hashlib
import json
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STAND_IN = ROOT / "tests" / "fixtures" / "qmd.py"

GARDEN = """\
# Garden

Text under Garden.

## Roses

Text under Roses.

## Herbs

Text under Herbs.
"""

SPECIAL = "deep folder/Kräuter & Töpfe (2).md"

NOTES = {
    "garden.md": GARDEN,
    SPECIAL: "# Pots\n\nText under Pots.\n",
    **{f"other-{number}.md": "# Other\n\nOther text.\n" for number in range(5)},
}

HERBS_LINE = GARDEN.splitlines().index("Text under Herbs.") + 1
ROSES_LINE = GARDEN.splitlines().index("Text under Roses.") + 1
FOUND, MISSED = "1 of 1 (100%)", "0 of 1 (0%)"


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


def checksums(folder):
    return {
        str(file): hashlib.sha256(file.read_bytes()).hexdigest()
        for file in folder.rglob("*")
        if file.is_file()
    }


class QmdTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.notes = self.base / "work" / "notes"
        self.write_notes(self.notes, NOTES)
        self.home = self.base / "home"
        self.bin = self.base / "bin"
        self.stand_in = self.base / "stand-in"
        for path in (self.home, self.bin, self.stand_in):
            path.mkdir()
        command = shlex.join([sys.executable, "-E", "-S", str(STAND_IN), str(self.stand_in)])
        qmd = self.bin / "qmd"
        qmd.write_text(f'#!/bin/sh\nexec {command} "$@"\n', encoding="utf-8")
        qmd.chmod(0o755)

    def write_notes(self, folder, notes):
        for name, text in notes.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")

    def run_tool(
        self, results, *questions, notes=None, methods=("keyword", "qmd"), cwd=ROOT, code=0,
        **environment,
    ):
        """Run the tool. `results` maps a searched text to what qmd finds for it:
        a list of (note in the notes folder, or a full path; line).

        Return (stdout, the calls of qmd in this run).
        """
        work = self.base / "work"
        (work / "questions.jsonl").write_text(
            "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
        )
        settings = work / "settings.toml"
        folders = [str(folder) for folder in notes or [self.notes]]
        # A JSON string or list of strings is also valid TOML.
        settings.write_text(
            f"notes = {json.dumps(folders)}\n"
            'questions = "questions.jsonl"\n'
            'output = "../out"\n'
            f"methods = {json.dumps(list(methods))}\n",
            encoding="utf-8",
        )
        answers = {
            text: [(str(self.notes / note), line) for note, line in found]
            for text, found in results.items()
        }
        (self.stand_in / "answers.json").write_text(json.dumps(answers), encoding="utf-8")
        log = self.stand_in / "log.jsonl"
        log.write_text("", encoding="utf-8")
        env = {
            "HOME": str(self.home),
            "PATH": str(self.bin),
            "PYTHONPATH": str(ROOT),
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONUTF8": "1",
            **{key: str(value) for key, value in environment.items()},
        }
        run = subprocess.run(
            [sys.executable, "-m", "braaaain", str(settings)],
            cwd=cwd,
            env=env,
            capture_output=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertEqual(run.returncode, code, run.stderr)
        calls = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
        return run.stdout, calls

    def row(self, stdout, method="qmd"):
        """Map each column of the table to its cell in the row of the method."""
        rows = [
            [cell.strip() for cell in line.strip().strip("|").split("|")]
            for line in stdout.splitlines()
            if line.startswith("|")
        ]
        found = [row for row in rows if row[0] == method]
        self.assertEqual(len(found), 1, stdout)
        return dict(zip(rows[0], found[0]))

    def version(self, stdout):
        found = re.findall(r"^\W*qmd version: *(.*)$", stdout, re.MULTILINE)
        self.assertEqual(len(found), 1, stdout)
        return found[0].strip()

    def assert_score(self, score, results, item, **more):
        stdout, calls = self.run_tool({item["question"]: results}, item, **more)
        self.assertEqual(self.row(stdout)["As asked"], score)
        return calls


class ResultsTest(QmdTest):
    """AC5: the output of qmd gives a note and a heading."""

    def test_a_result_counts_for_the_section_of_its_line(self):
        self.assert_score(FOUND, [("garden.md", HERBS_LINE)], question())
        self.assert_score(MISSED, [("garden.md", ROSES_LINE)], question())
        self.assert_score(MISSED, [("other-1.md", 3)], question())
        self.assert_score(MISSED, [], question())

    def test_a_title_can_be_right(self):
        title = question(heading="Garden")
        self.assert_score(FOUND, [("garden.md", 1)], title)
        self.assert_score(MISSED, [("garden.md", HERBS_LINE)], title)

    def test_a_note_with_special_characters_in_its_path_is_found(self):
        item = question(note=SPECIAL, heading="Pots")
        self.assert_score(FOUND, [(SPECIAL, 3)], item)

    def test_a_notes_folder_behind_a_link_is_found(self):
        # qmd gives real paths, and the settings name the link.
        link = self.base / "link"
        link.symlink_to(self.notes, target_is_directory=True)
        self.assert_score(FOUND, [("garden.md", HERBS_LINE)], question(), notes=[link])

    def test_the_folder_where_the_tool_runs_does_not_matter(self):
        # qmd shows a note under its current folder as ./<path>.
        for folder in (self.notes, self.notes.parent):
            with self.subTest(folder.name):
                self.assert_score(FOUND, [("garden.md", HERBS_LINE)], question(), cwd=folder)

    def test_the_order_of_qmd_gives_the_places(self):
        others = [(f"other-{number}.md", 3) for number in range(5)]
        right = ("garden.md", HERBS_LINE)
        self.assert_score(FOUND, [*others[:4], right], question())
        self.assert_score(MISSED, [*others, right], question())

    def test_the_recorded_output_of_the_real_qmd_gives_the_score_of_that_run(self):
        samples = ROOT / "samples"
        recorded = (ROOT / "tests" / "fixtures" / "qmd-recorded.json").read_text(encoding="utf-8")
        recorded = recorded.replace("{notes}", str(samples / "notes"))
        (self.stand_in / "recorded.json").write_text(recorded, encoding="utf-8")
        lines = (samples / "questions.jsonl").read_text(encoding="utf-8").splitlines()
        questions = [json.loads(line) for line in lines]
        stdout, _ = self.run_tool({}, *questions, notes=[samples / "notes"])
        row = self.row(stdout)
        self.assertEqual((row["As asked"], row["With topic"]), ("4 of 5 (80%)",) * 2)
        [details] = (self.base / "out").glob("*.jsonl")
        details = [json.loads(line) for line in details.read_text(encoding="utf-8").splitlines()]
        missed = {line["id"] for line in details if line["method"] == "qmd" and not line["found"]}
        # The real qmd gave the right note, and a line in its other section.
        self.assertEqual(missed, {"loaf-crust"})

    def test_a_note_that_is_gone_keeps_its_place_and_is_wrong(self):
        others = [(f"other-{number}.md", 3) for number in range(4)]
        gone, right = ("gone.md", 1), ("garden.md", HERBS_LINE)
        self.assert_score(FOUND, [gone, *others[:3], right], question())
        self.assert_score(MISSED, [gone, *others, right], question())


class TextTest(QmdTest):
    """AC7, for qmd."""

    def searched(self, *questions):
        _, calls = self.run_tool({}, *questions)
        return [call["words"] for call in calls if call["command"] == "query"]

    def test_the_searched_texts_are_the_exact_words_and_the_words_with_the_topic(self):
        for words in ("wich  POTS do i put teh \"café-herbs\" in??", "-n is what? --index"):
            with self.subTest(words):
                self.assertCountEqual(
                    self.searched(question(question=words, context="Balcony, südseite")),
                    [[words], [words + " Balcony, südseite"]],
                )

    def test_with_no_topic_one_search_counts_for_both_versions(self):
        item = question()
        self.assertEqual(self.searched(item), [[item["question"]]])


class IndexTest(QmdTest):
    """AC9, as far as a stand-in can show it, and the folders in the index."""

    def assert_folders(self, calls, *folders):
        """Each search runs on an index of exactly these folders."""
        queries = [call for call in calls if call["command"] == "query"]
        self.assertTrue(queries, "no search")
        for call in queries:
            self.assertCountEqual(call["folders"], [str(folder) for folder in folders])

    def test_a_note_that_was_added_after_a_run_is_found_in_the_next_run(self):
        self.assert_score(FOUND, [("garden.md", HERBS_LINE)], question())
        self.write_notes(self.notes, {"new.md": "# New\n\nNew text.\n"})
        self.assert_score(FOUND, [("new.md", 3)], question(note="new", heading="New"))

    def test_the_index_has_exactly_the_folders_in_the_settings(self):
        right = [("garden.md", HERBS_LINE)]
        # Another folder with the same name.
        second = self.base / "more" / "notes"
        self.write_notes(second, {"shed.md": "# Shed\n\nShed text.\n"})
        shed = question(note="shed", heading="Shed")
        in_shed = [(second / "shed.md", 3)]
        self.assert_folders(self.assert_score(FOUND, right, question()), self.notes)
        calls = self.assert_score(FOUND, in_shed, shed, notes=[self.notes, second])
        self.assert_folders(calls, self.notes, second)
        calls = self.assert_score(FOUND, in_shed, shed, notes=[second])
        self.assert_folders(calls, second)

    def test_the_users_own_index_and_the_notes_stay_the_same(self):
        config, cache = self.home / ".config" / "qmd", self.home / ".cache" / "qmd"
        own = self.home / "own"
        for folder in (config, cache, own):
            folder.mkdir(parents=True)
            for name in ("index.yml", "index.sqlite"):
                (folder / name).write_text('{"collections": {}, "files": [], "embedded": []}')
        home, notes = checksums(self.home), checksums(self.notes)
        for name, environment in (
            ("default", {}),
            ("moved", {"QMD_CONFIG_DIR": own, "INDEX_PATH": own / "index.sqlite"}),
        ):
            with self.subTest(name):
                calls = self.assert_score(
                    FOUND, [("garden.md", HERBS_LINE)], question(), **environment
                )
                for call in calls:
                    if call["command"] != "--version":
                        self.assertEqual(call["index"], "braaaain")
                after = checksums(self.home)
                new = {str(config / "braaaain.yml"), str(cache / "braaaain.sqlite")}
                self.assertEqual(set(after) - set(home), new)
                self.assertEqual({path: after.get(path) for path in home}, home)
                self.assertEqual(checksums(self.notes), notes)


class TableTest(QmdTest):
    def test_the_row_and_the_footer_when_qmd_runs(self):
        first, second = question("first", context="topic"), question("second")
        stdout, _ = self.run_tool(
            {first["question"] + " topic": [("garden.md", HERBS_LINE)]}, first, second
        )
        row = self.row(stdout)
        self.assertEqual(row["As asked"], "0 of 2 (0%)")
        self.assertEqual(row["With topic"], "1 of 2 (50%)")
        self.assertEqual(row["Lowest-highest, as asked"], "-")
        self.assertEqual(row["Lowest-highest, with topic"], "-")
        self.assertRegex(row["Time per search"], r"^\d+(\.\d+)? s$")
        self.assertEqual(row["Cost"], "$0")
        self.assertIn("2.9.0", self.version(stdout))
        self.assertRegex(self.row(stdout, "Keyword")["As asked"], r"^\d of 2 ")

    def test_the_time_per_search_leaves_out_the_index(self):
        (self.stand_in / "slow").write_text("2")
        stdout, _ = self.run_tool({}, question())
        time = self.row(stdout)["Time per search"]
        self.assertRegex(time, r"^\d+(\.\d+)? s$")
        self.assertLess(float(time.split()[0]), 1.5)

    def test_the_details_file_has_the_results_of_qmd(self):
        item = question()
        self.run_tool({item["question"]: [("garden.md", HERBS_LINE)]}, item)
        files = list((self.base / "out").glob("*.jsonl"))
        self.assertEqual(len(files), 1)
        lines = [json.loads(line) for line in files[0].read_text(encoding="utf-8").splitlines()]
        self.assertCountEqual(
            [
                (line["id"], line["version"], line["pass"], line["found"])
                for line in lines
                if line["method"] == "qmd"
            ],
            [("good", "as asked", 1, True), ("good", "with topic", 1, True)],
        )

    def test_the_places_of_qmd_are_saved(self):
        second = self.base / "more" / "notes"
        self.write_notes(second, {"garden.md": "# Shed\n\nShed text.\n"})
        address = "qmd://notes/lost.md?index=braaaain"
        results = [
            (second / "garden.md", 3), ("gone.md", 1), (SPECIAL, 3), ("garden.md", HERBS_LINE)
        ]
        # garden.md is in both folders, so a question cannot expect it.
        item = question(note=SPECIAL, heading="Pots")
        # A note that is gone can also show as an address of qmd.
        output = [{"file": str(self.notes / note), "line": line} for note, line in results]
        output.append({"file": address, "line": 1})
        (self.stand_in / "recorded.json").write_text(json.dumps({item["question"]: output}))
        self.run_tool({}, item, notes=[self.notes, second])
        [file] = (self.base / "out").glob("*.jsonl")
        text = file.read_text(encoding="utf-8")
        lines = [json.loads(line) for line in text.splitlines()]
        for line in lines:
            if line["method"] == "qmd":
                self.assertEqual(
                    [(place["folder"], place["note"], place["line"]) for place in line["places"]],
                    [
                        (2, "garden.md", 3),
                        (1, "gone.md", 1),
                        (1, SPECIAL, 3),
                        (1, "garden.md", HERBS_LINE),
                        (None, address, 1),
                    ],
                )
        self.assertNotIn(str(self.base), text)


class NoScoreTest(QmdTest):
    def assert_not_run(self, stdout):
        self.assertEqual(list(self.row(stdout).values())[1:], ["not run"] * 2 + ["-"] * 4)
        self.assertEqual(self.version(stdout), "not run")
        self.assertRegex(self.row(stdout, "Keyword")["As asked"], r"^\d of 1 ")

    def test_without_the_command_qmd_is_not_run_and_keyword_has_a_score(self):
        """AC14"""
        (self.bin / "qmd").unlink()
        stdout, _ = self.run_tool({}, question())
        self.assert_not_run(stdout)

    def test_qmd_does_not_start_when_the_settings_do_not_choose_it(self):
        stdout, calls = self.run_tool({}, question(), methods=["keyword"])
        self.assertEqual(calls, [])
        self.assert_not_run(stdout)

    def test_ctrl_c_in_qmd_keeps_the_scores_before_it_and_starts_nothing_more(self):
        for command in ("embed", "query"):
            with self.subTest(command):
                (self.stand_in / "press").write_text(command, encoding="utf-8")
                stdout, calls = self.run_tool(
                    {}, question(), methods=("keyword", "qmd", "agent"), code=130
                )
                self.assertEqual(calls[-1]["command"], command)
                self.assertEqual(self.row(stdout)["As asked"], "incomplete")
                self.assertRegex(self.row(stdout, "Keyword")["As asked"], r"^\d+ of \d+ ")
                self.assertEqual(self.row(stdout, "Grep agent")["As asked"], "not run")

    def test_a_failure_of_qmd_is_incomplete_and_not_a_miss(self):
        """R13"""
        for command in ("update", "embed", "query"):
            with self.subTest(command):
                (self.stand_in / "fail").write_text(command)
                stdout, _ = self.run_tool({}, question())
                row = self.row(stdout)
                self.assertEqual(row["As asked"], "incomplete")
                self.assertEqual(row["With topic"], "incomplete")
                self.assertRegex(self.row(stdout, "Keyword")["As asked"], r"^\d of 1 ")


if __name__ == "__main__":
    unittest.main()

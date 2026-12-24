"""T2: settings name the paths, and 4 cases stop the tool before any search.

Settings used here, all paths relative to the settings file or absolute:
`notes` (a list of folders), `questions` (a file), `output` (a folder) and
`methods` (a list of "keyword" and "qmd"; keyword alone when it is missing).

The tool runs from a temporary copy of this repo, so a stop that does not work
cannot write in the real one. The index of qmd is `<cache>/qmd/<name>.sqlite`
and its config is `<config>/qmd/<name>.yml`; see BUILD-FACTS.md.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Runs the command like `python3 -m braaaain` and logs the start of each search:
# keyword search opens SQLite, and qmd is another program, which is never started.
LOGGED = """
import runpy, sys

log = open(sys.argv.pop(1), "a", buffering=1)

def log_search(event, args):
    if event == "sqlite3.connect":
        log.write("keyword\\n")
    if event == "subprocess.Popen" and "qmd" in str(args[:2]):
        log.write("qmd\\n")
        raise FileNotFoundError("qmd")

sys.addaudithook(log_search)
runpy.run_module("braaaain", run_name="__main__", alter_sys=True)
"""


def question(name, words, note, heading):
    return {
        "id": name,
        "question": words,
        "context": "",
        "in_notes": True,
        "expected": [{"note": note, "heading": heading}],
        "answer_checked": True,
        "approved": True,
    }


def checksums(*paths):
    """Map each file in the paths to its checksum, so a new file shows too."""
    files = [
        file
        for path in paths
        for file in ([path] if path.is_file() else path.rglob("*"))
        if file.is_file()
    ]
    return {str(file): hashlib.sha256(file.read_bytes()).hexdigest() for file in files}


class SafetyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.repo = self.base / "repo"
        for name in ("braaaain", "samples"):
            shutil.copytree(
                ROOT / name,
                self.repo / name,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        self.work = self.base / "work"
        self.notes = self.work / "notes"
        self.notes.mkdir(parents=True)
        (self.notes / "tea.md").write_text(
            "# Tea\n\n## Green\n\nSteep the sencha for one minute.\n", encoding="utf-8"
        )
        self.questions = self.write_questions(
            self.work / "questions.jsonl",
            question("sencha", "How long do I steep sencha?", "tea", "Green"),
        )
        self.home = self.base / "home"
        self.home.mkdir()

    def write_questions(self, path, *questions):
        path.write_text(
            "".join(json.dumps(item) + "\n" for item in questions), encoding="utf-8"
        )
        return path

    def write_settings(self, name="settings.toml", folder=None, **changes):
        settings = {"notes": ["notes"], "questions": "questions.jsonl", "output": "out"}
        settings.update(changes)
        path = (folder or self.work) / name
        # A JSON string or list of strings is also valid TOML.
        path.write_text(
            "".join(f"{key} = {json.dumps(value)}\n" for key, value in settings.items()),
            encoding="utf-8",
        )
        return path

    def run_tool(self, settings, **environment):
        """Run the tool and return (the finished process, the searches it made)."""
        env = {
            key: value
            for key, value in os.environ.items()
            if key
            not in ("XDG_CACHE_HOME", "XDG_CONFIG_HOME", "INDEX_PATH", "QMD_CONFIG_DIR")
        }
        env.update(HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1")
        env.update({key: str(value) for key, value in environment.items()})
        log = self.base / "searches.log"
        log.write_text("", encoding="utf-8")
        run = subprocess.run(
            [sys.executable, "-c", LOGGED, str(log), str(settings)],
            cwd=self.repo,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        return run, log.read_text(encoding="utf-8").split()

    def assert_scores(self, settings, score):
        run, searches = self.run_tool(settings)
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = [line for line in run.stdout.splitlines() if line.startswith("| Keyword")]
        self.assertEqual(len(rows), 1, run.stdout)
        self.assertIn(score, rows[0])
        self.assertIn("keyword", searches)

    def assert_stops(self, settings, reason, **environment):
        """The tool gives an error with the reason, 0 searches, and writes nothing."""
        before = checksums(self.repo, self.work)
        run, searches = self.run_tool(settings, **environment)
        self.assertNotEqual(run.returncode, 0, "the tool did not stop")
        self.assertEqual(searches, [])
        self.assertNotIn("Traceback", run.stderr)
        self.assertIn(reason, run.stderr.lower())
        self.assertNotIn("| Keyword", run.stdout)
        self.assertEqual(checksums(self.repo, self.work), before)

    # AC1

    def test_two_settings_files_use_their_own_paths_and_change_no_input(self):
        other = self.base / "other"
        more = self.base / "more"
        for folder in (other, more):
            folder.mkdir()
        (other / "bike.md").write_text(
            "# Bike\n\n## Chain\n\nOil the chain each month.\n", encoding="utf-8"
        )
        (more / "kite.md").write_text(
            "# Kite\n\n## Tail\n\nTie a ribbon to the tail.\n", encoding="utf-8"
        )
        questions = self.write_questions(
            self.base / "other.jsonl",
            question("chain", "When do I oil the chain?", "bike", "Chain"),
            question("ribbon", "Where does the ribbon go?", "kite", "Tail"),
        )
        first = self.write_settings()
        second = self.write_settings(
            "second.toml",
            notes=[str(other), str(more)],
            questions=str(questions),
            output=str(self.base / "other-out"),
        )
        inputs = (self.notes, self.questions, other, more, questions)
        before = checksums(*inputs)
        self.assert_scores(first, "1 of 1 (100%)")
        self.assert_scores(second, "2 of 2 (100%)")
        self.assertEqual(checksums(*inputs), before)

    # AC2, case 1

    def test_output_inside_a_notes_folder_stops(self):
        second = self.work / "second"
        second.mkdir()
        (self.work / "link").symlink_to(self.notes, target_is_directory=True)
        for output in (
            "notes",
            "notes/results/new",
            "second/results",
            "other/../notes/results",
            "link/results",
            str(self.notes / "results"),
        ):
            with self.subTest(output=output.replace(str(self.base), "")):
                settings = self.write_settings(notes=["notes", "second"], output=output)
                self.assert_stops(settings, "output")

    def test_output_inside_a_notes_folder_in_another_spelling_stops(self):
        (self.work / "link").symlink_to(self.notes, target_is_directory=True)
        spellings = [("link", "notes/results"), ("link", "link/results")]
        if (self.work / "NOTES").exists():  # The disk ignores the letter case.
            spellings += [("NOTES", "notes/results"), ("notes", "NOTES/results")]
        for notes, output in spellings:
            with self.subTest(notes=notes, output=output):
                self.assert_stops(self.write_settings(notes=[notes], output=output), "output")

    def test_output_beside_a_notes_folder_with_a_similar_name_runs(self):
        self.assert_scores(self.write_settings(output="notes-results"), "1 of 1 (100%)")

    # AC2, case 2

    def test_index_inside_a_notes_folder_stops(self):
        settings = self.write_settings(methods=["keyword", "qmd"])
        for name, environment in (
            ("cache", {"XDG_CACHE_HOME": self.notes / "cache"}),
            ("config", {"XDG_CONFIG_HOME": self.notes / "config"}),
            ("home", {"HOME": self.notes}),
        ):
            with self.subTest(name):
                self.assert_stops(settings, "index", **environment)

    # AC2, case 3

    def test_questions_file_inside_a_notes_folder_stops(self):
        inside = self.notes / "deep" / "questions.jsonl"
        inside.parent.mkdir()
        shutil.copy(self.questions, inside)
        (self.work / "link.jsonl").symlink_to(inside)
        for path in ("notes/deep/questions.jsonl", "link.jsonl"):
            with self.subTest(path):
                self.assert_stops(self.write_settings(questions=path), "questions")

    # AC2, case 4

    def test_real_scores_into_this_repo_stop(self):
        samples = self.repo / "samples"
        real = {"notes": [str(self.notes)], "questions": str(self.questions)}
        made_up = {
            "notes": [str(samples / "notes")],
            "questions": str(samples / "questions.jsonl"),
        }
        for name, inputs in (
            ("real notes and questions", real),
            ("real notes", {**made_up, "notes": real["notes"]}),
            ("real and sample notes", {**made_up, "notes": made_up["notes"] + real["notes"]}),
            ("real questions", {**made_up, "questions": real["questions"]}),
        ):
            for output in (self.repo, self.repo / "results", samples / "results"):
                with self.subTest(name, output=output.relative_to(self.base).as_posix()):
                    settings = self.write_settings(output=str(output), **inputs)
                    self.assert_stops(settings, "repo")

    def test_the_details_file_names_notes_and_only_the_output_folder_gets_it(self):
        before = checksums(self.repo, self.work)
        self.assert_scores(self.write_settings(output="out"), "1 of 1 (100%)")
        new = [Path(file) for file in set(checksums(self.repo, self.work)) - set(before)]
        naming = [f for f in new if f.suffix != ".toml" and "tea.md" in f.read_text("utf-8")]
        self.assertEqual([file.suffix for file in naming], [".jsonl"])
        self.assertEqual({file.parent for file in naming}, {self.work / "out"})

    def test_a_link_to_this_repo_as_the_output_stops(self):
        (self.work / "link").symlink_to(self.repo, target_is_directory=True)
        for output in ("link", "link/samples/results"):
            self.assert_stops(self.write_settings(output=output), "repo")

    def test_real_scores_into_another_copy_of_this_repo_stop(self):
        copy = self.base / "copy"
        shutil.copytree(self.repo, copy)
        for output in (copy, copy / "new" / "results"):
            self.assert_stops(self.write_settings(output=str(output)), "repo")

    # Settings that would give a wrong or a lost score

    def test_an_unknown_method_stops(self):
        for methods in (["grep"], ["keyword", "Qmd"], []):
            self.assert_stops(self.write_settings(methods=methods), "method")

    def test_a_notes_folder_inside_another_stops(self):
        (self.notes / "deep").mkdir()
        for notes in (["notes", "notes/deep"], ["notes/deep", "notes"], ["notes", "notes"]):
            self.assert_stops(self.write_settings(notes=notes), "notes folder")

    def test_a_notes_folder_in_another_spelling_stops(self):
        (self.notes / "deep").mkdir()
        (self.work / "link").symlink_to(self.notes, target_is_directory=True)
        (self.work / "deep-link").symlink_to(self.notes / "deep", target_is_directory=True)
        others = ["notes/../notes", "link", "link/deep", "deep-link", "deep-link/.."]
        if (self.work / "NOTES").exists():  # The disk ignores the letter case.
            others += ["NOTES", "NOTES/deep"]
        for other in others:
            for notes in (["notes", other], [other, "notes"]):
                with self.subTest(notes):
                    self.assert_stops(self.write_settings(notes=notes), "notes folder")

    def test_a_missing_notes_folder_stops(self):
        for notes in (["gone"], ["notes", "gone"], ["gone", "notes"]):
            self.assert_stops(self.write_settings(notes=notes), "not found")

    def test_an_output_that_cannot_be_written_stops_before_the_search(self):
        (self.work / "file").write_text("x", encoding="utf-8")
        for output in ("file", "file/results"):
            self.assert_stops(self.write_settings(output=output), "output")

    def test_sample_scores_into_this_repo_run(self):
        settings = self.write_settings(
            "sample-run.toml", folder=self.repo / "samples", output="../results"
        )
        run, searches = self.run_tool(settings)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("| Keyword", run.stdout)
        self.assertIn("keyword", searches)


if __name__ == "__main__":
    unittest.main()

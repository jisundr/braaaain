"""T4: a search stops for an unsafe index folder, and for folders that are missing.

The index and the models go in one folder: `folder` in the `[search]` table, else
`.cache/braaaain` in the home folder. When that place is in a notes folder or in a
copy of this repo, the search stops before it writes anything, not even a folder.

A stop is an exit code that is not 0, no results, and 1 line on stderr:

    index in a notes folder      has "index" and "notes folder"
    index in a copy of the repo  has "index" and "repo"
    folder that is not there     has "not found" and the name of the folder

Folders with no notes are no error: 0 results, and 1 line on stderr with "no notes".

The tool runs from a temporary copy of this repo, so a stop that does not work
cannot write in the real one.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import unittest

from tests.test_index import IndexTest
from tests.test_search import OFFLINE, ROOT, SPARE_KEY, without_off


def snapshot(folder):
    """Map each path in the folder to its checksum. A folder or a link has none."""
    return {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        if path.is_file() and not path.is_symlink()
        else None
        for path in folder.rglob("*")
    }


class SearchSafetyTest(IndexTest):
    def setUp(self):
        super().setUp()
        self.repo = self.copy_repo("repo")

    def copy_repo(self, name):
        for part in ("braaaain", "samples"):
            shutil.copytree(
                ROOT / part,
                self.base / name / part,
                ignore=shutil.ignore_patterns("__pycache__"),
            )
        return self.base / name

    def write_settings(self, *folders, index="../index", skip=(), at=None):
        """Write settings. With `index=None` they do not set the index folder."""
        self.settings = (at or self.samples) / "test-settings.toml"
        text = (
            f"notes = {json.dumps(folders)}\n"
            'questions = "questions.jsonl"\noutput = "results"\n'
            f"[search]\nskip = {json.dumps(list(skip))}\n"
        )
        if index is not None:
            text += f"folder = {json.dumps(str(index))}\n"
        self.settings.write_text(text, encoding="utf-8")

    def run_tool(self, question="jar", *options, home=None):
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PYTHON", "XDG_"))
        }
        env.update(
            HOME=str(home or self.home), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1"
        )
        run = subprocess.run(
            [sys.executable, "-S", "-c", OFFLINE]
            + ["search", str(self.settings), question, *options],
            cwd=self.repo,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        run.stderr = without_off(run.stderr)
        return run

    def assert_finds(self, **variables):
        run = self.run_tool(**variables)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn(SPARE_KEY, run.stdout)
        self.assertRegex(run.stderr, r"\A(indexing \d+ notes?\n)?\Z")

    def assert_stops(self, *reasons, **variables):
        """The search gives 1 error with the reasons, no result, and writes nothing."""
        before = snapshot(self.base)
        run = self.run_tool(**variables)
        self.assertEqual(snapshot(self.base), before)
        self.assertNotEqual(run.returncode, 0, "the search did not stop")
        self.assertEqual(run.stdout, "")
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(len(run.stderr.splitlines()), 1, run.stderr)
        for reason in reasons:
            self.assertIn(reason, run.stderr.lower())


class NotesFolderTest(SearchSafetyTest):
    """The index folder, or the default one, is in a notes folder."""

    def test_an_index_folder_in_a_notes_folder_stops(self):
        (self.samples / "second").mkdir()
        (self.samples / "link").symlink_to(self.notes)
        places = [
            "notes",
            "notes/index",
            "notes/new/deep/index",
            "second/index",
            "other/../notes/index",
            "link/index",
            self.notes / "index",
        ]
        if (self.samples / "NOTES").exists():  # The disk ignores the letter case.
            places.append("NOTES/index")
        for place in places:
            with self.subTest(str(place).replace(str(self.base), "")):
                self.write_settings("notes", "second", index=place)
                self.assert_stops("index", "notes folder")

    def test_a_path_through_the_notes_makes_no_folder_there(self):
        before = snapshot(self.notes)
        self.write_settings("notes", index="notes/new/../../index")
        self.assertIn(SPARE_KEY, self.run_tool().stdout)
        self.assertEqual(snapshot(self.notes), before)
        self.assertTrue((self.samples / "index").is_dir())

    def test_a_notes_folder_that_is_there_twice_stops(self):
        (self.notes / "deep").mkdir()
        (self.samples / "link").symlink_to(self.notes)
        for folder in ("notes", "notes/deep", "link", "notes/../notes"):
            with self.subTest(folder):
                self.write_settings("notes", folder)
                self.assert_stops("notes folder", "twice")

    def test_an_unknown_name_in_the_search_settings_stops(self):
        self.write_settings("notes")
        text = self.settings.read_text(encoding="utf-8")
        # A typing error must not make a folder searchable.
        self.settings.write_text(text + 'skipped = ["notes"]\n', encoding="utf-8")
        self.assert_stops("skipped", "folder, model, skip")

    def test_a_link_as_the_notes_folder_stops(self):
        (self.samples / "link").symlink_to(self.notes)
        for place in ("notes/index", "link/index"):
            with self.subTest(place):
                self.write_settings("link", index=place)
                self.assert_stops("index", "notes folder")

    def test_an_index_folder_in_a_skipped_folder_of_the_notes_stops(self):
        (self.notes / "archive").mkdir()
        self.write_settings("notes", index="notes/archive/index", skip=["notes/archive"])
        self.assert_stops("index", "notes folder")

    def test_the_default_folder_in_a_notes_folder_stops(self):
        self.write_settings("notes", index=None)
        with self.subTest("the home folder is in the notes"):
            self.assert_stops("index", "notes folder", home=self.notes)
        with self.subTest("the cache folder is a link to the notes"):
            (self.home / ".cache").symlink_to(self.notes)
            self.assert_stops("index", "notes folder")

    def test_an_index_folder_beside_the_notes_with_a_similar_name_runs(self):
        self.write_settings("notes", index="notes-index")
        self.assert_finds()


class RepoTest(SearchSafetyTest):
    """The index folder, or the default one, is in a copy of this public repo."""

    def test_an_index_folder_in_a_copy_of_this_repo_stops(self):
        other = self.copy_repo("other-copy")
        (self.base / "link").symlink_to(self.repo)
        for place in (
            self.repo,
            self.repo / "index",
            self.repo / "samples" / "new" / "index",
            other / "index",
            self.base / "link" / "index",
        ):
            with self.subTest(place.relative_to(self.base).as_posix()):
                self.write_settings("notes", index=place)
                self.assert_stops("index", "repo")

    def test_the_index_of_the_sample_notes_in_this_repo_stops_too(self):
        self.write_settings("notes", index="../index", at=self.repo / "samples")
        self.assert_stops("index", "repo")

    def test_the_default_folder_in_a_copy_of_this_repo_stops(self):
        self.write_settings("notes", index=None)
        with self.subTest("the home folder is in the repo"):
            self.assert_stops("index", "repo", home=self.repo)
        with self.subTest("the cache folder is a link to the repo"):
            (self.home / ".cache").symlink_to(self.repo)
            self.assert_stops("index", "repo")

    def test_the_sample_notes_in_this_repo_with_an_index_outside_it_run(self):
        self.write_settings("notes", index=None, at=self.repo / "samples")
        before = snapshot(self.repo)
        self.assert_finds()
        self.assertEqual(snapshot(self.repo), before)


class MissingFolderTest(SearchSafetyTest):
    def test_a_missing_notes_folder_stops_and_the_index_is_kept(self):
        more = self.samples / "more"
        more.mkdir()
        (more / "fruit.md").write_text("A kumquat.\n", encoding="utf-8")
        self.write_settings("notes", "more")
        self.assert_finds()
        away = self.samples / "away"
        for folder in (self.notes, more):
            with self.subTest(folder.name):
                folder.rename(away)
                try:
                    self.assert_stops("not found", str(folder).lower())
                finally:
                    away.rename(folder)
        # The notes are back, and the index still has them.
        self.assertEqual(self.reads("kumquat"), set())
        self.assertEqual(self.only("kumquat")["path"], "fruit.md")

    def test_a_file_as_the_notes_folder_stops(self):
        self.assert_finds()
        self.write_settings("notes/spare-key.md")
        self.assert_stops("not found", "spare-key.md")

    def test_a_missing_skipped_folder_stops(self):
        (self.notes / "archive").mkdir()
        self.add_note("archive/old.md", "An old kumquat.\n")
        self.assert_finds()
        for skip in (["notes/archve"], ["notes/archive", "notes/archve"]):
            with self.subTest(skip):
                self.write_settings("notes", skip=skip)
                self.assert_stops("not found", "archve")

    def test_a_file_as_a_skipped_folder_stops(self):
        self.assert_finds()
        self.write_settings("notes", skip=["notes/balcony-garden.md"])
        self.assert_stops("not found", "balcony-garden.md")


class NoNotesTest(SearchSafetyTest):
    def assert_no_notes(self):
        for options, output in (((), ""), (("--json",), "[]")):
            with self.subTest(options=options):
                run = self.run_tool("jar", *options)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(run.stdout.strip(), output)
                self.assertEqual(len(run.stderr.splitlines()), 1, run.stderr)
                self.assertIn("no notes", run.stderr.lower())

    def test_folders_with_no_notes_say_so(self):
        for name in ("empty", "other-files"):
            (self.samples / name).mkdir()
        (self.samples / "other-files" / "jar.txt").write_text("A jar.\n", encoding="utf-8")
        self.write_settings("empty", "other-files")
        self.assert_no_notes()

    def test_notes_that_are_all_skipped_say_so(self):
        self.write_settings("notes", skip=["notes"])
        self.assert_no_notes()

    def test_notes_that_are_all_deleted_say_so(self):
        self.assert_finds()
        for note in self.notes.rglob("*.md"):
            note.unlink()
        self.assert_no_notes()

    def test_an_empty_folder_beside_one_with_notes_gives_no_message(self):
        (self.samples / "empty").mkdir()
        self.write_settings("empty", "notes")
        self.assert_finds()

    def test_notes_with_no_match_give_no_message(self):
        run = self.run_tool("zzqxv", "--json")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(json.loads(run.stdout), [])
        self.assertEqual(run.stderr, "indexing 3 notes\n")


if __name__ == "__main__":
    unittest.main()

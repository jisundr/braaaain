"""T3: the index follows the notes, and stays right after a crash or damage.

The index is only a copy: after any change, crash or damage, a search gives the same
results, in the same order, as a search with a new index in an empty folder.

The `skip` setting in the `[search]` table is a list of folders, relative to the
settings file like `notes`. The tool reads no note in them.

A search reads only the notes that are new or changed. An index with another
`braaaain.search.index.VERSION` is made again from all the notes.

Some tests put code before the tool in the same process: to log which notes it
opens, or to stop it before one of its calls to SQLite.
"""

import itertools
import json
import os
import shutil
import signal
import sqlite3
import subprocess
import sys
import time

from tests.test_search import (
    OFFLINE,
    ROOT,
    SPARE_KEY,
    WATERING,
    checksums,
    sqlite_files,
    without_off,
)
from tests.test_search_output import OutputTest

# Writes the path of each note that the tool opens to the file READS.
LOG_READS = """
import os, sys

log = os.open(os.environ["READS"], os.O_WRONLY | os.O_CREAT | os.O_APPEND)

def log_reads(event, args):
    if event == "open" and str(args[0]).endswith(".md"):
        os.write(log, (str(args[0]) + chr(10)).encode())

sys.addaudithook(log_reads)
"""

# Kills the tool, with no cleanup, before call number KILL_AT that can change the index.
KILL = """
import os, signal, sys

calls = 0
FILE_CALLS = (os.replace, os.rename, os.unlink, os.remove)

def kill(frame, event, function):
    global calls
    if event != "c_call":
        return
    owner = type(getattr(function, "__self__", None))
    if owner.__module__ == "sqlite3" or function in FILE_CALLS:
        calls += 1
        if calls == int(os.environ["KILL_AT"]):
            os.kill(os.getpid(), signal.SIGKILL)

sys.setprofile(kill)
"""

# Stops the tool inside its first transaction until the file GO is there.
PAUSE = """
import os, sys, time

def pause(frame, event, function):
    owner = getattr(function, "__self__", None)
    if event != "c_call" or type(owner).__module__ != "sqlite3":
        return
    if getattr(owner, "connection", owner).in_transaction:
        sys.setprofile(None)
        open(os.environ["PAUSED"], "w").close()
        end = time.monotonic() + 40
        while not os.path.exists(os.environ["GO"]) and time.monotonic() < end:
            time.sleep(0.02)

sys.setprofile(pause)
"""

NEW_VERSION = """
from braaaain.search import index

index.VERSION += 1
"""


class IndexTest(OutputTest):
    def write_settings(self, *folders, skip=None, index="index"):
        self.settings = self.samples / "test-settings.toml"
        text = (
            f"notes = {json.dumps(folders)}\n"
            'questions = "questions.jsonl"\noutput = "results"\n'
            f'[search]\nfolder = "../{index}"\n'
        )
        if skip is not None:
            text += f"skip = {json.dumps(skip)}\n"
        self.settings.write_text(text, encoding="utf-8")

    def start(self, question, before="", **variables):
        """Start a search with `--json`, with this code before the tool."""
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.startswith(("PYTHON", "XDG_"))
        }
        env.update(HOME=str(self.home), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        env.update({key: str(value) for key, value in variables.items()})
        command = [sys.executable, "-S", "-c", before + OFFLINE, "search"]
        process = subprocess.Popen(
            [*command, str(self.settings), question, "--json"],
            cwd=ROOT,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self.addCleanup(self.stop, process)
        return process

    def stop(self, process):
        if process.poll() is None:
            process.kill()
        process.communicate()

    def finish(self, process):
        """Return (the results, the messages) of a started search."""
        output, messages = process.communicate(timeout=60)
        self.assertEqual(process.returncode, 0, messages)
        self.assertNotIn("Traceback", messages)
        return json.loads(output), without_off(messages)

    def reads(self, question, before=""):
        """Search, and return the paths in `notes` of the notes that were opened."""
        log = self.base / "reads"
        log.unlink(missing_ok=True)
        self.finish(self.start(question, LOG_READS + before, READS=log))
        lines = log.read_text(encoding="utf-8").splitlines()
        return {os.path.relpath(os.path.realpath(line), self.notes) for line in lines}

    def on_a_new_index(self, question, *folders, skip=None):
        """The results with the same notes and an index that was not there before."""
        kept = self.settings.read_text(encoding="utf-8")
        shutil.rmtree(self.base / "new-index", ignore_errors=True)
        self.write_settings(*(folders or ["notes"]), skip=skip, index="new-index")
        try:
            return self.results(question)
        finally:
            self.settings.write_text(kept, encoding="utf-8")

    def paths(self, question):
        return {result["path"] for result in self.results(question)}

    def index_file(self):
        files = sqlite_files(self.base / "index")
        self.assertEqual(len(files), 1, files)
        return files[0]

    def change_notes(self):
        """Index some notes, then add, edit and delete one."""
        for name in ("deleted", "edited", "same"):
            self.add_note(f"{name}.md", f"# {name}\n\nA kumquat.\n\n## More\n\nKumquats.\n")
        self.results("kumquat")
        (self.notes / "deleted.md").unlink()
        self.add_note("edited.md", "A new text with a kumquat.\n")
        self.add_note("added.md", "# Added\n\nOne more kumquat.\n")


class ChangesTest(IndexTest):
    def test_an_added_note_is_found(self):
        self.assertEqual(self.results("kumquat"), [])
        self.add_note("fruit.md", "A kumquat.\n")
        self.assertEqual(self.paths("kumquat"), {"fruit.md"})

    def test_an_edited_note_has_only_its_new_text(self):
        self.add_note("fruit.md", "# Fruit\n\nA kumquat.\n\n## Old\n\nA tamarind.\n")
        self.assertEqual(self.paths("kumquat"), {"fruit.md"})
        self.add_note("fruit.md", "# Fruit\n\nA papaya.\n", changed="2022-01-01T12:00:00")
        self.assertEqual(self.paths("papaya"), {"fruit.md"})
        self.assertEqual(self.results("kumquat"), [])
        self.assertEqual(self.results("tamarind"), [])

    def test_a_deleted_note_is_not_found(self):
        note = self.add_note("fruit.md", "A kumquat.\n")
        self.assertEqual(self.paths("kumquat"), {"fruit.md"})
        note.unlink()
        self.assertEqual(self.results("kumquat"), [])

    def test_a_renamed_note_has_its_new_path_and_title(self):
        note = self.add_note("fruit.md", "A kumquat.\n")
        self.assertEqual(self.only("kumquat")["title"], "fruit")
        (self.notes / "food").mkdir()
        note.rename(self.notes / "food" / "bowl.md")
        result = self.only("kumquat")
        self.assertEqual((result["path"], result["title"]), ("food/bowl.md", "bowl"))
        self.assertEqual(self.results("fruit"), [])

    def test_an_edit_with_the_same_size_and_change_time_is_noticed(self):
        # `add_note` sets the same change time for both texts.
        note = self.add_note("fruit.md", "A kumquat.\n")
        self.assertEqual(self.paths("kumquat"), {"fruit.md"})
        self.add_note("fruit.md", "A satsuma.\n")
        self.assertEqual(self.paths("satsuma"), {"fruit.md"})
        self.assertEqual(self.results("kumquat"), [])
        # As a sync does it: another file goes in its place.
        self.add_note("other.txt", "A tangelo.\n").replace(note)
        self.assertEqual(self.paths("tangelo"), {"fruit.md"})
        self.assertEqual(self.results("satsuma"), [])

    def test_the_date_follows_the_change_time(self):
        self.add_note("fruit.md", "A kumquat.\n")
        self.assertEqual(self.only("kumquat")["date"], "2021-06-15")
        self.add_note("fruit.md", "A kumquat.\n", changed="2022-01-01T12:00:00")
        self.assertEqual(self.only("kumquat")["date"], "2022-01-01")

    def test_equal_sections_keep_the_order_of_a_new_index(self):
        for number in range(7):
            self.add_note(f"fruit-{number}.md", "A kumquat.\n")
        first = self.results("kumquat")
        self.assertEqual(len(first), 5)
        for number in (0, 3):
            self.add_note(f"fruit-{number}.md", "A papaya.\n")
        self.assertEqual(len(self.results("kumquat")), 5)
        for number in (3, 0):
            self.add_note(f"fruit-{number}.md", "A kumquat.\n")
            self.results("kumquat")
        self.assertEqual(self.results("kumquat"), first)
        self.assertEqual(self.on_a_new_index("kumquat"), first)

    def test_only_new_and_changed_notes_are_read(self):
        samples = {note.name for note in self.notes.glob("*.md")}
        self.assertEqual(self.reads("rosemary"), samples)
        self.assertEqual(self.reads("rosemary"), set())
        self.assertEqual(self.reads("another question"), set())
        self.add_note("fruit.md", "A kumquat.\n")
        self.assertEqual(self.reads("kumquat"), {"fruit.md"})
        self.add_note("fruit.md", "Two kumquats.\n")
        self.assertEqual(self.reads("kumquat"), {"fruit.md"})
        (self.notes / "fruit.md").unlink()
        self.assertEqual(self.reads("kumquat"), set())

    def test_the_notes_stay_as_they_are(self):
        (self.notes / "archive").mkdir()
        self.add_note("archive/old.md", "A kumquat.\n")
        self.write_settings("notes", skip=["notes/archive"])
        before = checksums(self.samples)
        self.results("rosemary")
        self.index_file().write_bytes(b"damaged")
        self.results("rosemary")
        self.assertEqual(checksums(self.samples), before)


class FoldersTest(IndexTest):
    def setUp(self):
        super().setUp()
        self.add_note("fruit.md", "A kumquat.\n")
        self.add_note("archive/old.md", "An old kumquat.\n")
        self.add_note("archive/deep/older.md", "An older kumquat.\n")
        self.add_note("archive-2/new.md", "A new kumquat.\n")
        self.kept = {"fruit.md", "archive-2/new.md"}
        self.skipped = {"archive/old.md", "archive/deep/older.md"}

    def test_a_section_in_a_skipped_folder_is_never_a_result(self):
        self.write_settings("notes", skip=["notes/archive"])
        self.assertEqual(self.paths("kumquat"), self.kept)
        self.assertEqual(self.results("older"), [])

    def test_a_note_in_a_skipped_folder_is_not_read(self):
        self.write_settings("notes", skip=["notes/archive"])
        reads = self.reads("kumquat")
        self.assertLessEqual(self.kept, reads)
        self.assertEqual(reads & self.skipped, set())

    def test_a_change_of_the_skipped_folders_counts_at_the_next_search(self):
        self.assertEqual(self.paths("kumquat"), self.kept | self.skipped)
        self.write_settings("notes", skip=["notes/archive"])
        self.assertEqual(self.paths("kumquat"), self.kept)
        self.write_settings("notes", skip=["notes/archive/deep", "notes/archive-2"])
        self.assertEqual(self.paths("kumquat"), {"fruit.md", "archive/old.md"})
        self.write_settings("notes", skip=[])
        self.assertEqual(self.paths("kumquat"), self.kept | self.skipped)

    def test_another_spelling_of_a_skipped_folder_is_the_same_folder(self):
        (self.samples / "link").symlink_to(self.notes / "archive")
        spellings = ["link", "notes/../notes/archive/", str(self.notes / "archive")]
        # Most Macs ignore the letter case of a path.
        if (self.notes / "ARCHIVE").exists():
            spellings.append("notes/ARCHIVE")
        for spelling in spellings:
            with self.subTest(spelling):
                self.write_settings("notes", skip=[spelling])
                self.assertEqual(self.paths("kumquat"), self.kept)

    def test_a_notes_folder_inside_a_skipped_folder_is_skipped(self):
        self.write_settings("notes/archive/deep", "more", skip=["notes/archive"])
        (self.samples / "more").mkdir()
        self.assertEqual(self.results("kumquat"), [])

    def test_2_settings_with_1_index_folder_find_their_own_notes(self):
        more = self.samples / "more"
        more.mkdir()
        (more / "fruit.md").write_text("Another kumquat.\n", encoding="utf-8")
        # The last one has the same notes as the first, in another notes folder.
        for folder in ("notes", "more", "notes", "notes/archive", "notes"):
            with self.subTest(folder):
                self.write_settings(folder)
                results = self.results("kumquat")
                self.assertEqual(results, self.on_a_new_index("kumquat", folder))
                self.assertEqual(
                    {result["folder"] for result in results}, {str(self.samples / folder)}
                )


class UnreadableTest(IndexTest):
    def test_a_note_that_cannot_be_read_is_named_and_the_others_are_searched(self):
        note = self.add_note("locked.md", "The rosemary kumquat.\n")
        self.assertEqual(self.paths("kumquat"), {"locked.md"})
        note.chmod(0)
        # The second search has to name it too: the note is still missing.
        for number in (1, 2):
            with self.subTest(search=number):
                results, messages = self.finish(self.start("rosemary"))
                self.assertEqual([r["path"] for r in results], ["balcony-garden.md"])
                self.assertIn(WATERING, results[0]["text"])
                self.assertEqual(messages.count("locked.md"), 1, messages)
        note.chmod(0o600)
        results, messages = self.finish(self.start("kumquat"))
        self.assertEqual([result["path"] for result in results], ["locked.md"])
        self.assertNotIn("locked.md", messages)


class UnreadableFolderTest(IndexTest):
    def test_a_folder_that_cannot_be_read_is_named_and_the_others_are_searched(self):
        self.add_note("locked/deep/fruit.md", "A kumquat.\n")
        self.add_note("locked/more.md", "A kumquat.\n")
        self.add_note("open.md", "A kumquat.\n")
        locked = self.notes / "locked"
        self.addCleanup(locked.chmod, 0o700)
        # With 0o444 the names in the folder can be read, but not the files.
        for mode in (0, 0o444):
            for skip in (None, ["more"]):
                with self.subTest(oct(mode), skip=skip):
                    (self.samples / "more").mkdir(exist_ok=True)
                    self.write_settings("notes", skip=skip)
                    locked.chmod(mode)
                    results, messages = self.finish(self.start("kumquat"))
                    self.assertEqual([r["path"] for r in results], ["open.md"])
                    self.assertIn("locked", messages)
                    locked.chmod(0o700)
                    self.assertEqual(len(self.results("kumquat")), 3)


class MessageTest(IndexTest):
    """The tool says that it is indexing, in 1 line that is not in the results."""

    def messages(self):
        return self.finish(self.start("jar"))[1].splitlines()

    def test_indexing_is_shown_only_when_notes_are_read(self):
        [message] = self.messages()
        self.assertIn("indexing 3 notes", message)
        self.assertEqual(self.messages(), [])
        self.add_note("fruit.md", "A kumquat.\n")
        [message] = self.messages()
        self.assertIn("indexing 1 note", message)

    def test_an_index_that_is_made_again_is_shown(self):
        self.messages()
        self.index_file().write_bytes(b"not an index")
        [message] = self.messages()
        self.assertIn("again", message)
        self.assertIn("indexing 3 notes", message)


class PrivateTest(IndexTest):
    def test_only_the_user_can_open_the_index_folder(self):
        # The index has the whole text of the notes.
        self.results("jar")
        self.assertEqual((self.base / "index").stat().st_mode & 0o777, 0o700)


class DamageTest(IndexTest):
    def test_a_damaged_index_is_made_again(self):
        self.add_note("fruit.md", "A kumquat.\n")
        self.results("jar")
        file = self.index_file()
        whole = file.read_bytes()
        for name, content in (
            ("empty", b""),
            ("other content", b"not an index" * 1000),
            ("half", whole[: len(whole) // 2]),
            ("only the first page", whole[:4096] + b"\xff" * (len(whole) - 4096)),
        ):
            with self.subTest(name):
                file.write_bytes(content)
                self.assertIn(SPARE_KEY, self.only("jar")["text"])
                self.assertEqual(self.paths("kumquat"), {"fruit.md"})
                # The new index is in place: the next search has nothing to read.
                self.assertEqual(self.reads("jar"), set())

    def test_damage_in_any_page_does_not_change_the_results(self):
        for number in range(7):
            self.add_note(f"fruit-{number}.md", f"# Bowl {number}\n\nA kumquat.\n")
        expected = self.results("kumquat bowl")
        self.assertEqual(len(expected), 5)
        file = self.index_file()
        whole = file.read_bytes()
        size = int.from_bytes(whole[16:18], "big")  # SQLite: the bytes of a page.
        for start in range(0, len(whole), size):
            with self.subTest(page=start // size + 1):
                file.write_bytes(whole[:start] + b"\xff" * size + whole[start + size :])
                self.assertEqual(self.results("kumquat bowl"), expected)

    def test_an_index_of_the_first_version_is_made_again(self):
        self.results("jar")
        file = self.index_file()
        file.unlink()
        # The layout of T2, with a note that is not there.
        database = sqlite3.connect(file)
        database.execute(
            "CREATE VIRTUAL TABLE sections USING fts5"
            "(title, heading_path, text, date UNINDEXED, date_from UNINDEXED,"
            " folder UNINDEXED, path UNINDEXED, line UNINDEXED,"
            " tokenize='porter unicode61')"
        )
        database.execute(
            "INSERT INTO sections VALUES ('Old', '', 'An old jar.', '2020-01-01',"
            " 'file name', ?, 'old.md', 1)",
            (str(self.notes),),
        )
        database.commit()
        database.close()
        self.assertEqual(self.only("jar")["path"], "spare-key.md")

    def test_an_index_of_another_version_is_made_again(self):
        samples = {note.name for note in self.notes.glob("*.md")}
        self.assertEqual(self.reads("jar"), samples)
        self.assertEqual(self.reads("jar", NEW_VERSION), samples)
        self.assertEqual(self.reads("jar", NEW_VERSION), set())


class StoppedTest(IndexTest):
    def kill_at_each_call(self, saved):
        """Kill a search at each of its calls, then search again."""
        expected = self.on_a_new_index("kumquat")
        self.assertTrue(expected)
        index = self.base / "index"
        for number in itertools.count(1):
            shutil.rmtree(index, ignore_errors=True)
            if saved:
                shutil.copytree(saved, index)
            process = self.start("kumquat", KILL, KILL_AT=number)
            _, messages = process.communicate(timeout=60)
            if process.returncode != -signal.SIGKILL:
                break
            with self.subTest(killed_at=number):
                self.assertEqual(self.results("kumquat"), expected)
        # The last one ran to its end.
        self.assertEqual(process.returncode, 0, messages)
        self.assertGreater(number, 3, "the searches were not stopped halfway")

    def test_after_a_stop_in_the_first_index_the_next_search_is_right(self):
        self.add_note("fruit.md", "# Fruit\n\nA kumquat.\n\n## More\n\nKumquats.\n")
        self.kill_at_each_call(None)

    def test_after_a_stop_in_an_update_the_next_search_is_right(self):
        self.change_notes()
        saved = self.base / "saved-index"
        shutil.copytree(self.base / "index", saved)
        self.kill_at_each_call(saved)


class AtOnceTest(IndexTest):
    def test_searches_at_once_give_the_same_results(self):
        for number in range(200):
            self.add_note(f"fruit-{number}.md", f"# Bowl {number}\n\nA kumquat.\n")
        expected = self.on_a_new_index("kumquat")
        for state in ("no index", "changed notes", "damaged index"):
            with self.subTest(state):
                if state == "changed notes":
                    self.add_note("fruit-0.md", "Kumquat, kumquat, kumquat.\n")
                    (self.notes / "fruit-1.md").unlink()
                    expected = self.on_a_new_index("kumquat")
                elif state == "damaged index":
                    self.index_file().write_bytes(b"damaged")
                started = [self.start("kumquat") for _ in range(4)]
                for process in started:
                    self.assertEqual(self.finish(process)[0], expected)

    def test_a_search_waits_for_a_long_update_of_another_one(self):
        self.change_notes()
        expected = self.on_a_new_index("kumquat")
        paused, go = self.base / "paused", self.base / "go"
        first = self.start("kumquat", PAUSE, PAUSED=paused, GO=go)
        end = time.monotonic() + 30
        while not paused.exists() and first.poll() is None and time.monotonic() < end:
            time.sleep(0.02)
        self.assertTrue(paused.exists(), "the update has no transaction")
        second = self.start("kumquat")
        # SQLite itself stops waiting after 5 seconds.
        try:
            second.wait(timeout=6.5)
        except subprocess.TimeoutExpired:
            pass
        go.touch()
        self.assertEqual(self.finish(second)[0], expected)
        self.assertEqual(self.finish(first)[0], expected)

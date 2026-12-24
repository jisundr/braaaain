"""T7: search by meaning, joined with the keywords, with the stand-in model.

The data of the search by meaning is a copy too: after a change, a stop, damage or
another model, a search gives the same as with a new index.
"""

import random
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import unittest
from unittest import mock

from braaaain.search import index, meaning, vectors
from braaaain.search.join import join
from tests.test_models import OFF, ROOT, STAND_IN, THIRSTY, StandInTest
from tests.test_search import SPARE_KEY, WATERING, checksums

FILLER = "stone "


class MeaningTest(StandInTest):
    def setUp(self):
        super().setUp()
        self.download()

    def new_index(self, question):
        """The results with no index and no vectors from before, and the same model."""
        kept = self.base / "kept"
        self.index.rename(kept)
        self.index.mkdir()
        shutil.copytree(kept / "models", self.index / "models")
        try:
            return self.search(question)[0]
        finally:
            shutil.rmtree(self.index)
            kept.rename(self.index)

    def assert_as_new(self, *questions):
        for question in questions:
            results, _ = self.search(question)
            self.assertTrue(results)
            self.assertEqual(results, self.new_index(question))

    def vectors_file(self):
        return self.index / "vectors.sqlite"


class FindTest(MeaningTest):
    def test_a_section_with_no_shared_word_is_found_only_with_the_meaning(self):
        """R8, with the stand-in. The real model is in `real_model.py`."""
        results, messages = self.search(THIRSTY)
        self.assertIn(WATERING, " ".join(result["text"] for result in results))
        self.assertNotIn(OFF, messages)
        self.assertEqual(self.search(THIRSTY, STAND_IN_FAULT="1")[0], [])

    def test_a_long_section_is_found_by_its_end(self):
        self.add_note("long.md", f"# Walls\n\n{FILLER * 2000}\n\nThe damson is behind it.\n")
        results, _ = self.search("plum")
        self.assertEqual(results[0]["path"], "long.md")
        places = [(result["path"], result["line"]) for result in results]
        self.assertEqual(len(set(places)), len(places))

    def test_a_section_from_only_one_list_can_win(self):
        # 60 sections are in both lists, and only their meaning finds the right one.
        for number in range(60):
            self.add_note(f"many-{number}.md", f"A ladder and tool{number} for the wall.\n")
        self.add_note("one.md", "Damson.\n")
        results, _ = self.search("plum ladder")
        self.assertIn("one.md", [result["path"] for result in results])
        self.add_note("two.md", "Kumquat.\n")
        self.assertIn("two.md", self.paths("kumquat"))

    def test_a_question_with_no_word_gives_nothing(self):
        for question in ("", "?!", " "):
            self.assertEqual(self.search(question)[0], [])

    def test_a_question_with_a_wrong_byte_gives_results(self):
        self.assertIn("spare-key.md", self.paths("jar \udcff"))

    def test_the_data_of_an_embedded_image_is_not_read(self):
        image = "data:image/png;base64," + "iVBORw0KGgo/" * 5000 + "=="
        self.add_note("image.md", f"# Photo\n\n![]({image})\n\nA damson.\n")
        self.assertEqual(self.paths("plum")[0], "image.md")
        texts = [text for text in self.logged("text") if "Photo" in text]
        self.assertEqual(len(texts), 1)
        self.assertNotIn("iVBOR", texts[0])
        self.assertIn("A damson.", texts[0])

    def test_no_notes_give_no_results(self):
        for file in self.notes.iterdir():
            file.unlink()
        results, messages = self.search("jar")
        self.assertEqual(results, [])
        self.assertIn("no notes", messages)

    def test_a_model_that_does_not_start_gives_keyword_results(self):
        results, messages = self.search("jar", STAND_IN_FAULT="1")
        self.assertIn(SPARE_KEY, results[0]["text"])
        self.assertEqual(messages.count(OFF), 1)

    def test_the_notes_stay_as_they_are(self):
        before = checksums(self.samples)
        self.search(THIRSTY)
        self.assertEqual(checksums(self.samples), before)


class PartsTest(unittest.TestCase):
    def parts(self, text, tokens=1000, title="T", path="P"):
        self.fits = lambda text: len(text.split()) + len(text) // 20 <= tokens
        found = list(meaning.parts(title, path, text, self.fits))
        self.assertTrue(all(map(self.fits, found)))
        return found

    def test_a_short_section_is_1_part_with_its_title_and_path(self):
        for count in (0, 1, 300):
            words = " ".join(f"w{n}" for n in range(count))
            self.assertEqual(self.parts(words), [f"T\nP\n\n{words}"])

    def test_image_data_with_a_parameter_or_line_breaks_is_left_out(self):
        line = "iVBORw0KGgo/" * 6
        for start in ("data:image/png;base64,", "data:image/svg+xml;charset=utf-8;base64,"):
            for data in (line * 50, "\n".join([line] * 50)):
                with self.subTest(start, broken="\n" in data):
                    parts = self.parts(f"One ![]({start}{data}) and two words after.")
                    self.assertEqual(parts, ["T\nP\n\nOne ![]() and two words after."])

    def test_a_part_has_300_words_and_40_are_from_the_part_before(self):
        words = [f"w{n}" for n in range(700)]
        parts = [part.split()[2:] for part in self.parts(" ".join(words))]
        self.assertEqual(parts, [words[:300], words[260:560], words[520:]])
        parts = [part.split()[2:] for part in self.parts(" ".join(words[:301]))]
        self.assertEqual(parts, [words[:300], words[260:301]])

    def test_a_part_that_is_too_long_is_cut_in_half_and_loses_nothing(self):
        words = [f"w{n}" for n in range(300)]
        parts = [part.split()[2:] for part in self.parts(" ".join(words), tokens=200)]
        self.assertGreater(len(parts), 1)
        self.assertEqual(sum(parts, []), words)

    def test_text_with_no_spaces_loses_nothing(self):
        text = "".join(chr(0x4E00 + n) for n in range(9000))
        parts = [part.split()[2] for part in self.parts(text, tokens=100)]
        self.assertEqual("".join(parts), text)

    def test_a_very_long_title_leaves_room_for_the_text(self):
        parts = self.parts("the end", tokens=110, title="long " * 1000)
        self.assertTrue(parts[-1].endswith("end"))


class JoinTest(unittest.TestCase):
    def join(self, *lists):
        rows = [[{"folder": "", "path": x, "line": 1} for x in found] for found in lists]
        return [row["path"] for row in join(rows)]

    def test_the_numbers_are_those_of_qmd(self):
        # First in 1 list: 1/61 + 0.05. Fourth in both: 2/64, less than third in 1 list.
        self.assertEqual(self.join("abcx", "defx"), list("adbecfx"))
        # 1 bonus per section, for its best place: a has 1/61 + 1/62 + 0.05.
        self.assertEqual(self.join("ab", "ca"), list("acb"))

    def test_without_a_bonus_both_lists_count_more_than_one(self):
        one, other = [f"a{n}" for n in range(50)], [f"b{n}" for n in range(50)]
        one[49] = other[49] = "x"
        self.assertEqual(self.join(one, other)[6], "x")

    def test_equal_sections_have_a_fixed_order(self):
        self.assertEqual(self.join("b", "a"), ["a", "b"])
        self.assertEqual(self.join("a", "b"), ["a", "b"])

    def test_only_the_first_50_of_a_list_count(self):
        self.assertEqual(len(self.join([f"{n:03}" for n in range(60)], [])), 50)


class CurrentTest(MeaningTest):
    def test_only_changed_sections_get_a_new_vector(self):
        self.search(THIRSTY)
        self.assertEqual(len(self.logged("text")), 10)  # 9 sections and the question.
        self.search(THIRSTY)
        self.assertEqual(self.logged("text"), [f"question: {THIRSTY}"])
        note = self.notes / "bread.md"
        text = note.read_text(encoding="utf-8")
        note.write_text(text.replace("take the lid off", "drop the damson in"), encoding="utf-8")
        self.assertEqual(self.paths("plum")[0], "bread.md")
        [part, _] = self.logged("text")
        self.assertIn("damson", part)
        note.unlink()
        self.assertNotIn("bread.md", self.paths("plum"))
        with sqlite3.connect(self.vectors_file()) as database:
            self.assertEqual(database.execute("SELECT count(*) FROM vectors").fetchone(), (6,))
        database.close()

    def test_copies_of_a_section_are_both_found_and_stay_when_one_goes(self):
        for name in ("a.md", "b.md"):
            self.add_note(name, "# Fruit\n\nA damson.\n")
        self.assertEqual(self.paths("plum")[:2], ["a.md", "b.md"])
        (self.notes / "a.md").unlink()
        self.assertEqual(self.paths("plum")[0], "b.md")
        self.assertEqual(len(self.logged("text")), 1)

    def test_many_changes_give_the_same_as_a_new_index(self):
        chance = random.Random(3)
        words = "damson plum door doorway water drink stone wall ladder".split()
        for turn in range(5):
            for _ in range(4):
                file = self.notes / f"n{chance.randrange(6)}.md"
                if file.exists() and chance.random() < 0.3:
                    file.unlink()
                else:
                    text = " ".join(chance.choices(words, k=chance.choice((3, 5, 900))))
                    file.write_text(f"# {chance.choice(words)}\n\n{text}\n", encoding="utf-8")
            self.assert_as_new("thirsty damson", "doorway ladder")

    def test_a_stopped_first_index_goes_on_where_it_was(self):
        for number in range(100):
            self.add_note(f"n{number}.md", f"Item{number} and a stone.\n")
        run = subprocess.run(
            [sys.executable, "-S", STAND_IN, "search", self.settings, "plum"],
            cwd=ROOT,
            env=self.environment({"STAND_IN_STOP": "80"}),
            capture_output=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, -9)
        self.search("plum")
        # 109 sections and the question; 64 were saved, in groups of 32.
        self.assertEqual(len(self.logged("text")), 109 - 64 + 1)
        self.assert_as_new("item7 plum")

    def test_2_searches_at_once_give_the_same(self):
        runs = [
            subprocess.Popen(
                [sys.executable, "-S", STAND_IN, "search", self.settings, THIRSTY],
                cwd=ROOT,
                env=self.environment({}),
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            for _ in range(3)
        ]
        shown = {run.communicate(timeout=60)[0] for run in runs}
        self.assertEqual([run.returncode for run in runs], [0] * 3)
        self.assertEqual(len(shown), 1)
        self.assertIn(WATERING, shown.pop().decode())
        self.assertEqual(len(self.logged("text")), 12)  # Not 9 for each.


class StopTest(MeaningTest):
    def test_ctrl_c_gives_a_short_message(self):
        for number in range(3000):
            self.add_note(f"n{number}.md", f"Item{number}.\n")
        self.log.unlink(missing_ok=True)
        run = subprocess.Popen(
            [sys.executable, "-S", STAND_IN, "search", self.settings, "plum"],
            cwd=ROOT,
            env=self.environment({}),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            # A shell can start the tests with Ctrl-C turned off.
            preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL),
        )
        while not self.logged_any() and run.poll() is None:
            time.sleep(0.01)
        run.send_signal(signal.SIGINT)
        output, messages = run.communicate(timeout=60)
        self.assertEqual((run.returncode, output), (130, ""))
        self.assertNotIn("Traceback", messages)
        self.assertIn("stopped", messages)

    def logged_any(self):
        return self.log.exists() and self.log.stat().st_size > 0


class DamageTest(MeaningTest):
    def test_a_name_that_is_no_text_makes_the_file_again(self):
        expected = self.search(THIRSTY)[0]
        right = self.vectors_file().read_bytes()
        self.assertIn(b"small-a small-a-v1", right)
        self.vectors_file().write_bytes(right.replace(b"small-a small", b"\xffmall-a small"))
        results, messages = self.search(THIRSTY)
        self.assertEqual(results, expected)
        self.assertIn("damaged", messages)

    def test_a_changed_vector_is_not_used(self):
        expected = self.search(THIRSTY)[0]
        with sqlite3.connect(self.vectors_file()) as database:
            database.execute("UPDATE vectors SET vectors = zeroblob(length(vectors))")
        database.close()
        self.assertEqual(self.search(THIRSTY)[0], expected)
        self.assertEqual(len(self.logged("text")), 10)

    def test_an_old_journal_goes_with_the_file(self):
        self.search(THIRSTY)
        journal = self.vectors_file().with_name("vectors.sqlite-journal")
        journal.write_bytes(b"old")
        vectors.delete(self.vectors_file())
        self.assertFalse(journal.exists() or self.vectors_file().exists())

    def test_a_file_that_cannot_be_written_gives_keyword_results(self):
        self.search(THIRSTY)
        self.add_note("fruit.md", "A kumquat.\n")
        self.vectors_file().chmod(0o444)
        results, messages = self.search("kumquat")
        self.assertEqual([result["path"] for result in results], ["fruit.md"])
        self.assertEqual(messages.count(OFF), 1)

    def test_a_damaged_file_gives_the_same_as_a_new_one(self):
        for number in range(12):
            self.add_note(f"n{number}.md", f"Item{number} and a stone.\n")
        expected = self.search(THIRSTY)[0]
        right = self.vectors_file().read_bytes()
        size = len(right)
        damaged = {
            "empty": b"",
            "other": b"not a database" * 500,
            "half": right[: size // 2],
            "no header": bytes(100) + right[100:],
        }
        chance = random.Random(5)
        for number in range(20):
            # The first page has the tables, the others the vectors.
            start = chance.randrange(4096) if number % 2 else chance.randrange(size - 64)
            wrong = bytes(chance.randrange(256) for _ in range(64))
            damaged[f"bytes {start}"] = right[:start] + wrong + right[start + 64 :]
        for name, content in damaged.items():
            with self.subTest(name):
                self.vectors_file().write_bytes(content)
                self.assertEqual(self.search(THIRSTY)[0], expected)
                self.assertEqual(self.search(THIRSTY)[0], expected)
                self.assertEqual(self.logged("text"), [f"question: {THIRSTY}"])


class ModelTest(MeaningTest):
    def test_another_model_makes_its_own_data(self):
        first = self.search(THIRSTY)[0]
        self.write_settings('model = "small-b"\n')
        # The other model is not here, so the data of the first is not used for it.
        results, messages = self.search(THIRSTY)
        self.assertEqual(results, [])
        self.assertRegex(messages, rf"{OFF}.*small-b")
        self.download()
        results, messages = self.search(THIRSTY)
        self.assertIn("another model", messages)
        self.assertEqual(results[0], first[0])
        self.assertEqual(len(self.logged("text")), 10)
        self.assert_as_new(THIRSTY, "doorway")


class MadeWithTest(unittest.TestCase):
    def test_another_revision_or_way_of_cutting_is_another_file(self):
        def name(**changes):
            model = mock.Mock(**{"name": "m", "revision": "1"} | changes)
            model.name = "m"
            engine = mock.Mock(model=model)
            with mock.patch.object(meaning.Meaning, "current", return_value={}):
                return meaning.Meaning(None, None, engine).made_with

        first = name()
        self.assertNotEqual(name(revision="2"), first)
        with mock.patch.object(meaning, "CUT", 99):
            self.assertNotEqual(name(), first)

    def test_equal_sections_are_ordered_by_place_before_the_limit(self):
        database = sqlite3.connect(":memory:")
        self.addCleanup(database.close)
        index.create(database)
        for number, path in enumerate(["c", "b", "a"]):
            row = ("t", "", path, "2026-01-01", "", 0, "", path, 1)
            database.execute(
                "INSERT INTO sections (rowid, title, heading_path, text, date, date_from,"
                " changed, folder, path, line) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (number, *row),
            )
            database.execute("INSERT INTO keys VALUES (?, ?)", (number, bytes([number])))
        engine = mock.Mock()
        engine.scores.return_value = [0.5, 0.5, 0.5]
        found = {bytes([number]): b"" for number in range(3)}
        with mock.patch.object(meaning.Meaning, "current", return_value=found):
            step = meaning.Meaning(database, None, engine)
        self.assertEqual([row["path"] for row in step.search("x", 1)], ["a"])


class SeparateTest(unittest.TestCase):
    def test_the_steps_do_not_import_each_other(self):
        """C9: a step can be dropped alone."""
        steps = {"keywords", "meaning", "vectors", "join", "steps", "second_look"}
        folder = ROOT / "braaaain" / "search"
        allowed = {"keywords": set(), "join": set(), "vectors": set(), "second_look": set()}
        allowed["meaning"] = {"vectors"}
        for name, may in allowed.items():
            text = (folder / f"{name}.py").read_text(encoding="utf-8")
            lines = " ".join(re.findall(r"^\s*(?:from|import) .*", text, re.M))
            found = set(re.findall(r"\w+", lines))
            self.assertEqual(found & steps, may, name)


if __name__ == "__main__":
    unittest.main()

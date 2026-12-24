"""T6: the models: 1 question, a download after a yes, and the checks of the files.

`fixtures/stand_in.py` has 2 made-up models and serves their files, so no test needs a
package or the network. A terminal is a real one, made by the system.
"""

import contextlib
import io
import json
import os
import pty
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from braaaain.search import models, runner
from tests.test_search import OFFLINE, ROOT, SPARE_KEY, WATERING, checksums

STAND_IN = ROOT / "tests" / "fixtures" / "stand_in.py"
OFF = "search by meaning is off"
SECOND_OFF = "the second look is off"
FILES = 5  # 2 of the model for search by meaning, and 3 of the one of the second look.
# Only its meaning is in the notes: no word of it is there.
THIRSTY = "thirsty"


class StandInTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.samples = self.base / "samples"
        shutil.copytree(
            ROOT / "samples", self.samples, ignore=shutil.ignore_patterns("results")
        )
        self.notes = self.samples / "notes"
        self.index = self.base / "index"
        self.log = self.base / "log"
        self.settings = self.samples / "test-settings.toml"
        self.write_settings()

    def write_settings(self, extra="", index="../index"):
        self.settings.write_text(
            'notes = ["notes"]\nquestions = "questions.jsonl"\noutput = "results"\n'
            'methods = ["keyword", "search-1", "search-2"]\n'
            f"[search]\nfolder = {json.dumps(str(index))}\n{extra}",
            encoding="utf-8",
        )

    def add_note(self, name, text):
        (self.notes / name).parent.mkdir(parents=True, exist_ok=True)
        (self.notes / name).write_text(text, encoding="utf-8")

    def environment(self, variables):
        kept = {k: v for k, v in os.environ.items() if not k.startswith(("PYTHON", "XDG_"))}
        kept.update(HOME=str(self.base), PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")
        return kept | {"STAND_IN_LOG": str(self.log)} | variables

    def run_tool(self, *arguments, code=0, **variables):
        """Run the tool with no terminal, with only the log lines of this run."""
        self.log.unlink(missing_ok=True)
        run = subprocess.run(
            [sys.executable, "-S", str(STAND_IN), *map(str, arguments)],
            cwd=ROOT,
            env=self.environment(variables),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=60,
        )
        self.assertNotIn("Traceback", run.stderr)
        self.assertEqual(run.returncode, code, run.stderr)
        return run

    def search(self, question, **variables):
        """Return (the results, the messages)."""
        run = self.run_tool("search", self.settings, question, "--json", **variables)
        return json.loads(run.stdout), run.stderr

    def paths(self, question):
        return [result["path"] for result in self.search(question)[0]]

    def download(self):
        self.run_tool("download", self.settings)

    def logged(self, kind):
        if not self.log.exists():
            return []
        lines = map(json.loads, self.log.read_text(encoding="utf-8").splitlines())
        return [line[kind] for line in lines if kind in line]

    def in_terminal(self, *arguments, answer=None, code=("-S", str(STAND_IN)), **variables):
        """Run the tool in a terminal. Return all that it shows, results too."""
        self.log.unlink(missing_ok=True)
        ours, its = pty.openpty()
        process = subprocess.Popen(
            [sys.executable, *code, *map(str, arguments)],
            cwd=ROOT,
            env=self.environment(variables),
            stdin=its,
            stdout=its,
            stderr=its,
            close_fds=True,
        )
        os.close(its)
        shown, end, answered = b"", time.monotonic() + 30, False
        try:
            while time.monotonic() < end:
                if not select.select([ours], [], [], 0.1)[0]:
                    continue
                try:
                    block = os.read(ours, 65536)
                except OSError:  # Linux: the other end is closed.
                    break
                if not block:
                    break
                shown += block
                if b"[y/N]" in shown and not answered:
                    self.assertIsNotNone(answer, "the tool asks")
                    os.write(ours, answer.encode() + b"\n")
                    answered = True
        finally:
            process.kill() if time.monotonic() >= end else None
            code = process.wait(10)
            os.close(ours)
        self.assertEqual(code, 0, shown)
        self.assertNotIn(b"Traceback", shown)
        return shown.decode()


class AskTest(StandInTest):
    """AC10"""

    def test_with_no_terminal_it_does_not_ask_or_download(self):
        results, messages = self.search("jar")
        self.assertIn(SPARE_KEY, results[0]["text"])
        self.assertEqual(messages.count(OFF), 1)
        self.assertNotIn("[y/N]", messages)
        self.assertIn("python3 -m braaaain download", messages)
        self.assertEqual(self.logged("url"), [])

    def test_after_a_no_it_does_not_ask_again(self):
        shown = self.in_terminal("search", self.settings, "jar", answer="n")
        self.assertRegex(shown, r"small-a and judge, \d+ MB")
        self.assertIn(OFF, shown)
        self.assertIn(SPARE_KEY, shown)
        self.assertEqual(self.logged("url"), [])
        shown = self.in_terminal("search", self.settings, "jar")
        self.assertIn(SPARE_KEY, shown)
        self.assertEqual(self.logged("url"), [])
        # The command downloads after a no.
        self.download()
        self.assertEqual(len(self.logged("url")), FILES)
        self.assertNotIn(OFF, self.in_terminal("search", self.settings, THIRSTY))

    def test_only_a_yes_is_a_yes(self):
        for answer in ("", "maybe", "no"):
            with self.subTest(answer):
                shutil.rmtree(self.index, ignore_errors=True)
                self.assertIn(OFF, self.in_terminal("search", self.settings, "jar", answer=answer))
                self.assertEqual(self.logged("url"), [])

    def test_after_a_yes_it_downloads_and_searches_by_meaning(self):
        before = checksums(self.samples)
        shown = self.in_terminal("search", self.settings, THIRSTY, answer="y")
        self.assertEqual(shown.count("[y/N]"), 1)
        self.assertNotIn(OFF, shown)
        self.assertIn(WATERING, shown)
        self.assertEqual(len(self.logged("url")), FILES)
        shown = self.in_terminal("search", self.settings, THIRSTY)
        self.assertIn(WATERING, shown)
        self.assertEqual(self.logged("url"), [])
        self.assertEqual(checksums(self.samples), before)

    def test_1_question_is_for_all_models_with_the_total_size(self):
        one, other = (
            models.Model(name, name, "v1", *[models.File("f", 4_000_000, "")] * 2, "", 1)
            for name in ("one", "other")
        )
        folder = self.base / "models"
        terminal = mock.Mock(**{"isatty.return_value": True, "readline.return_value": "no\n"})
        shown = io.StringIO()
        shown.isatty = lambda: True
        with mock.patch("sys.stdin", terminal), contextlib.redirect_stderr(shown):
            for _ in range(2):
                with self.assertRaises(models.Off):
                    models.get(folder, [one, other], may_ask=True)
        self.assertEqual(shown.getvalue().count("[y/N]"), 1)
        self.assertIn("one and other, 16 MB", shown.getvalue())


class DownloadTest(StandInTest):
    def test_the_command_downloads_a_fixed_version_once(self):
        run = self.run_tool("download", self.settings)
        self.assertIn("small-a", run.stdout)
        self.assertEqual(
            self.logged("url"),
            [
                f"https://huggingface.co/made-up/{name}/resolve/{name}-v1/{path}"
                for name, path in (
                    ("small-a", "onnx/network.onnx"),
                    ("small-a", "tokenizer.json"),
                    ("judge", "onnx/judge.onnx"),
                    ("judge", "tokenizer.json"),
                    ("judge", "last/layer.safetensors"),
                )
            ],
        )
        self.run_tool("download", self.settings)
        self.assertEqual(self.logged("url"), [])
        self.assertEqual(self.index.stat().st_mode & 0o777, 0o700)

    def test_a_download_that_goes_wrong_is_never_used(self):
        for fault in ("off", "short", "wrong", "long"):
            with self.subTest(fault):
                self.run_tool("download", self.settings, code=1, STAND_IN_NET=fault)
                self.assertEqual(
                    [file.name for file in self.index.rglob("*") if file.is_file()], ["lock"]
                )
                results, messages = self.search("jar")
                self.assertIn(SPARE_KEY, results[0]["text"])
                self.assertEqual(messages.count(OFF), 1)
                shutil.rmtree(self.index)
                shown = self.in_terminal(
                    "search", self.settings, "jar", answer="y", STAND_IN_NET=fault
                )
                self.assertIn(SPARE_KEY, shown)
                self.assertEqual(shown.count(OFF), 1)
                shutil.rmtree(self.index)

    def test_2_downloads_at_once_take_each_file_once(self):
        command = [sys.executable, "-S", STAND_IN, "download", self.settings]
        runs = [
            subprocess.Popen(
                command, cwd=ROOT, env=self.environment({}), stdout=subprocess.DEVNULL
            )
            for _ in range(3)
        ]
        self.assertEqual([run.wait(60) for run in runs], [0] * 3)
        self.assertEqual(len(self.logged("url")), FILES)

    def test_a_part_of_a_stopped_download_is_not_used(self):
        self.download()
        [file] = self.index.rglob("network.onnx")
        file.rename(file.with_name("network.onnx.part"))
        self.assertIn(OFF, self.search("jar")[1])
        self.download()
        self.assertEqual(len(self.logged("url")), 1)
        self.assertEqual(list(self.index.rglob("*.part")), [])

    def test_a_changed_model_file_is_not_used(self):
        self.download()
        for file in self.index.rglob("*.*"):
            if file.is_file():
                with self.subTest(file.name):
                    right = file.read_bytes()
                    file.write_bytes(right[:-1] + b"?")
                    results, messages = self.search("jar")
                    self.assertIn(SPARE_KEY, results[0]["text"])
                    judge = "judge-" in str(file)
                    self.assertEqual(messages.count(SECOND_OFF if judge else OFF), 1)
                    self.assertEqual(messages.count(" off"), 1)
                    self.download()
                    self.assertEqual(file.read_bytes(), right)

    def test_an_unsafe_folder_stops_before_any_download(self):
        elsewhere = self.base / "elsewhere"
        elsewhere.mkdir()
        (elsewhere / "models").symlink_to(self.notes)
        for index in ("notes/index", elsewhere, ROOT / "index"):
            with self.subTest(str(index).replace(str(self.base), "")):
                self.write_settings(index=index)
                before = checksums(self.base)
                for command in (["download"], ["search"]):
                    asked = ["jar"] if command == ["search"] else []
                    run = self.run_tool(*command, self.settings, *asked, code=1)
                    self.assertIn("folder is in", run.stderr)
                    self.assertEqual(self.logged("url"), [])
                self.assertEqual(checksums(self.base), before)
                self.assertFalse((ROOT / "index").exists())


class SettingsTest(StandInTest):
    def test_an_unknown_model_stops(self):
        self.write_settings('model = "big"\n')
        run = self.run_tool("search", self.settings, "jar", code=1)
        self.assertRegex(run.stderr, r"^stop: .*big.*small-a, small-b\n$")

    def test_2_settings_files_use_their_own_model_and_folder(self):
        """AC3"""
        for name, index in (("small-a", "../index"), ("small-b", "../other")):
            self.write_settings(f'model = "{name}"\n', index)
            self.run_tool("download", self.settings)
            self.assertEqual(
                [name in url for url in self.logged("url")], [True] * 2 + [False] * 3
            )
            self.assertIn("balcony-garden.md", self.paths(THIRSTY))
            [folder] = (self.samples / index / "models").glob("small-*")
            self.assertTrue(folder.name.startswith(name))


class PackageTest(StandInTest):
    def test_with_no_package_it_does_not_ask_and_says_how_to_install(self):
        shown = self.in_terminal(
            "search", self.settings, "jar", code=("-S", "-c", OFFLINE)
        )
        self.assertIn(SPARE_KEY, shown)
        self.assertEqual(shown.count(OFF), 1)
        self.assertIn("pip install", shown)

    def test_another_version_of_a_package_is_not_used(self):
        right = dict(runner.PACKAGES)
        with mock.patch("importlib.metadata.version", right.get):
            runner.check_packages()
        for name in right:
            with self.subTest(name):
                versions = right | {name: "1.99.0"}
                with mock.patch("importlib.metadata.version", versions.get):
                    with self.assertRaisesRegex(models.Off, f"{name} is 1.99.0"):
                        runner.check_packages()

    def test_the_versions_are_those_of_the_speed_test(self):
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        extra = project["project"]["optional-dependencies"]["meaning"]
        for name, version in runner.PACKAGES.items():
            self.assertIn(f"{name}=={version}", extra)
        measured = ROOT / "docs" / "tasks" / "2026-12-24-note-search" / "SPEED.md"
        text = measured.read_text(encoding="utf-8")
        self.assertEqual(list(models.MEANING), ["snowflake-arctic-embed-s"])
        [model] = models.MEANING.values()
        self.assertIn(f"`{model.source}` at `{model.revision}`", text)
        second = models.SECOND_LOOK
        self.assertIn(f"`{second.source}` at `{second.revision}`", text)
        self.assertEqual((len(second.files), second.before_question), (5, ""))
        for file in (*model.files, *second.files):
            self.assertIn(f"`{file.path}`: `{file.sha256}`", text)
        self.assertIn(f"the text `{model.before_question}` in front", text)
        self.assertTrue(re.search(r"onnxruntime 1\.28\.0, tokenizers 0\.23\.3", text))


if __name__ == "__main__":
    unittest.main()

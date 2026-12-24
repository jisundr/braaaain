"""T8: one command in the README scores the samples on a fresh clone.

The command is the one line in the README's code blocks that names `samples/`.
It is read from this folder's README and runs in a new clone, so a file that is
not committed is missing there. It runs with an empty home folder, no API key,
no network, and only `python3` and the system's own commands.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Python loads this file at each start. It logs the start, then blocks the network.
OFFLINE = """
import os, sys

with open(os.environ["PYTHON_LOG"], "a") as log:
    log.write("started\\n")

def no_network(event, args):
    if event.startswith("socket."):
        raise OSError("network call in an offline test: " + event)

sys.addaudithook(no_network)
"""


def code_lines(text):
    """Return the lines in the fenced code blocks, without a `$ ` prompt."""
    blocks = re.findall(r"^```[^\n]*\n(.*?)^```", text, re.MULTILINE | re.DOTALL)
    lines = [line.strip().removeprefix("$ ") for block in blocks for line in block.splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


class ReadmeTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()

    def sample_command(self):
        text = (ROOT / "README.md").read_text(encoding="utf-8")
        commands = [line for line in code_lines(text) if "samples/" in line]
        self.assertEqual(
            len(commands), 1, f"the README needs one command for the samples: {commands}"
        )
        return commands[0]

    def clone(self):
        """Clone the last commit of this repo to a temporary folder."""
        clone = self.base / "clone"
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        run = subprocess.run(
            ["git", "clone", "--quiet", str(ROOT), str(clone)],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        return clone

    def environment(self):
        """A new user's environment: nothing set, installed or signed in."""
        for name in ("bin", "home", "site"):
            (self.base / name).mkdir()
        python = self.base / "bin" / "python3"
        python.write_text(f'#!/bin/sh\nexec "{sys.executable}" "$@"\n', encoding="utf-8")
        python.chmod(0o755)
        (self.base / "site" / "sitecustomize.py").write_text(OFFLINE, encoding="utf-8")
        return {
            "PATH": f"{self.base / 'bin'}:/usr/bin:/bin",
            "HOME": str(self.base / "home"),
            "PYTHONPATH": str(self.base / "site"),
            "PYTHON_LOG": str(self.base / "python.log"),
        }

    def test_the_command_prints_a_keyword_score_on_a_fresh_clone(self):
        command = self.sample_command()
        run = subprocess.run(
            command,
            shell=True,
            cwd=self.clone(),
            env=self.environment(),
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertTrue(
            (self.base / "python.log").exists(), "the network block was not loaded"
        )

        rows = [cells(line) for line in run.stdout.splitlines() if "|" in line]
        headers = [row for row in rows if row[0] == "Method"]
        keyword = [row for row in rows if row[0] == "Keyword"]
        self.assertEqual(len(headers), 1, run.stdout)
        self.assertEqual(len(keyword), 1, run.stdout)
        for column in ("As asked", "With topic"):
            with self.subTest(column=column):
                score = keyword[0][headers[0].index(column)]
                match = re.fullmatch(r"(\d+) of (\d+) \(\d+%\)", score)
                self.assertIsNotNone(match, f"not a score: {score!r}")
                self.assertGreater(int(match[1]), 0)


if __name__ == "__main__":
    unittest.main()

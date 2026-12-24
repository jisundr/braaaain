"""T1: `python3 -m braaaain <settings file>` scores the samples by keyword, offline.

Each test runs on a temporary copy of `samples/`, so paths in `settings.toml`
are relative to the settings file and no run writes in this repo. The questions
are in `samples/questions.jsonl`.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Runs the command like `python3 -m braaaain`, but each network call raises an error.
OFFLINE = """
import runpy, sys

def no_network(event, args):
    if event.startswith("socket."):
        raise OSError("network call in an offline test: " + event)

sys.addaudithook(no_network)
runpy.run_module("braaaain", run_name="__main__", alter_sys=True)
"""


def cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


class SamplesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.samples = Path(folder.name) / "samples"
        shutil.copytree(ROOT / "samples", self.samples)

    def keyword_score(self):
        """Run the tool and return (found, scored) from Keyword, "As asked"."""
        run = subprocess.run(
            [sys.executable, "-c", OFFLINE, str(self.samples / "settings.toml")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(run.returncode, 0, run.stderr)
        rows = [cells(line) for line in run.stdout.splitlines() if "|" in line]
        headers = [row for row in rows if row[0] == "Method"]
        keyword = [row for row in rows if row[0] == "Keyword"]
        self.assertEqual(len(headers), 1, run.stdout)
        self.assertEqual(len(keyword), 1, run.stdout)
        self.assertIn("As asked", headers[0])
        score = keyword[0][headers[0].index("As asked")]
        match = re.fullmatch(r"(\d+) of (\d+) \((\d+)%\)", score)
        self.assertIsNotNone(match, f"not a score: {score!r}")
        found, scored, percent = map(int, match.groups())
        self.assertGreater(scored, 0)
        self.assertAlmostEqual(percent, 100 * found / scored, delta=0.5)
        return found, scored

    def test_keyword_finds_a_sample_answer_with_the_network_off(self):
        found, _ = self.keyword_score()
        self.assertGreaterEqual(found, 1)

    def test_words_that_are_not_in_the_notes_find_nothing(self):
        _, scored = self.keyword_score()
        path = self.samples / "questions.jsonl"
        lines = path.read_text(encoding="utf-8").splitlines()
        questions = [json.loads(line) for line in lines if line.strip()]
        for question in questions:
            question["question"] = "zzqxv wwqzk"
        path.write_text(
            "".join(json.dumps(question) + "\n" for question in questions),
            encoding="utf-8",
        )
        self.assertEqual(self.keyword_score(), (0, scored))


if __name__ == "__main__":
    unittest.main()

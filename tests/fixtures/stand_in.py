"""Runs `python3 -m braaaain` with 2 made-up models, no package and no network.

The stand-in gives words with 1 meaning (a group below) the same number, so texts with
no shared word can be close. A model that is not the one of the settings gives other
numbers. It serves the model files itself. Environment:

    STAND_IN_LOG    a line of JSON for each opened URL and each text that got a vector
    STAND_IN_NET    "off", "short", "wrong" or "long": how a download goes wrong
    STAND_IN_STOP   kill the tool after so many vectors
    STAND_IN_FAULT  the model does not start
"""

import array
import hashlib
import io
import json
import math
import os
import re
import runpy
import signal
import sys
import zlib
from pathlib import Path

sys.path.insert(0, os.getcwd())

from braaaain.search import keywords, models, runner  # noqa: E402

GROUPS = [{"thirsty", "drink", "water"}, {"doorway", "door"}, {"plum", "damson"}]
SIZE = 512
FILES = {}


def no_network(event, args):
    if event.startswith("socket."):
        raise OSError("network call in an offline test: " + event)


def log(**line):
    if path := os.environ.get("STAND_IN_LOG"):
        with open(path, "a", encoding="utf-8") as file:
            file.write(json.dumps(line) + "\n")


def model(name):
    files = []
    for path in ("onnx/network.onnx", "tokenizer.json"):
        content = f"{name} {path} ".encode() * 90_000
        FILES[f"https://huggingface.co/made-up/{name}/resolve/{name}-v1/{path}"] = content
        files.append(models.File(path, len(content), hashlib.sha256(content).hexdigest()))
    return models.Model(name, f"made-up/{name}", f"{name}-v1", *files, "question: ", 330)


def open_url(url):
    log(url=url)
    content, fault = FILES[url], os.environ.get("STAND_IN_NET")
    if fault == "off":
        raise OSError("no internet")
    changes = {"short": content[:-9], "wrong": b"x" + content[1:], "long": content + b"x"}
    return io.BytesIO(changes.get(fault, content))


class Engine:
    made = 0

    def __init__(self, chosen, folder):
        if os.environ.get("STAND_IN_FAULT"):
            raise RuntimeError("made-up fault")
        self.model = chosen
        self.salt = (folder / chosen.network.path).read_bytes()[:20]

    def fits(self, text):
        # A long word is many tokens, as in a real model.
        return sum(1 + len(word) // 20 for word in text.split()) <= self.model.tokens

    def vector(self, text):
        assert self.fits(text), "a text is longer than the model reads"
        text.encode()  # As a real model: only valid text.
        log(text=text)
        Engine.made += 1
        if Engine.made == int(os.environ.get("STAND_IN_STOP", 0)):
            os.kill(os.getpid(), signal.SIGKILL)
        numbers = array.array("f", [0.0] * SIZE)
        for word in set(re.findall(r"\w+", text.lower())) - keywords.COMMON:
            word = next((min(group) for group in GROUPS if word in group), word)
            numbers[zlib.crc32(self.salt + word.encode()) % SIZE] = 1.0
        length = math.sqrt(sum(numbers)) or 1.0
        return array.array("f", [number / length for number in numbers]).tobytes()

    def question(self, text):
        return self.vector(self.model.before_question + text)

    def table(self, sections):
        table = []
        for vectors in sections:
            numbers = array.array("f", vectors)
            table.append([numbers[n : n + SIZE] for n in range(0, len(numbers), SIZE)])
        return table

    def scores(self, table, question):
        asked = [(n, x) for n, x in enumerate(array.array("f", question)) if x]
        return [max(sum(part[n] * x for n, x in asked) for part in parts) for parts in table]


if __name__ == "__main__":
    models.MEANING.clear()
    models.MEANING.update({name: model(name) for name in ("small-a", "small-b")})
    models.open_url = open_url
    runner.check_packages = lambda: None
    runner.Engine = Engine
    sys.addaudithook(no_network)
    runpy.run_module("braaaain", run_name="__main__", alter_sys=True)

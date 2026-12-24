"""Runs `python3 -m braaaain` with made-up models, no package and no network.

The stand-in gives words with 1 meaning (a group below) the same number, so texts with
no shared word can be close. A model that is not the one of the settings gives other
numbers. The model of the second look, "judge", gives a higher number to a text when more
of its words are in the question. The stand-in serves the model files itself. Environment:

    STAND_IN_LOG    a line of JSON for each opened URL and each text that got a vector,
                    and each [question, text] of the second look
    STAND_IN_NET    "off", "short", "wrong" or "long": how a download goes wrong;
                    "judge": there is no internet for that model only
    STAND_IN_STOP   kill the tool after so many vectors
    STAND_IN_FAULT  the models do not start; "judge": only that one;
                    "score": that one starts, and stops at its second text
    STAND_IN_MACHINE  the kind of processor
"""

import array
import hashlib
import io
import json
import math
import os
import platform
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


def model(name, paths=("onnx/network.onnx", "tokenizer.json"), before="question: "):
    files = []
    for path in paths:
        content = f"{name} {path} ".encode() * 90_000
        FILES[f"https://huggingface.co/made-up/{name}/resolve/{name}-v1/{path}"] = content
        files.append(models.File(path, len(content), hashlib.sha256(content).hexdigest()))
    network, tokenizer, *layers = files
    source = f"made-up/{name}", f"{name}-v1"
    return models.Model(name, *source, network, tokenizer, before, 330, tuple(layers))


def open_url(url):
    log(url=url)
    content, fault = FILES[url], os.environ.get("STAND_IN_NET")
    if fault == "off" or fault == "judge" and "/judge/" in url:
        raise OSError("no internet")
    changes = {"short": content[:-9], "wrong": b"x" + content[1:], "long": content + b"x"}
    return io.BytesIO(changes.get(fault, content))


class Engine:
    made = 0

    def __init__(self, chosen, folder):
        if os.environ.get("STAND_IN_FAULT", "judge") not in ("judge", "score"):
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
        # As the real one: only the start of a very long question.
        words = (self.model.before_question + text).split(" ")
        return self.vector(" ".join(words[: self.model.tokens]))

    def best(self, table, number, question):
        scores = self.scores([[part] for part in table[number]], question)
        return scores.index(max(scores))

    def table(self, sections):
        table = []
        for vectors in sections:
            numbers = array.array("f", vectors)
            table.append([numbers[n : n + SIZE] for n in range(0, len(numbers), SIZE)])
        return table

    def scores(self, table, question):
        asked = [(n, x) for n, x in enumerate(array.array("f", question)) if x]
        return [max(sum(part[n] * x for n, x in asked) for part in parts) for parts in table]


def meanings(text):
    words = [word for word in re.findall(r"\w+", text.lower()) if word not in keywords.COMMON]
    return [next((min(group) for group in GROUPS if word in group), word) for word in words]


class SecondLook:
    read = 0

    def __init__(self, chosen, folder):
        if os.environ.get("STAND_IN_FAULT", "score") != "score":
            raise RuntimeError("made-up fault")
        self.model = chosen

    def reads(self, question):
        return len(question.split()) < self.model.tokens

    def score(self, question, text):
        (question + text).encode()  # As a real model: only valid text.
        log(pair=[question, text])
        SecondLook.read += 1
        if SecondLook.read == 2 and os.environ.get("STAND_IN_FAULT") == "score":
            raise MemoryError("made-up fault")
        asked, words = set(meanings(question)), meanings(text)
        return sum(word in asked for word in words) / max(len(words), 1)


if __name__ == "__main__":
    models.MEANING.clear()
    models.MEANING.update({name: model(name) for name in ("small-a", "small-b")})
    judge = "onnx/judge.onnx", "tokenizer.json", "last/layer.safetensors"
    models.SECOND_LOOK = model("judge", judge, "")
    platform.machine = lambda: os.environ.get("STAND_IN_MACHINE", "arm64")
    models.open_url = open_url
    runner.check_packages = lambda: None
    runner.Engine = Engine
    runner.SecondLook = SecondLook
    sys.addaudithook(no_network)
    runpy.run_module("braaaain", run_name="__main__", alter_sys=True)

"""Run a model on this machine. This is the only file that uses the extra packages.

Nothing here opens a network connection, and a search must stay like that: a newer
ONNX Runtime sends usage events from a Mac, so only the checked version is used.
"""

import importlib.metadata
import json
import math
import os
import platform

from braaaain.search import models

PACKAGES = {"onnxruntime": "1.28.0", "tokenizers": "0.23.3"}
# The tokens of a question for the second look: as many as search by meaning reads. With
# thousands, 50 texts take minutes and gigabytes of memory.
QUESTION = 512
INSTALL = "pip install " + " ".join(f"{name}=={v}" for name, v in PACKAGES.items())


def check_packages():
    """Raise Off when a package is missing or of another version."""
    for name, version in PACKAGES.items():
        try:
            found = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            raise models.Off(f"no package {name}. To install: {INSTALL}") from None
        if found != version:
            raise models.Off(f"{name} is {found}, not {version}. To install: {INSTALL}")


def right_processor():
    """True when the file of the second look is made for this processor."""
    return platform.machine() in ("arm64", "aarch64")


class Network:
    """A model that is started, and turns texts into numbers."""

    def __init__(self, model, folder):
        # Before the import: the package reads it when it starts.
        os.environ["ORT_DISABLE_TELEMETRY"] = "1"
        import numpy
        import onnxruntime
        import tokenizers

        self.numpy, self.model = numpy, model
        self.tokenizer = tokenizers.Tokenizer.from_file(str(folder / model.tokenizer.path))
        # The file can say to cut a long text. The search has to know its real length.
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        self.session = onnxruntime.InferenceSession(
            str(folder / model.network.path), providers=["CPUExecutionProvider"]
        )
        self.inputs = {found.name for found in self.session.get_inputs()}

    def first_row(self, ids):
        """What the network makes of the first token: 1 row of numbers.

        One text at a time: in a group, the other texts change the numbers a little,
        and then a result depends on what else is in the group.
        """
        ids = self.numpy.array([ids], dtype=self.numpy.int64)
        values = {
            "input_ids": ids,
            "attention_mask": self.numpy.ones_like(ids),
            "token_type_ids": self.numpy.zeros_like(ids),
        }
        rows = self.session.run(None, {name: values[name] for name in self.inputs})[0]
        return rows[0, 0].astype(self.numpy.float32)


class Engine(Network):
    """Turns texts into vectors, and compares them."""

    def fits(self, text):
        """True when the model reads all of the text."""
        return len(self.tokenizer.encode(text).ids) <= self.model.tokens

    def vector(self, text):
        """The vector of a text, with length 1, as bytes."""
        ids = self.tokenizer.encode(text).ids
        if len(ids) > self.model.tokens:  # Only a very long question. Keep the end mark.
            ids = ids[: self.model.tokens - 1] + ids[-1:]
        first = self.first_row(ids)
        return (first / self.numpy.linalg.norm(first)).tobytes()

    def question(self, text):
        return self.vector(self.model.before_question + text)

    def table(self, sections):
        """The vectors of all sections, ready to compare. Each section has 1 or more."""
        size = 4 * self.session.get_outputs()[0].shape[-1]  # Each number has 4 bytes.
        starts, count = [], 0
        for vectors in sections:
            starts.append(count)
            count += len(vectors) // size
        numbers = self.numpy.frombuffer(b"".join(sections), dtype=self.numpy.float32)
        return numbers.reshape(count, size // 4), starts

    def scores(self, table, question):
        """How close each section is to the question: the number of its best part."""
        numbers, starts = table
        if not starts:
            return []
        close = numbers @ self.numpy.frombuffer(question, dtype=self.numpy.float32)
        return self.numpy.maximum.reduceat(close, starts).tolist()

    def best(self, table, number, question):
        """Which part of section `number` is the closest to the question."""
        numbers, starts = table
        parts = numbers[slice(*[*starts, len(numbers)][number : number + 2])]
        return int((parts @ self.numpy.frombuffer(question, dtype=self.numpy.float32)).argmax())


def numbers_in(file, numpy):
    """The tables of numbers in a `.safetensors` file, by name: a header, then the numbers."""
    content = file.read_bytes()
    start = 8 + int.from_bytes(content[:8], "little")
    found = {}
    for name, about in json.loads(content[8:start]).items():
        if name != "__metadata__":
            first, end = about["data_offsets"]
            numbers = numpy.frombuffer(content[start + first : start + end], dtype="<f4")
            found[name] = numbers.reshape(about["shape"])
    return found


class SecondLook(Network):
    """Reads a question and a text together, and says how well they fit."""

    def __init__(self, model, folder):
        super().__init__(model, folder)
        self.dense, self.norm, self.last = (
            numbers_in(folder / file.path, self.numpy) for file in model.layers
        )

    def reads(self, question):
        """True when the question is not too long: it is read again with each text."""
        return len(self.tokenizer.encode(question).ids) <= QUESTION

    def score(self, question, text):
        """A higher number is a better fit. Only the text is cut when both are too long."""
        self.tokenizer.enable_truncation(self.model.tokens, strategy="only_second")
        ids = self.tokenizer.encode(question, text).ids
        self.tokenizer.no_truncation()
        # The last layers of the model: Dense, GELU, LayerNorm, Dense.
        row = self.dense["linear.weight"] @ self.first_row(ids)
        row = row * [(1 + math.erf(x / math.sqrt(2))) / 2 for x in row.tolist()]
        row = (row - row.mean()) / self.numpy.sqrt(row.var() + 1e-5)
        row = row * self.norm["norm.weight"] + self.norm["norm.bias"]
        return float((self.last["linear.weight"] @ row + self.last["linear.bias"])[0])


def load(kind, model, models_folder):
    """Start the model as an Engine or a SecondLook. Raise Off when that is not possible."""
    try:
        return kind(model, models.folder_of(models_folder, model))
    except Exception as error:  # Any fault of a package: keyword search still works.
        raise models.Off(f"the model does not start: {error}") from error

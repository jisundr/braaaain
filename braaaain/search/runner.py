"""Run a model on this machine. This is the only file that uses the extra packages.

Nothing here opens a network connection, and a search must stay like that: a newer
ONNX Runtime sends usage events from a Mac, so only the checked version is used.
"""

import importlib.metadata
import os

from braaaain.search import models

PACKAGES = {"onnxruntime": "1.28.0", "tokenizers": "0.23.3"}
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


class Engine:
    """Turns texts into vectors, and compares them."""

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

    def fits(self, text):
        """True when the model reads all of the text."""
        return len(self.tokenizer.encode(text).ids) <= self.model.tokens

    def vector(self, text):
        """The vector of a text, with length 1, as bytes.

        One text at a time: in a group, the other texts change the numbers a little,
        and then an updated index is not the same as a new one.
        """
        ids = self.tokenizer.encode(text).ids
        if len(ids) > self.model.tokens:  # Only a very long question. Keep the end mark.
            ids = ids[: self.model.tokens - 1] + ids[-1:]
        ids = self.numpy.array([ids], dtype=self.numpy.int64)
        values = {
            "input_ids": ids,
            "attention_mask": self.numpy.ones_like(ids),
            "token_type_ids": self.numpy.zeros_like(ids),
        }
        rows = self.session.run(None, {name: values[name] for name in self.inputs})[0]
        first = rows[0, 0].astype(self.numpy.float32)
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


def load(model, models_folder):
    """Start the model. Raise Off when that is not possible."""
    try:
        return Engine(model, models.folder_of(models_folder, model))
    except Exception as error:  # Any fault of a package: keyword search still works.
        raise models.Off(f"the model does not start: {error}") from error

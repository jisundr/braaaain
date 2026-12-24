"""The models of the search: which ones there are, and how they get on this machine.

A model comes from a short list with a fixed version and checksums. This file has no
code for one step, and a question or a download takes any number of models.
"""

import fcntl
import hashlib
import itertools
import os
import sys
from dataclasses import dataclass

HOST = "https://huggingface.co"
TIMEOUT = 30  # Seconds without any answer.


class Off(Exception):
    """Why a step with a model cannot run now."""


@dataclass(frozen=True)
class File:
    path: str  # In the source and in the folder of the model.
    size: int
    sha256: str


@dataclass(frozen=True)
class Model:
    name: str
    source: str
    revision: str
    network: File
    tokenizer: File
    before_question: str  # A text that goes before a question, and not before a note.
    tokens: int  # The longest text that it reads.
    layers: tuple[File, ...] = ()  # The last layers, when they are not in the network.

    @property
    def files(self):
        return self.network, self.tokenizer, *self.layers

    @property
    def size(self):
        return sum(file.size for file in self.files)


# The models for search by meaning. The first one is used when the settings name none.
# The vector is the row of the first token: another model can need another way.
MEANING = {
    model.name: model
    for model in (
        Model(
            name="snowflake-arctic-embed-s",
            source="Snowflake/snowflake-arctic-embed-s",
            revision="e596f507467533e48a2e17c007f0e1dacc837b33",
            network=File(
                "onnx/model_int8.onnx",
                34_015_111,
                "f93ff225320628d2e88baf2a395cae791b0e3b27edf5c70bf7b312a4d3260c14",
            ),
            tokenizer=File(
                "tokenizer.json",
                711_649,
                "91f1def9b9391fdabe028cd3f3fcc4efd34e5d1f08c3bf2de513ebb5911a1854",
            ),
            before_question="Represent this sentence for searching relevant passages: ",
            tokens=512,
        ),
    )
}

# The model of the second look. Its score is made by the 3 layers from the first token.
SECOND_LOOK = Model(
    name="ettin-reranker-17m-v1",
    source="cross-encoder/ettin-reranker-17m-v1",
    revision="9e4aa35321a6dd1a43ca313f500c4b4f7cfb5cc6",
    network=File(
        "onnx/model_qint8_arm64.onnx",
        17_127_704,
        "b485f6bf9da93544a6caee44c3170d12db4d5aa35350ea21d1dfd4a8281ed903",
    ),
    tokenizer=File(
        "tokenizer.json",
        3_583_327,
        "28c5e078e4c52aa37cf0e6de1a212878f3dbd58dd1c70466298efe0b6b86db35",
    ),
    before_question="",
    tokens=7999,
    layers=(
        File(
            "2_Dense/model.safetensors",
            262_232,
            "85e9596d9250a871deb159fb5db6979e910b4cf181d05c806733c49bc43d47c8",
        ),
        File(
            "3_LayerNorm/model.safetensors",
            2_200,
            "de99fa351fb4badb74b56e85fa70b5bbd3fcf4d0e74de79eb749dba1e9e28b4a",
        ),
        File(
            "4_Dense/model.safetensors",
            1_172,
            "654827171b89c76d19d663162243f38d63d1ba812ac1ec9c1b36512f1a8e9ce8",
        ),
    ),
)


def folder_of(models_folder, model):
    return models_folder / f"{model.name}-{model.revision[:12]}"


def is_right(path, file):
    """True when the file is there, complete and not changed."""
    try:
        with path.open("rb") as content:
            return hashlib.file_digest(content, "sha256").hexdigest() == file.sha256
    except OSError:
        return False


def missing(models_folder, models):
    """The models that are not on this machine, or not as they should be."""
    return [
        model
        for model in models
        if not all(is_right(folder_of(models_folder, model) / f.path, f) for f in model.files)
    ]


def megabytes(models):
    return f"{sum(model.size for model in models) / 1e6:.0f} MB"


def names(models):
    return " and ".join(model.name for model in models)


def open_url(url):
    import urllib.request  # Slow to load, and only a download needs it.

    return urllib.request.urlopen(url, timeout=TIMEOUT)


def fetch(url, path, file):
    """Download one file. It gets its name only when it is complete and right."""
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    try:
        with open_url(url) as answer, part.open("wb") as copy:
            left = file.size
            # 1 byte more than expected is enough to see that it is another file.
            while left >= 0 and (block := answer.read(min(1 << 20, left + 1))):
                copy.write(block)
                left -= len(block)
        if not is_right(part, file):
            raise Off(f"the download of {file.path} was not complete or not the right file")
        os.replace(part, path)
    finally:
        part.unlink(missing_ok=True)


def download(models_folder, models):
    """Download what is missing of the models. Raise Off when that fails."""
    if not models:
        return
    import http.client

    models_folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    models_folder.mkdir(exist_ok=True)
    # One download at a time. The system frees the lock when a process dies.
    with (models_folder / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for model in models:
            folder = folder_of(models_folder, model)
            for file in model.files:
                if is_right(folder / file.path, file):
                    continue
                print(
                    f"downloading {model.name}, {file.path}: {file.size / 1e6:.1f} MB",
                    file=sys.stderr,
                    flush=True,
                )
                url = f"{HOST}/{model.source}/resolve/{model.revision}/{file.path}"
                try:
                    fetch(url, folder / file.path, file)
                except (OSError, http.client.HTTPException) as error:
                    raise Off(f"the download failed: {error}") from error
            refusal(models_folder, model).unlink(missing_ok=True)


def refusal(models_folder, model):
    """This file is there when the user said no to this model."""
    return models_folder / f"no-{folder_of(models_folder, model).name}"


def ask(models_folder, models):
    """Ask once for all the models. Return those to download; a no is kept.

    The models are in the order of their steps, and each step needs the ones before it.
    So nothing is asked for a model after one that the user said no to.
    """
    if not (sys.stdin and sys.stdin.isatty() and sys.stderr and sys.stderr.isatty()):
        return []
    models = list(
        itertools.takewhile(lambda model: not refusal(models_folder, model).exists(), models)
    )
    if not models:
        return []
    print(
        f"The full search needs: {names(models)}, {megabytes(models)}.\n"
        f"Your notes and questions stay on this computer. Download it from {HOST}? [y/N] ",
        end="",
        file=sys.stderr,
        flush=True,
    )
    answer = sys.stdin.readline()
    if answer.strip().lower() in ("y", "yes"):
        return models
    if answer:  # Not at the end of the input: that is no answer.
        models_folder.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        models_folder.mkdir(exist_ok=True)
        for model in models:
            refusal(models_folder, model).touch()
    return []


def get(models_folder, models, may_ask):
    """Make sure that the models are here. Raise Off when they are not."""
    needed = missing(models_folder, models)
    chosen = ask(models_folder, needed) if needed and may_ask else []
    download(models_folder, chosen)
    if needed := [model for model in needed if model not in chosen]:
        raise Off(
            f"no model {names(needed)}. To download ({megabytes(needed)}): "
            "python3 -m braaaain download <settings file>"
        )

"""Read the settings file, and stop before any search when a path is not safe."""

import os
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
QMD_INDEX = "braaaain"


@dataclass
class Settings:
    notes: list[Path]
    questions: Path
    output: Path
    methods: list[str]
    agent: dict


def inside(path, folder):
    """True when the path is the folder or is in it. The path may not exist yet."""
    path = path.resolve()
    # Compare files, not text: macOS ignores the letter case of a path.
    return any(p.exists() and p.samefile(folder) for p in (path, *path.parents))


def qmd_index_files():
    """The index and config files of the tool's own qmd index."""
    for variable, default, suffix in (
        ("XDG_CACHE_HOME", ".cache", "sqlite"),
        ("XDG_CONFIG_HOME", ".config", "yml"),
    ):
        base = Path(os.environ.get(variable) or Path.home() / default)
        yield base / "qmd" / f"{QMD_INDEX}.{suffix}"


def check(settings):
    """Exit with the reason when a run could write into the notes or publish them."""
    for folder in settings.notes:
        if not folder.is_dir():
            sys.exit(f"stop: notes folder not found: {folder}")
        if inside(settings.output, folder):
            sys.exit("stop: the output folder is inside a notes folder")
        if inside(settings.questions, folder):
            sys.exit("stop: the questions file is inside a notes folder")
        if "qmd" in settings.methods:
            if any(inside(file, folder) for file in qmd_index_files()):
                sys.exit("stop: the qmd index is inside a notes folder")
    if inside(settings.output, REPO):
        samples = REPO / "samples"
        inputs = [*settings.notes, settings.questions]
        if not all(inside(path, samples) for path in inputs):
            sys.exit(
                "stop: the output folder is in this public repo, "
                "so only the samples can be scored there"
            )


def load(path):
    """Paths in the settings file are relative to it."""
    values = tomllib.loads(path.read_text(encoding="utf-8"))
    base = path.parent
    settings = Settings(
        notes=[base / folder for folder in values["notes"]],
        questions=base / values["questions"],
        output=base / values["output"],
        methods=values.get("methods", ["keyword"]),
        agent=values.get("agent", {}),
    )
    check(settings)
    return settings

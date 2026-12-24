"""Read the settings file, and stop before any search when a path is not safe."""

import os
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

from braaaain.search import models

QMD_INDEX = "braaaain"
METHODS = ("keyword", "search-1", "search-2", "search-3", "qmd", "agent")


@dataclass
class Settings:
    notes: list[Path]
    questions: Path
    output: Path
    methods: list[str]
    agent: dict


@dataclass
class SearchSettings:
    notes: list[Path]
    folder: Path  # The index and the models go here.
    skip: list[Path]
    model: models.Model  # For search by meaning.

    @property
    def models_folder(self):
        return self.folder / "models"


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


def copies_of_this_repo(path):
    """The folders above the path that hold this tool: this clone or another one."""
    path = path.resolve()
    return [p for p in (path, *path.parents) if (p / "braaaain" / "settings.py").is_file()]


def check_notes(folders):
    """Exit when a notes folder is missing, or when a note would be there twice."""
    for folder in folders:
        if not folder.is_dir():
            sys.exit(f"stop: notes folder not found: {folder}")
    for folder in folders:
        if any(inside(folder, other) for other in folders if other is not folder):
            sys.exit("stop: a notes folder is there twice, or is inside another one")


def check(settings):
    """Exit with the reason when a run could write into the notes, publish them or be lost."""
    if not settings.methods or set(settings.methods) - set(METHODS):
        sys.exit(f"stop: methods takes one or more of: {', '.join(METHODS)}")
    check_notes(settings.notes)
    for folder in settings.notes:
        if inside(settings.output, folder):
            sys.exit("stop: the output folder is inside a notes folder")
        if inside(settings.questions, folder):
            sys.exit("stop: the questions file is inside a notes folder")
        if "qmd" in settings.methods:
            if any(inside(file, folder) for file in qmd_index_files()):
                sys.exit("stop: the qmd index is inside a notes folder")
    inputs = [*settings.notes, settings.questions]
    for repo in copies_of_this_repo(settings.output):
        if not all(inside(path, repo / "samples") for path in inputs):
            sys.exit(
                "stop: the output folder is in this public repo, "
                "so only the samples can be scored there"
            )


def check_output(folder):
    """Exit when the output cannot be saved. After a paid run it would be too late."""
    folder = folder.resolve()
    first = next(p for p in (folder, *folder.parents) if p.exists())
    if not first.is_dir() or not os.access(first, os.W_OK | os.X_OK):
        sys.exit(f"stop: cannot write in the output folder: {folder}")


def load_search(path):
    """Return the SearchSettings.

    Exit before anything is written when a folder is missing or the index is not safe.
    """
    values = tomllib.loads(path.read_text(encoding="utf-8"))
    base = path.parent
    notes = [(base / folder).resolve() for folder in values["notes"]]
    table = values.get("search", {})
    if unknown := set(table) - {"folder", "model", "skip"}:
        names = ", ".join(sorted(unknown))
        sys.exit(f"stop: unknown name in [search]: {names}. It takes: folder, model, skip")
    name = table.get("model", next(iter(models.MEANING)))
    if name not in models.MEANING:
        sys.exit(f"stop: unknown model in [search]: {name}. It takes: {', '.join(models.MEANING)}")
    chosen = table.get("folder")
    index_folder = base / chosen if chosen else Path.home() / ".cache" / "braaaain"
    # The real path: making `notes/new/../../index` would make `new` in the notes.
    index_folder = index_folder.resolve()
    skip = [base / folder for folder in table.get("skip", [])]
    check_notes(notes)
    for folder in skip:
        if not folder.is_dir():
            sys.exit(f"stop: skipped folder not found: {folder}")
    found = SearchSettings(notes, index_folder, skip, models.MEANING[name])
    # The folder of the models can be a link to another place.
    for kind, place in (("index", found.folder), ("model", found.models_folder.resolve())):
        if any(inside(place, folder) for folder in notes):
            sys.exit(f"stop: the {kind} folder is inside a notes folder: {place}")
        if copies_of_this_repo(place):
            sys.exit(f"stop: the {kind} folder is in this public repo: {place}")
    return found


def load(path):
    """Paths in the settings file are relative to it."""
    values = tomllib.loads(path.read_text(encoding="utf-8"))
    base = path.parent
    settings = Settings(
        # Real paths: 2 spellings of a folder must not look like 2 folders.
        notes=[(base / folder).resolve() for folder in values["notes"]],
        questions=base / values["questions"],
        output=base / values["output"],
        methods=values.get("methods", ["keyword"]),
        agent=values.get("agent", {}),
    )
    check(settings)
    check_output(settings.output)
    return settings

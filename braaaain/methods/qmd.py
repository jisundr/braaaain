"""The qmd method: `qmd query` on the tool's own index, which is kept current."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile

from braaaain.settings import QMD_INDEX

# These would make the named index use the user's own files.
OVERRIDES = ("QMD_CONFIG_DIR", "INDEX_PATH")


class QmdError(Exception):
    """A qmd command failed."""


def installed():
    """The full path of the `qmd` command, or None."""
    found = shutil.which("qmd")
    return os.path.abspath(found) if found else None


def run(command, folder, *args):
    """Run qmd in `folder` and return its output. Its progress goes to stderr."""
    environment = {key: value for key, value in os.environ.items() if key not in OVERRIDES}
    try:
        done = subprocess.run(
            [command, *args],
            cwd=folder,
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            encoding="utf-8",
            check=True,
        )
    except (OSError, subprocess.CalledProcessError, UnicodeError) as error:
        raise QmdError(str(error)) from error
    return done.stdout


def version(command):
    with tempfile.TemporaryDirectory() as empty:
        return run(command, empty, "--version").strip().removeprefix("qmd ")


def index(command, folders):
    """Make the index hold exactly these folders, as they are now."""
    # The name comes from the path, so a listed name tells which folder it is.
    wanted = {
        "notes-" + hashlib.sha256(path.encode()).hexdigest()[:12]: path
        for path in (os.path.realpath(folder) for folder in folders)
    }
    with tempfile.TemporaryDirectory() as empty:

        def own(*args):
            return run(command, empty, "--index", QMD_INDEX, *args)

        listed = set(re.findall(r"^(\S+) \(qmd://", own("collection", "list"), re.MULTILINE))
        for name in listed - wanted.keys():
            own("collection", "remove", name)
        for name in wanted.keys() - listed:
            own("collection", "add", wanted[name], "--name", name)
        own("update")
        own("embed")


def searcher(command):
    """A search method, like `keyword.search`."""

    def search(notes, question):
        """Return (note, line). A file that is not a note keeps its place."""
        note_of = {os.path.realpath(note): note for note in notes}
        # From a new, empty folder, qmd gives no path relative to it.
        with tempfile.TemporaryDirectory() as empty:
            output = run(
                command,
                empty,
                *("--index", QMD_INDEX, "query", "--format", "json"),
                *("--full-path", "-n", "20", "--", question),
            )
        try:
            return [
                (note_of.get(item["file"], item["file"]), item["line"])
                for item in json.loads(output)
            ]
        except (ValueError, KeyError, TypeError) as error:
            raise QmdError(f"unexpected output of qmd query: {error}") from error

    return search

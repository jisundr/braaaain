"""A stand-in for the `qmd` command, for tests/test_qmd.py. It runs no model.

It follows the qmd v2.9.0 facts in BUILD-FACTS.md. Anything that is not in those
facts is an error here. `qmd-recorded.json` has the output of the real qmd 2.9.0 for
the samples: it maps a searched text to its results, with {notes} for the folder.

The first argument is a folder of the test, the rest are the arguments of qmd:
- `answers.json` maps a searched text to its results: a list of [real path, line]
- `recorded.json`, when it is there, is used instead: it has the output itself
- `fail`, when it is there, names the command that fails
- `press`, when it is there, names the command in which a person presses Ctrl-C
- `slow`, when it is there, is how many seconds `update` and `embed` take
- `log.jsonl` gets one line per call

The config file is JSON, which is also valid YAML, and the index file is JSON too.
"""

import json
import os
import re
import signal
import sys
import time
from pathlib import Path

WITH_VALUE = ("--index", "--name", "--format", "-n")
FLAGS = ("--full-path", "--version")
SYNTAX = re.compile(r"\s*(lex|vec|hyde|intent|expand):", re.IGNORECASE)


def fail(reason):
    sys.exit(f"qmd stand-in: {reason}")


def parse(args):
    """Options can be anywhere before `--`, as in qmd."""
    options, words = {}, []
    args = list(args)
    while args:
        arg = args.pop(0)
        if arg == "--":
            return options, words + args
        if arg in WITH_VALUE:
            if not args:
                fail(f"no value for {arg}")
            options[arg] = args.pop(0)
        elif arg in FLAGS:
            options[arg] = True
        elif arg.startswith("-"):
            fail(f"unknown option {arg}")
        else:
            words.append(arg)
    return options, words


def index_files(name):
    """The config file and the index file; 2 variables override their place."""
    env, home = os.environ, Path.home()
    config = env.get("QMD_CONFIG_DIR") or (
        Path(env.get("XDG_CONFIG_HOME") or home / ".config") / "qmd"
    )
    cache = Path(env.get("XDG_CACHE_HOME") or home / ".cache") / "qmd"
    return (
        Path(config) / f"{name}.yml",
        Path(env.get("INDEX_PATH") or cache / f"{name}.sqlite"),
    )


def read(path, empty):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else empty


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def files_in(folder):
    """The Markdown files, without links and hidden files."""
    return [
        str(path)
        for path in sorted(Path(folder).rglob("*.md"))
        if not path.is_symlink()
        and not any(part.startswith(".") for part in path.relative_to(folder).parts)
    ]


def shown(path, full_path):
    """The `file` of a result."""
    if full_path and os.path.exists(path):
        here = os.path.realpath(os.getcwd())
        if path.startswith(here + os.sep):
            return "./" + os.path.relpath(path, here)
        return path
    # The real one has the name of the collection and the path in it.
    return f"qmd://collection/{Path(path).name}?index=braaaain"


def main():
    test = Path(sys.argv[1])
    options, words = parse(sys.argv[2:])
    command = "--version" if "--version" in options else (words or [""])[0]
    name = options.get("--index", "index")
    config_file, index_file = index_files(name)
    config = read(config_file, {"collections": {}})
    collections = config["collections"]
    index = read(index_file, {"files": [], "embedded": []})
    with open(test / "log.jsonl", "a", encoding="utf-8") as log:
        call = {
            "command": command,
            "index": name,
            "words": words[1:],
            "folders": [item["path"] for item in collections.values()],
        }
        log.write(json.dumps(call) + "\n")
    if (test / "fail").exists() and (test / "fail").read_text() == command:
        fail(f"{command} failed")
    if (test / "press").exists() and (test / "press").read_text() == command:
        os.kill(os.getppid(), signal.SIGINT)
        time.sleep(10)
    if command in ("update", "embed") and (test / "slow").exists():
        time.sleep(float((test / "slow").read_text()))

    if command == "--version":
        print("qmd 2.9.0 (abc1234)")
    elif command == "collection" and words[1:2] == ["list"]:
        for collection in collections:
            print(f"{collection} (qmd://{collection}/)")
    elif command == "collection" and words[1:2] == ["add"] and len(words) == 3:
        folder = os.path.realpath(words[2])
        collection = options.get("--name", os.path.basename(folder))
        if not os.path.isdir(folder):
            fail("the folder does not exist")
        if collection in collections:
            fail("the collection is there already")
        if folder in (item["path"] for item in collections.values()):
            fail("the folder is there already")
        collections[collection] = {"path": folder, "pattern": "**/*.md"}
        write(config_file, config)
    elif command == "collection" and words[1:2] == ["remove"] and len(words) == 3:
        if words[2] not in collections:
            fail("no such collection")
        del collections[words[2]]
        write(config_file, config)
    elif command == "update":
        files = [file for item in collections.values() for file in files_in(item["path"])]
        embedded = [file for file in index["embedded"] if file in files]
        write(index_file, {"files": files, "embedded": embedded})
        print("Indexed the collections")
    elif command == "embed":
        write(index_file, {**index, "embedded": index["files"]})
        print("Embedded the notes")
    elif command == "query" and len(words) == 2:
        text = words[1]
        if options.get("--format") != "json":
            fail("the stand-in only prints JSON")
        if "\n" in text or SYNTAX.match(text):
            fail("the text is read as query syntax")
        print("Searching...", file=sys.stderr)
        if (test / "recorded.json").exists():
            sys.stdout.reconfigure(encoding="utf-8")
            recorded = json.loads((test / "recorded.json").read_text(encoding="utf-8"))
            print(json.dumps(recorded[text], ensure_ascii=False, indent=2))
            return
        answers = json.loads((test / "answers.json").read_text(encoding="utf-8"))
        # A note that is gone can still be in the index.
        found = [
            {
                "file": shown(path, "--full-path" in options),
                "line": line,
                "score": round(0.9 - place / 100, 2),
                "title": "A title",
                "snippet": "@@ -1,3 @@\nSome text",
            }
            for place, (path, line) in enumerate(answers.get(text, []))
            if path in index["embedded"] or not os.path.exists(path)
        ]
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(found[: int(options.get("-n", 5))], ensure_ascii=False, indent=2))
    else:
        fail(f"unknown command {words}")


if __name__ == "__main__":
    main()

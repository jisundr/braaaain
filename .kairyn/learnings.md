# Learnings

Stages append here.

- 2026-12-24 [requirements] qmd returns at most one result per note, and its shown paths are changed ones. Use `--full-path` and the JSON `line` to map a result to a heading.
- 2026-12-24 [requirements] The README promised published scores, but the test-set concept (D5) kept real scores private. Check the README against each new concept.
- 2026-12-24 [requirements] The budget for a task file is 1500 tokens. Put formats, rules and cost in a second file.
- 2026-12-24 [design] `qmd --index <name>` gives a separate config and index file and shares the models. `XDG_CACHE_HOME` also moves the models, so it forces a new 2 GB download.
- 2026-12-24 [design] The tool runner in the Anthropic Python SDK is beta and keeps the conversation in a message thread by default. Write the loop by hand when each call needs a cost check.
- 2026-12-24 [design] `/kairyn:build` needs a `testing` and a `security` command in `.kairyn/afk.yml` first. Both must exit 0 on `main` before any test exists.
- 2026-12-24 [design] The security gate reads tracked files only, not old commits. Give sample files no home folder path or email address, not even a made-up one: the gate fails on both.
- 2026-12-24 [review] Ban a paid run that saves only at the end, with a test that crashes after the first paid search, because one uncaught error loses all scores (F1, F5).
- 2026-12-24 [review] Ban heading rules with no test for a code block on a list line, because its `#` comments become headings and later headings are lost (F2).
- 2026-12-24 [review] Ban a "this repo" check by one path, with a test on a second clone, because worktrees and clones are the same public repo (F3).
- 2026-12-24 [review] Ban unchecked input, with a test for each wrong field, because a same `id`, an unknown method, nested folders or a `nan` cap gives no error (F4).
- 2026-12-24 [review] Ban a merge with an open manual check, with the `sessions` gate, because stand-ins do not prove qmd, real model output or made-up samples (F6, F7).
- 2026-12-24 [review] Ban a file that DESIGN.md does not name, with the `design` gate; name `.gitignore` in the design when a command writes in the repo (F8).
- 2026-12-24 [review] Ban a model-made regex with no time limit, with a test, because one pattern can hang the run (F9).
- 2026-12-24 [review] Ban retry waits inside a timed search, with a test, because one busy reply changes the time per search (F10).
- 2026-12-24 [requirements] "Time per search" in the score table leaves out program start and model loading. A speed limit for a command needs its own check.
- 2026-12-24 [requirements] A method that quietly falls back to another one gives a false score. In the scoring tool, a missing part shows "not run".
- 2026-12-24 [design] ONNX Runtime sends usage events from Macs by default since 1.29. Read the privacy page of a library before you use it in a tool that promises "nothing leaves the machine".
- 2026-12-24 [design] `/kairyn:build` stops only at a slice marked `(approval)`. Mark the first slice after a point where a person has to run a private score.
- 2026-12-24 [design] `tests/test_readme.py` expects one README command line with `samples/`. A second command needs a change in that test.
- 2026-12-24 [design] The first run with newly installed packages takes about 4 times longer than later runs (1.8 s, not 0.45). Report it apart from the others.
- 2026-12-24 [design] An SQLite table `WITHOUT ROWID` doubles the file when each row holds a 1.5 KB vector. Use a normal table.
- 2026-12-24 [review] Ban a safety check on another path than the one that is written, with a test for `notes/new/../../index`: making that path made a folder in the notes.
- 2026-12-24 [review] Ban a second reader of the settings with fewer checks than the first, with a test per check: `search` took a notes folder given twice, scoring did not.
- 2026-12-24 [review] Kairyn reviews only after the last task. When a build stops at an `(approval)` task to deliver a step, plan a review by hand for that step.

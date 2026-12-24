# Learnings

Stages append here.

- 2026-12-24 [requirements] qmd returns at most one result per note, and its shown paths are changed ones. Use `--full-path` and the JSON `line` to map a result to a heading.
- 2026-12-24 [requirements] The README promised published scores, but the test-set concept (D5) kept real scores private. Check the README against each new concept.
- 2026-12-24 [requirements] The budget for a task file is 1500 tokens. Put formats, rules and cost in a second file.
- 2026-12-24 [design] `qmd --index <name>` gives a separate config and index file and shares the models. `XDG_CACHE_HOME` also moves the models, so it forces a new 2 GB download.
- 2026-12-24 [design] The tool runner in the Anthropic Python SDK is beta and keeps the conversation in a message thread by default. Write the loop by hand when each call needs a cost check.
- 2026-12-24 [design] `/kairyn:build` needs a `testing` and a `security` command in `.kairyn/afk.yml` first. Both must exit 0 on `main` before any test exists.
- 2026-12-24 [design] The security gate reads tracked files only, not old commits. Give sample files no home folder path or email address, not even a made-up one: the gate fails on both.
- 2026-12-24 [build] Read `docs/tasks/2026-12-24-test-set/BUILD-FACTS.md` before each part of the test-set build: checked Claude API and qmd facts, and rules for commits.

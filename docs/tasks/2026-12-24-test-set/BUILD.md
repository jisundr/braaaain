---
task: 2026-12-24-test-set
stage: build
summary: "Red and green evidence for each T<n>, written by afk.py."
---

# Build

`afk.py` writes one row per `T<n>`: the test commit and its exit (not 0), the feat commit and its exit (0).

| Task | Test commit | Red exit | Feat commit | Green exit |
|---|---|---|---|---|
| T1 | f0ba31c | 1 | 7cb191c | 0 |
| T2 | 6c9cd0c | 1 | be05c9c | 0 |
| T3 | d2094bb | 1 | d0bf15f | 0 |
| T4 | ee97928 | 1 | 2fba7ea | 0 |
| T5 | c09df49 | 1 | e3b2066 | 0 |
| T6 | 24008a3 | 1 | 642512a | 0 |
| T7 | 4e45776 | 1 | 8dca76a | 0 |
| T8 | 30d707b | 1 | 759b836 | 0 |

## Flags
- None

## Review
- Review 1: AC5 has no test on recorded output. The criterion asks for recorded output of the 3 methods for one section. The qmd and agent results in `tests/test_qmd.py` and `tests/test_agent.py` are made up by hand, and `tests/fixtures/qmd.py:3` says "nobody recorded a real run". The mapping from line to section is tested, but the real qmd and model output formats are not.; AC9 is not shown with a real qmd. `tests/test_qmd.py` (`IndexTest`) covers it only with a stand-in, whose results come from the test's own `answers.json`. DESIGN.md plans a manual check: add a note, score again, and compare checksums of the user's own index. BUILD.md and STATE.md record no such check, so it is still open.; AC17 is only partly covered. `SampleCasesTest` checks that each sample case is there, but BUILD.md and STATE.md do not record a person confirming that the samples are made up.; `.gitignore` is changed (it adds `/samples/results/`), but no task in DESIGN.md names this file. The reason is sound: the README command writes its scores there.; `.kairyn/learnings.md` is changed (one new `[build]` line), but no task in DESIGN.md names this file. It is a process note with no effect on the tool.

---
task: 2026-12-24-test-set
stage: design
summary: "One Python program runs keyword search, qmd and a grep agent behind one interface and scores their results."
---

# Design: Test set

## Approach
Option A. One command reads the settings, checks the questions, asks each method for results and prints one table. Each method returns the same thing: an ordered list of note and line. One shared part maps a line to its section and scores it, so each method gets the same rules. It meets each requirement and needs no install for the samples.

`DESIGN-CHOICES.md` has the other main choices, each with options and a recommendation: keyword search (C1), the grep agent (C2), the qmd index (C3) and later passes (C4). It also has the small choices and the steps before the build.

## Options
| Option | What | Cost | Risk |
|---|---|---|---|
| A (smallest thing) | Python 3.11+ with its standard library. Only the grep agent needs a package, `anthropic`. | About 8 small files. | macOS ships Python 3.9, so some users install a newer one first. |
| B | TypeScript on Node. It calls qmd as a library. | More setup: a build step and packages. | The scorer depends on the inside of qmd, one of the methods it scores. |
| C | `qmd bench`, the test command in qmd. | Almost no code. | It does not meet R5 and R10: it scores whole files, not sections, and only qmd's own search modes. |

## Tasks
- T1: Keyword search scores 1 sample question and prints a table. Crosses each layer. Files: `pyproject.toml` (new), `braaaain/` (new), `samples/` (new), `tests/test_samples.py` (new). Done: `python3 -m unittest tests.test_samples` exits 0.
- T2: Settings and the 4 stops before any search. Files: `braaaain/settings.py` (new), `tests/test_safety.py` (new). after: T1. Done: `python3 -m unittest tests.test_safety` exits 0.
- T3: Section rules and question checks, with a sample for each case. Files: `braaaain/sections.py` (new), `braaaain/questions.py` (new), `samples/`, `tests/test_questions.py` (new). after: T2. Done: `python3 -m unittest tests.test_questions` exits 0.
- T4: Full scoring, table and details file. Files: `braaaain/score.py` (new), `braaaain/report.py` (new), `tests/test_score.py` (new). after: T3. Done: `python3 -m unittest tests.test_score` exits 0.
- T5: qmd method, tested with a stand-in `qmd` command. Files: `braaaain/methods/qmd.py` (new), `tests/test_qmd.py` (new), `tests/fixtures/` (new). after: T4. Done: `python3 -m unittest tests.test_qmd` exits 0.
- T6: Grep agent with its yes, cap and read-only tools, tested with a stand-in model. Files: `braaaain/methods/agent.py` (new), `tests/test_agent.py` (new), `tests/fixtures/`. after: T4. Done: `python3 -m unittest tests.test_agent` exits 0.
- T7: Several passes, and passes added to a saved run. Files: `braaaain/passes.py` (new), `tests/test_passes.py` (new). after: T6. Done: `python3 -m unittest tests.test_passes` exits 0.
- T8: README command. Docs and one test only: no new layer. Files: `README.md`, `tests/test_readme.py` (new). after: T5, T7. Done: `python3 -m unittest tests.test_readme` exits 0.

## Test plan
| Criterion | Task | Test |
|---|---|---|
| AC1 own paths, files unchanged | T2 | `test_safety`: 2 settings files; checksums before and after |
| AC2 4 stops | T2 | `test_safety`: each case, 0 searches |
| AC3 refusals | T3 | `test_questions`: each case in Details |
| AC4 no-answer question | T3 | `test_questions`: count 1, 0 searches |
| AC5 section rules | T3, T5, T6 | `test_questions`: 1 test per rule; recorded output per method |
| AC6 first 5 | T4 | `test_score`: places 5 and 6, repeats, 1 of 2 sections |
| AC7 same text | T4, T5, T6 | `test_score`: logged text of the 3 methods |
| AC8 no network | T1 | `test_samples`: network calls raise an error |
| AC9 qmd index | T5 | Manual: with qmd installed, score the samples copy, add a note, score again; compare checksums of your own index |
| AC10 agent limits | T6 | `test_agent`: sent text; a write, a read outside, a link that leads outside |
| AC11 passes | T7 | `test_passes`: 6, 7, 6 of 10; no pass setting |
| AC12 no yes | T6 | `test_agent`: "no" and empty answer, 0 calls |
| AC13 cap, failure | T6 | `test_agent`: $1 per search, $3 cap; 1 failed search |
| AC14 no qmd | T5 | `test_qmd`: command missing |
| AC15 table | T4 | `test_score`: columns, footer, 4 private items absent |
| AC16 details file | T4, T7 | `test_score`, `test_passes`: line count |
| AC17 samples | T3 | Manual: read `samples/` and confirm it is made up; `test_questions` checks each case is there |
| AC18 fresh clone | T8 | `test_readme`: clones to a temporary folder, runs the README command |

Approval: Jayson De los Reyes, 2026-12-24T02:44:29Z, "Approve the design"

---
task: 2026-12-24-test-set
stage: review
summary: "15 criteria have evidence, 3 wait for a person or qmd; 10 findings, first: a crash loses paid agent results."
---

# Review: Test set

All 130 tests pass in this session. F1-F4 were reproduced with made-up notes and the stand-in model, except the output folder that is not writable. F9 was timed on the grep tool alone. F5, F10 and the `nan` cap come from the code. No qmd and no paid call ran.

## Criteria
| Criterion | Evidence |
|---|---|
| AC1 own paths, files unchanged | `test_safety`, T2 |
| AC2 4 stops | `test_safety`, T2; gap: F3 |
| AC3 refusals | `test_questions`, T3 |
| AC4 no-answer question | `test_questions`, T3 |
| AC5 section rules, recorded output | Rules: `test_questions`; gap: F2. Recorded qmd and agent output: none, F6 |
| AC6 first 5 | `test_score`, T4 |
| AC7 same text | `test_score`, `test_qmd`, `test_agent` |
| AC8 no network | `test_samples`, T1 |
| AC9 qmd index | Stand-in only, `test_qmd`: F6 |
| AC10 agent limits | `test_agent`, T6 |
| AC11 passes | `test_passes`, T7 |
| AC12 no yes | `test_agent`, T6 |
| AC13 cap, failure | `test_agent`, T6 |
| AC14 no qmd | `test_qmd`, T5 |
| AC15 table | `test_score`, T4 |
| AC16 details file | `test_score`, `test_passes`; gap: F5 |
| AC17 samples | Cases: `test_questions`. A person's yes: none, F7 |
| AC18 fresh clone | `test_readme`, T8 |

## Gates
- Failed: `design` (F8), `sessions` (F6, F7).
- Not set: evals, contract, accessibility, performance, observability.
- `GATES.md` was filled by hand. The kairyn gates stage did not run.
- `BUILD.md` has no flags. Its open reviewer findings are F6, F7 and F8.

## Risky files
- `braaaain/methods/agent.py`: it spends money and sends note text to Anthropic.
- `braaaain/settings.py`: it keeps real scores out of the notes and this repo.
- `braaaain/sections.py`: an error here changes the score of each method.
- `braaaain/report.py`: the owner can publish its table.

## Findings
Fix F1-F3 before the first paid run.

- F1 (high): a crash after paid searches loses all scores, keyword and qmd included. The tool saves only at the end (`__main__.py:114`). Three triggers:
  - The model sends a grep pattern such as `a{99999999999999999999}`. `OverflowError` passes the `except` at `agent.py:223`. Deep brackets give `RecursionError` in the same way.
  - A ready question has no `question` field. `questions.py` does not check it, so `score.py:60` stops with a `KeyError`.
  - The output path is a file or is not writable. The tool finds this only after the run.
- F2 (high): a code block that opens on a list line (`- ` or `1. `, then three backticks) breaks rule 2. `sections.py:6` does not see the opening. A `#` comment in the block becomes a heading. The closing marks then open a block, so later headings are lost until the next marks. Right questions are refused, and results go to the wrong section.
- F3 (medium): the R2 stop protects only the copy of the repo that runs (`settings.py:9`). With the output in a second clone, real scores were written there and git showed them as new files. Another worktree has the same gap.
- F4 (medium): some wrong settings and questions give no error.
  - Two questions with the same `id` are both scored. The details file then has 2 lines for one `id`, version and pass.
  - An unknown method name, such as `grep`, is ignored.
  - When one notes folder is inside another, its notes lose their path in the outer folder. A right question is refused.
- F5 (medium): "incomplete" drops each finished search. After 2 good passes and 1 failure in pass 3, the details file has no agent line, and `add_to` cannot use the paid passes. The cost shows only on stderr.
- F6 (open check): no real qmd or model output was tested for AC5, and AC9 was not run with qmd. `DESIGN-CHOICES.md` needs AC9 before the merge.
- F7 (open check): no person confirmed that the samples are made up. This review saw no private item in them.
- F8 (low): `.gitignore` changed, but `DESIGN.md` does not name it. The new line keeps sample scores out of git. Accept it.
- F9 (low): the grep tool has no time limit. A pattern such as `(a+)+$` on a long line of one letter can hang the run. The time doubles with each letter.
- F10 (low): "Time per search" includes the 60 s wait before a retry (`agent.py:150`), so one busy reply changes the average.

## Areas checked
- Spending cap: no way past it was found with a normal number. The limit before each call uses request bytes and all output tokens; retries and timeouts count. `cap_usd = nan` is valid TOML and turns the cap off (`agent.py:189`). Refuse it with F4. The cap is per run, so `add_to` starts a new one.
- Read-only limits: no write and no read outside the notes was found. The tools use notes already in memory and open no file.
- Saved table: no question text, note name, heading or `id` was found. The qmd version is copied from qmd's output with no format check, and the model name from the settings. Read both before you publish a table. The details file holds each `id`: keep it private.

## After the review
This review ran outside the kairyn stage. The findings above describe the code before `17198e5`. A second review ran on them later; see below.

- Fixed in `17198e5`, each with a test that failed first: F1, F2, F3, F4, the `nan` cap, F5, F9 and F10.
- F3: the tool finds another copy of this repo by the file `braaaain/settings.py` in it. An old checkout without that file is not found.
- F9: the 5 second limit does not work on Windows.
- Open: F6 and F7. Accepted for the owner to confirm: F8.

## Second review
It read `0f7f19f` and found 7 points. The owner chose which to fix.

- Fixed in `7a9e601`, each with a test that failed first: Ctrl-C keeps the finished passes and the scores of the other methods, shows "incomplete" and ends with exit code 130; repeats are dropped before the cut to 5 places; notes folders are compared by their real paths.
- Tests added for behaviour that no test guarded: the cost of a timed-out call, the highest input price in the cap, an added run that failed, and a notes folder behind a link or in another letter case.
- Known limits, left as they are: the cap can be passed with a model whose price rises for long requests, such as Haiku 5.5; qmd never indexes folders named `node_modules`, `vendor`, `dist` or `build`; an old checkout without `braaaain/settings.py` is not recognised as this repo; a code block on a list line that is never closed hides later headings.
- F6: AC9 ran with the real qmd, by a worker, and its output is a test fixture. The model half of AC5 stays open until the first paid run.
- F7: the owner confirmed on 2026-12-24: "Yes, they are made up".
- No review ran on these last fixes.

Decision: pending

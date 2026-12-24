---
task: 2026-12-24-test-set
stage: gates
summary: "One row per gate, run by hand after the review fixes; the kairyn gates stage did not run."
---

# Gates

`design`, `commits` and `sessions` are built in. The exit code decides, then the gate's AI check if `checks:` has one. `not set` means no command: never a pass.

| Gate | Result | Exit | Check |
|---|---|---|---|
| design | fail | 1 | by hand: `.gitignore` changed, but DESIGN.md does not name it |
| commits | fail | 1 | by hand: `5eb6998` edits the qmd stand-in and was never red, because the tool already handled the recorded output |
| sessions | pass | 0 | by hand: a worker ran AC9, not a person; the owner confirmed AC17 |
| evals | not set | - | - |
| testing | pass | 0 | by hand: 156 tests |
| contract | not set | - | - |
| accessibility | not set | - | - |
| performance | not set | - | - |
| observability | not set | - | - |
| security | pass | 0 | by hand: the search, then 77 tests |

The kairyn gates stage did not run. The build stopped at its reviewer, on open checks that need a person, qmd or a paid call. These results come from the same commands and checks, run by hand.

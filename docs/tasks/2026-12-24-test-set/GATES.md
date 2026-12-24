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
| commits | pass | 0 | by hand |
| sessions | fail | 1 | by hand: AC9 and AC17 wait for a person |
| evals | not set | - | - |
| testing | pass | 0 | by hand: 143 tests |
| contract | not set | - | - |
| accessibility | not set | - | - |
| performance | not set | - | - |
| observability | not set | - | - |
| security | pass | 0 | by hand: the search, then 71 tests |

The kairyn gates stage did not run. The build stopped at its reviewer, on open checks that need a person, qmd or a paid call. These results come from the same commands and checks, run by hand.

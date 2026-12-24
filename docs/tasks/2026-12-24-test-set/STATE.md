---
task: 2026-12-24-test-set
title: "Test set"
stage: build
status: blocked
stages:
  grill: done
  requirements: done   # pending | in-progress | done
  design: done
  build: in-progress
  gates: pending
  review: pending
created: 2026-12-24T02:16:38Z
updated: 2026-12-24T05:57:42Z
---

# Log

Newest entry last. One entry per stage run or notable event.

- 2026-12-24T02:16:38Z [requirements] Task created. Idea: docs/backlog/20261224012918-test-set.md.
- 2026-12-24T02:18:06Z [grill] The owner did the grill on 2026-12-24, through the coordinator. Decisions D1-D9 are in CONCEPT.md. The owner approved the concept: "Approve". The time in the approval line is when it was recorded.
- 2026-12-24T02:18:06Z [requirements] REQUIREMENTS.md written: 18 requirements, with formats, rules and cost in REQUIREMENTS-DETAILS.md. Blocked: waits for the owner's approval and the answers to Q1-Q3.
- 2026-12-24T02:25:13Z [requirements] The owner approved the requirements on 2026-12-24, through the coordinator: "Approve with the fixes". Q1-Q3 are answered in REQUIREMENTS.md. The fixes are in the same change. The time in the approval line is when it was recorded.
- 2026-12-24T02:25:37Z [design] DESIGN.md and DESIGN-CHOICES.md written: option A, 8 slices, 18 criteria. No code, no paid call, qmd not installed. Blocked: waits for the owner's approval of the design.
- 2026-12-24T02:44:29Z [design] The owner approved the design on 2026-12-24, through the coordinator: "Approve the design", with each recommended choice. The time in the approval line is when it was recorded. `.kairyn/afk.yml` has its testing and security commands. Next: merge the pull request after the owner's yes, then the build. The build has not started.
- 2026-12-24T02:50:36Z [build] Build started.
- 2026-12-24T03:17:48Z [build] Blocked: limit build_usd $10 reached in a session: Reached maximum budget ($0.19). Spent $10.03 in build, $10.03 in this run. Last failed command: `python3 -m unittest tests.test_passes` exit 1 at the red check: stops at $25).\nText of your notes goes to Anthropic. Type yes to start:\n' ---------------------------------------------------------------------- Ran 18 tests in 1.660s FAILED (failures=22, errors=1)
- 2026-12-24T03:21:24Z [build] Resumed after a block.
- 2026-12-24T03:21:24Z [build] Build started.
- 2026-12-24T03:26:20Z [build] Blocked: the reviewer still objects after the fix round: AC5 is still only partly tested. It asks for recorded output of the 3 methods. Only keyword search runs for real; the qmd and grep agent results come from hand-written stand-ins, and `tests/fixtures/qmd.py:3-4` still says "nobody recorded a real run". No test checks the real qmd JSON or a real model answer.; AC9 is still not shown with a real qmd. `IndexTest` in `tests/test_qmd.py` uses the stand-in, and its own docstring says "as far as a stand-in can show it". DESIGN.md plans a manual run (add a note, score again, compare checksums of the user's own index), but BUILD.md and STATE.md record no such run. DESIGN-CHOICES.md says AC9 needs qmd installed before the build's pull request merges.; AC17 is still only partly covered. `SampleCasesTest` in `tests/test_questions.py` checks that each sample case is there, but BUILD.md and STATE.md do not record a person confirming that the samples are made up.; `.gitignore` is still changed (it adds `/samples/results/`), and no task in DESIGN.md names this file. The reason is sound: the README command writes its scores there, and they should not be committed.
- 2026-12-24T03:28:03Z [build] The reviewer's open findings need a person, qmd or a paid call: AC5 with real output, AC9 and AC17. By agreement through the coordinator, the gate commands and one review run by hand, outside the kairyn stages. See GATES.md.
- 2026-12-24T03:35:13Z [review] One review ran by hand: 10 findings. Fixed in 17198e5: F1 to F5, F9 and F10. Open for a person: AC5 with real output, AC9 and AC17. Cost of all sessions: $15.06 of the $20 that the owner approved. Waits for the owner's merge decision.
- 2026-12-24T04:33:47Z [review] A second review found 7 points; the 3 that the owner chose are fixed in 7a9e601. A worker ran AC9 with qmd 2.9.0. The owner confirmed AC17: "Yes, they are made up". Open: AC5 with real model output, until the first paid run. Waits for the owner's merge decision.
- 2026-12-24T05:57:42Z [requirements] The owner approved changes C1 (a stricter section rule for a title) and C2 (the details file has the places) on 2026-12-24, through the coordinator: "Yes, make the change". Both requirement files are updated. Built by hand, test first, outside the kairyn stages, in a pull request of its own.

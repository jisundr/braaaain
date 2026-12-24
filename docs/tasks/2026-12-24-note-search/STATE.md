---
task: 2026-12-24-note-search
title: "Note search"
stage: build
status: blocked
stages:
  grill: done
  requirements: done   # pending | in-progress | done
  design: done
  build: in-progress
  gates: pending
  review: pending
created: 2026-12-24T06:48:58Z
updated: 2026-12-24T09:19:00Z
---

# Log

Newest entry last. One entry per stage run or notable event.

- 2026-12-24T06:48:58Z [requirements] Task created. Idea: docs/backlog/20261224012919-note-search.md.
- 2026-12-24T06:48:58Z [grill] The owner did the grill on 2026-12-24, through the coordinator. Decisions D1-D13 are in CONCEPT.md. The owner approved the concept: "Approve". The time in the approval line is when it was recorded.
- 2026-12-24T06:48:58Z [requirements] REQUIREMENTS.md written: 18 requirements, with failure cases, scoring order and assumptions in REQUIREMENTS-DETAILS.md. Blocked: waits for the owner's approval and the answers to Q1-Q3.
- 2026-12-24T06:57:17Z [requirements] The owner approved the requirements on 2026-12-24, through the coordinator: "Approve". Q1-Q3 are answered. Approved with them: in the final check, qmd runs 3 times and this search has to beat its best run (D10, R17, A5). The time in the approval line is when it was recorded.
- 2026-12-24T06:57:17Z [design] DESIGN.md written, with choices in DESIGN-MODELS.md and DESIGN-INDEX.md, and the speed test, stops and cost in DESIGN-PLAN.md. Nothing was installed, downloaded or run. Blocked: waits for the owner's approval of the design.
- 2026-12-24T07:06:41Z [design] The owner approved the design on 2026-12-24, through the coordinator: "Approve the design", with each recommended choice, and "Yes, run the speed test". The time in the approval line is when it was recorded. Next: S0, by hand.
- 2026-12-24T07:26:45Z [design] S0 passed: 19 of 20 searches took up to 0.45 s at 10,000 sections and 0.51 s at 30,000. No network connection. No choice changes. Results in DESIGN-PLAN.md and SPEED.md. The build has not started. Blocked: waits for the owner's yes to merge the pull request.
- 2026-12-24T07:30:53Z [build] Resumed after a block.
- 2026-12-24T07:31:53Z [build] Build started.
- 2026-12-24T07:56:43Z [build] Blocked: T6 is marked (approval). Read it in DESIGN.md, then run /kairyn:build 2026-12-24-note-search approve T6 "<words>"
- 2026-12-24T08:04:05Z [build] Step 1 (T1 to T5) was reviewed by hand in 1 fresh session, because kairyn reviews only after all tasks. 9 findings, all fixed. See STEP-1.md. The pull request for step 1 is made by hand. T6 is not approved. Waits for the private scores of `keyword` and `search-1` and the merge decision of the owner.
- 2026-12-24T08:37:13Z [build] Step 1 is merged. The owner approved T6 on 2026-12-24, through the coordinator: "Yes, build step 2, up to $11". This does not cover T9. T6 to T8 were built by hand on a new branch, and reviewed in 1 fresh session: 8 findings, 7 fixed, 1 open. See STEP-2.md and DESIGN-CHANGES.md. Blocked: waits for the private scores of `search-1` and `search-2` and the merge decision of the owner. T9 is not approved.
- 2026-12-24T09:19:00Z [build] Step 2 is merged. The owner approved T9 on 2026-12-24, through the coordinator: "Yes, merge and build step 3, up to $11". Step 2 stays as an exception to R15; the rule and the goal in R16 do not change. T9 was built by hand on a new branch, with 50 sections in the second look, and reviewed in 1 fresh session: 8 findings and 2 more in the check of the fixes, 9 fixed, 1 accepted. See STEP-3.md and DESIGN-CHANGES.md. Blocked: waits for the private scores of `search-3`, the timing on the owner's notes and the merge decision of the owner. The goal and the final check are open.

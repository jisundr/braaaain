---
task: 2026-12-24-note-search
stage: build
summary: "Step 1 (T1 to T5): the review by hand, its fixes, the acceptance checks and the differences from the design."
---

# Step 1: review and checks

kairyn built T1 to T5 and stopped at T6. Its review and pull request come only after all tasks, so for step 1 they were done by hand. One fresh session reviewed the code. No person has confirmed anything here.

## Findings
Each fix is in edbbd16. The tests are in 17736cc; those for F1 to F5, F8, F9 and S2 failed before the fix.

| ID | Level | Finding | Now |
|---|---|---|---|
| F1 | high | An index path such as `notes/new/../../index` made the folder `new` in the notes. | Uses the real path. |
| F2 | medium | A notes folder given twice, or inside another one, gave a section twice. | Stops, as the scoring tool does. |
| F3 | medium | A folder with only its names readable stopped the search with a crash. | Names it, searches the others. |
| F4 | medium | A word in the title or heading path did not count 2 times. | Counts 2 times. |
| F5 | low | No message for indexing, or for an index made again. | 1 line, apart from the results. |
| F6, F7 | low | No test for `skip` in scoring, a notes folder in a skipped one, and an unreadable folder. | Tests added. The first 2 passed at once: the code was right. |
| F8 | low | A wrong name in `[search]` was ignored, so `skipped` for `skip` made a folder searchable. | Stops. |
| F9 | low | A question with accents as separate characters found nothing. | Finds it. |
| S1 | low | `steps.py` (C9) was missing. | Added. |
| S2 | low | The index has the text of the notes, but other users of the computer could open its folder. | A new folder is for the user only. |

S1 and S2 are from the worker, not from the review session.

## Acceptance checks
| Check | Step 1 |
|---|---|
| AC1, AC2, AC5, AC6, AC7, AC14 | pass |
| AC3 | pass for folders and skipped folders; the model comes with step 2 |
| AC4 | pass for checksums, and the tests block the network; the check with real models comes with step 2 |
| AC11 | pass for the rows with no model |
| AC12 | pass for `keyword` and `search-1` |
| AC15 | open: private scores |
| AC18 | open: made-up text passes; the owner's notes are not measured, and it counts after step 3 |
| AC8, AC9, AC10, AC13, AC16, AC17 | not yet: steps 2 and 3 |

Also run by hand, on made-up notes: 366 rounds of random changes, 58 searches killed halfway, and 2 searches at once. Each result was the same as with a new index, and no note changed. `keyword` gave the same places as 5f49fb6 for 300 questions on 2 sets of notes.

## Differences from the design
- The samples give the same places with a weight from 0 to 10, so they cannot set it. It stays at the 2 of the design.
- The index has a checksum file beside it, because SQLite does not notice all damage. The index is read once more at each search.
- `model` in `[search]` stops the tool until step 2 uses it.

## Speed
`tests/speed.py` on made-up text, 19 of 20 searches: up to 0.13 s at 10,000 sections and 0.28 s at 30,000.

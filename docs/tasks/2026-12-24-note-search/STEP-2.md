---
task: 2026-12-24-note-search
stage: build
summary: "Step 2 (T6 to T8): how it was built, the review and its fixes, the acceptance checks and the speed."
---

# Step 2: build, review and checks

Built by hand on 2026-12-24, not with `/kairyn:build`: at about $3.25 per slice the run and a review do not fit in the $11 of the owner, and kairyn reviews only after T9. The tests were committed first and failed on the code before. T6 to T8 share 1 test commit and 1 code commit. No person has confirmed anything here.

| Part | Tests, failing | Code |
|---|---|---|
| Common words in step 1 | e5c3263 | 37ad8bc |
| T6 to T8 | 9cad466 | df0964c |
| Fixes of the review | fe12ab2, 543c741 | 6ab18f9, e8f4c48 |

## Findings
One fresh session reviewed the change, then checked the fixes again. It found that the fix of F5 did not renew old vectors and missed 2 forms of image data. Both are fixed after that, with a test.

| ID | Level | Finding | Now |
|---|---|---|---|
| F1 | medium | One kind of damage to the vectors file stopped each search and scoring run with a crash. | Makes the file again. |
| F2 | medium | 8 rules had no test that fails without them, such as the checksum of a vector. | 5 have a unit test. 3 are in the code that runs the real model: `tests/real_model.py` checks them by hand. |
| F3 | low | A vectors file that cannot be written stopped the search with a crash. | Keyword results and a message; "not run" in scoring. |
| F4 | low | Ctrl-C showed a long error. | 1 word, and the work so far is kept. |
| F5 | low | An image inside a note as text (base64) took a minute or more. | Its data is left out of the search by meaning. |
| F6 | low | A wrong byte in a question stopped the search by meaning. | Works. |
| F7 | low | "IT", "US" and "WHO" count as common words. | Open: the list is fixed, as asked. Step 2 still reads the whole question. |
| F8 | low | The README did not name macOS 14. | It does. |

## Acceptance checks
| Check | Step 2 |
|---|---|
| AC3, AC10 | pass |
| AC4 | pass: 5 searches with the real model, 0 connections in 45 looks, and the same results with the network blocked. `lsof` was used, not `nettop`. |
| AC8 | pass with the real model: "Which plants get thirsty?" finds the section about watering, and finds nothing by words |
| AC11, AC12, AC13 | pass for steps 1 and 2 |
| AC1, AC2, AC5, AC6, AC7, AC14 | still pass |
| AC15 | open: private scores |
| AC18 | open: made-up text passes; the owner's notes are not measured, and it counts after step 3 |
| AC9, AC16, AC17 | not yet: step 3 |

## Speed
`tests/speed.py` on made-up notes, Apple M4 Pro, on power, with other programs running:

| Sections | 19 of 20 searches | First index |
|---|---|---|
| 1,000 | 0.27 s | 27 s |
| 10,000 | 0.45 s | 2 min 25 s |
| 30,000 | 0.53 s | 10 min 27 s |

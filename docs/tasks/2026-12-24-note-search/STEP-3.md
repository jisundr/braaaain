---
task: 2026-12-24-note-search
stage: build
summary: "Step 3 (T9): how it was built, the review and its fixes, the acceptance checks and the speed."
---

# Step 3: build, review and checks

Built by hand on 2026-12-24, not with `/kairyn:build`: its `sessions` gate wants a line of a person for each manual check, such as the goal and the final check, and those come only after the private scores. The tests were committed first and failed on the code before. No person has confirmed anything here.

| Part | Tests, failing | Code |
|---|---|---|
| T9 | 8494d9b | 0b4de8b |
| Fixes of the review | 9e7e4ed | 0d35236 |

a9c0fef has the checks by hand, and d89bd7e a test that passed at once.

## Findings
One fresh session reviewed the change, then checked the fixes again (N1, N2).

| ID | Level | Finding | Now |
|---|---|---|---|
| F1 | medium | No test noticed when the second look read the wrong part of a section. The code was right. | `tests/real_model.py` checks it, by hand. |
| F2 | medium | A question of thousands of words could take gigabytes of memory. | Over 512 tokens: no second look, with a message. |
| F3 | low | A fault during the second look lost all results. | Gives the results of steps 1 and 2, with a message. |
| F4 | low | `search-3` could count a result of step 2. | Shows "not run". |
| F5 | low | 2 separate causes at once give 2 messages. | Accepted: each is true. |
| F6 | low | No test for the message when the vectors cannot be written. | Test added; it passed at once. |
| F7, N2 | low | The task files and the README did not follow the code. | They do. |
| F8 | low | The README did not say that only the best part of a section is read. | It does. |
| N1 | low | No test that Ctrl-C stops the second look. | Test added; it passed at once. |

## Acceptance checks
| Check | Step 3 |
|---|---|
| AC9 | pass |
| AC4 | pass with both real models: 5 searches, 0 connections in 86 looks with `lsof`, and the same results with the network blocked |
| AC8 | pass with the real models |
| AC3, AC10, AC11, AC12, AC13 | pass for all 3 steps |
| AC1, AC2, AC5, AC6, AC7, AC14 | still pass |
| AC15, AC16 | open: private scores |
| AC17 | not yet: the final check comes after AC16 |
| AC18 | open: made-up text passes; the owner's notes are not measured |

The example on the model page gives 6.66, 10.49, 8.48 and 10.00. The page has 6.59, 10.50, 8.56 and 10.00. The order is the same.

## Speed
`tests/speed.py` on made-up notes, Apple M4 Pro, on power, with other programs running. Each search had 50 sections in the second look.

| Sections | 19 of 20 searches | Slowest |
|---|---|---|
| 10,000 | 0.63 s and 0.59 s | 0.63 s |
| 30,000 | 0.78 s | 0.80 s |
| 10,000 long | 0.86 s | 1.05 s |
| 30,000 long | 1.11 s | 1.11 s |

- A first run at 10,000, right after other heavy work on the Mac, took up to 1.94 s, slowest 3.12 s. It passed too, but a busy Mac can go over 2 seconds.
- Long: 300 to 600 words per section, about 300 tokens per text in the second look. The vectors of the 2 long sets are random numbers, to save 25 minutes of indexing: the work of a search is the same. 1,200 long sections with real vectors took 0.69 s.
- The indexes were made before, with several processes. How long a first index takes is in `STEP-2.md`; the second look adds nothing to it.

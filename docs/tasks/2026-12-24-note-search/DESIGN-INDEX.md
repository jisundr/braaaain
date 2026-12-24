---
task: 2026-12-24-note-search
stage: design
summary: "Choices C5 to C9: where vectors live, joining the lists, the 2 seconds, a correct index and separate steps."
---

# Design choices: index, joining and speed

A vector is the 384 numbers of one part (C2). Numbers with `(guess)` are not measured.

## C5: Where are the vectors, and how are they compared?
One vector takes 384 x 4 bytes = 1.5 KB. A full comparison multiplies each stored number once.

| Sections | Parts at 1.3 (guess) | Vector file | Multiplications |
|---|---|---|---|
| 10,000 | 13,000 | 20 MB | 5 million |
| 30,000 | 39,000 | 60 MB | 15 million |

With 5 to 15 sections per note (guess), 2,000 notes are in this range. NumPy, which C1 installs, needs 3 ms for 15 million. Reading the vectors takes longer: 70 ms (both measured in S0).

| Option | Good | Bad |
|---|---|---|
| **A. SQLite file, compare all with NumPy (recommended)** | No new package. Exact: it never misses the closest one. SQLite handles crashes. | Slower with size. Past about 200,000 parts (guess) it needs another way. |
| B. Plain NumPy file | Loads fastest. | A crash can leave the file and the notes list different. We write that safety ourselves. |
| C. Vector database: LanceDB, or the add-on `sqlite-vec` | Made for millions. | LanceDB adds 188 MB. `sqlite-vec` says "pre-v1, expect breaking changes", and some Mac Pythons cannot load add-ons. |

Say it like this: "At my size, comparing everything is exact and takes milliseconds. A vector database solves a problem I do not have."

## C6: How do 2 lists become one?
| Option | Good | Bad |
|---|---|---|
| **A. By place: each list gives 1 / (60 + place), then add (recommended)** | No tuning. A section that is high in both lists wins. qmd uses the same formula. | It ignores how much better number 1 is than number 2. |
| B. Add the scores | Uses that difference. | The 2 scores have other scales. Each weight has to be tuned, and 21 questions are too few for that. |
| C. Let the second look sort it out | No formula. | Step 2 then needs step 3, so neither can be dropped alone. |

The best 50 of each list go in. Corrected after the approval: qmd's formula also has a bonus, see `DESIGN-CHANGES.md`. Say it like this: "Two judges, and I add up their rankings, not their marks."

## C7: How is the answer there in 2 seconds?
| Option | Good | Bad |
|---|---|---|
| **A. Load only what is needed at each start (recommended)** | Nothing keeps running. Each search uses the current code and notes. | About 0.5 s each time (measured in S0). |
| B. A helper process that stays for 10 minutes after a search | Next searches take about 0.3 s (worked out from S0). | The first is as slow as A. It holds about 300 MB of memory (guess). It can crash, keep old code after an update, and other programs can talk to it. |
| C. A with less work: 10 sections in the second look, or a smaller model | Still simple. | It can find less. |

S0 passed, so B and C are not needed. Say it like this: "I measured it first, and I do not need a helper."

## C8: How does the index notice changes and stay right?
**Notice:**

| Option | Good | Bad |
|---|---|---|
| **A. Compare size, change times and file number of each note (recommended)** | 13 ms for 4,500 notes (measured in S0). It reads only changed notes. | Trusts the disk's change time. macOS sets it at each write. |
| B. Read each note each time | Trusts nothing. | Slower with each note. |
| C. A program that watches the folder | No check at the search. | It has to run all the time, and it misses changes while it is off. |

**Stay right:**
- One update is one SQLite transaction: after a crash, all of it is there or none.
- Only one process updates, behind a lock file. The system frees the lock if the process dies. A second search waits, then checks again.
- A damaged file or an old index version: the tool makes a new file, then puts it in place of the old one.
- Vectors are in a second file. Their key is the text itself (a hash) and the model. So a vector never belongs to old text or another model, and a stopped first index goes on where it was.

Say it like this: "The index is only a copy. I can delete it at any time, and the next search makes it again."

## C9: How does each step stay separate?
| Part | File in `braaaain/search/` | Gives |
|---|---|---|
| Index | `index.py` | Sections, up to date |
| Step 1 | `keywords.py` | A list of sections, best first |
| Step 2 | `meaning.py`, `vectors.py`, `join.py` | A list, then 1 joined list |
| Step 3 | `second_look.py` | The same sections in a new order |
| Models, for steps 2 and 3 | `models.py`, `runner.py` | Download and run |

The steps do not import each other. `steps.py` is the only file that lists them. To drop a step: delete its files, tests, score row and its line in `steps.py`. Without step 2, step 3 reorders the keyword list. If both go, the model files go too, and the tool needs no package.

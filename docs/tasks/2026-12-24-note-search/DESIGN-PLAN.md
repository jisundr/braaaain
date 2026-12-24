---
task: 2026-12-24-note-search
stage: design
summary: "Measured time budget, the passed speed test S0, build stops, cost guess, setup, small choices, risks and sources."
---

# Design plan: speed, stops and cost

## Time budget of one search
Measured in S0 on 2026-12-24: Apple M4 Pro, 24 GB, macOS 27.2, on power, Python 3.12. All 3 steps, index current. Middle value of 20 runs, in seconds.

| Part | Guess | 10,000 sections | 30,000 sections |
|---|---|---|---|
| Start Python and the tool | 0.10 | 0.02 | 0.02 |
| Check the notes for changes | 0.05 | 0.01 | 0.01 |
| Load NumPy, ONNX Runtime and tokenizers | 0.25 | 0.04 | 0.04 |
| Keyword search | 0.05 | 0.01 | 0.04 |
| Load model 1, turn the question into a vector | 0.22 | 0.06 | 0.06 |
| Read and compare the vectors | 0.08 | 0.03 | 0.07 |
| Load model 2 | 0.20 | 0.08 | 0.08 |
| Second look at 20 sections | 0.32 | 0.14 | 0.10 |
| Join and print | 0.03 | 0.00 | 0.00 |
| **Whole command** | **1.30** | **0.40** | **0.45** |

A `python3` from a version manager (pyenv) adds 0.11.

## S0: the speed test: passed
`SPEED.md` has the versions, checksums and the way it was measured. The test code is deleted.

| Rule | Result | |
|---|---|---|
| 19 of 20 runs up to 1.5 s at 10,000 | 0.45 s, slowest 0.46 | Pass |
| 19 of 20 runs up to 2.0 s at 30,000 | 0.51 s, slowest 0.53 | Pass |
| No network connection | 0 in 168 looks at 3 searches. It also works with the network blocked. | Pass |
| Second look as on its model page | Same order; each score within 0.1 | Pass |

- First search after 7 minutes of rest: 0.46 s. First search with newly copied files, as after an install: 1.8 s. After a restart of the Mac: not measured.
- Second look at 40 sections instead of 20: 0.65 s at 30,000.
- Longer sections in the second look (about 310 tokens each): 0.51 s.
- Memory of one search: about 0.6 GB.
- First index with vectors: 7 minutes for 30,000 sections, so about 2.5 for 10,000.

What this changes:
- No helper process and no "less work" try are needed. No choice changes.
- Index in groups of 4 parts: as fast as 32, with 0.5 GB of memory and not 1.7.
- Keep vectors in a normal SQLite table: 79 MB for 30,000 sections. A table sorted by key (`WITHOUT ROWID`) took 179.
- Open for the owner: there is time for more work in the second look. Recommended: keep 20. Look at it again only if step 3 misses questions.

## Stops for the private scores
1. After S0: done, passed.
2. After T5: step 1 is finished and usable. The build stops at T6 `(approval)`. The coordinator scores step 1 and `keyword`, and runs `tests/speed.py`.
3. After T8: the build stops at T9 `(approval)`. Score step 2, then keep or drop it.
4. After T9: the build stops at the merge decision. Score step 3, keep or drop it, then goal, speed and final check.

To go on: `/kairyn:build 2026-12-24-note-search approve T6 "<words>"`. A dropped step is removed before the next approval. The `commits` gate can object to the deleted tests; then a person checks that commit.

## Cost guess
The first task cost about $26 for 8 slices, all chats, sessions and reviews counted: about $3.25 per slice, at list price.

| Part | Slices | Guess |
|---|---|---|
| S0 | by hand | $3 |
| Step 1 | T1 to T5 | $16 |
| Step 2 | T6 to T8 | $10 |
| Step 3, review and final check | T9 | $6 |
| **Total** | | **$35, range $30 to $50** |

Each stop is a place to end with a tool that works. A run after a stop has new limits in `.kairyn/afk.yml`: $10 per build, $20 per run.

## Before the build
1. Done: the owner approved this design, and S0 passed.
2. The owner approves the merge, because the build starts from `main`.

## Small choices
- Commands: `python3 -m braaaain search <settings> "<question>"`, with `--json`; `python3 -m braaaain download <settings>`. Scoring stays `python3 -m braaaain <settings>`.
- Settings: a `[search]` table with `skip`, `model` and `folder`. Without `folder`, index and models go in `.cache/braaaain` in the home folder.
- Score rows: `search-1`, `search-2` and `search-3`, each with the steps up to that number.
- Keyword ranking: SQLite FTS5 as in `keyword`. A word in the title or heading path counts 2 times (guess). It is set on the samples, never tuned on private questions.
- Download: fixed versions from Hugging Face, checked by SHA-256, and moved in place only when complete.

## Changes after the approval
- 2026-12-24, step 1: very common English words (what, is, the, how, do and so on) are left out of the keyword search, with a fixed list in `keywords.py`. If only common words are left, it searches with all of them. The words in the notes and the `keyword` method stay as they are. The coordinator asked for it together with the owner's words for step 2: "Yes, build step 2, up to $11".

## Risks
- The 2 seconds are measured on one new, strong Mac with made-up text. Older Macs, battery power and a restart are not measured. The real code can be slower.
- Public model scores are for web text, not for notes. Only the private scores decide.
- Mac with Apple silicon and macOS 14, or Linux. Windows has no such lock file; it needs other code.
- An old ONNX Runtime gets no fixes. Check its privacy page before each update.

## Sources
- Packages: pypi.org pages of onnxruntime, tokenizers, fastembed, torch, sentence-transformers, lancedb, sqlite-vec.
- Usage events: `docs/Privacy.md` in github.com/microsoft/onnxruntime at v1.28.0, v1.29.0 and v1.32.0.
- tokenizers 1.0: migration guide and roadmap in github.com/huggingface/tokenizers.
- Models and scores: huggingface.co pages of each model; the C3 table is on the ettin-reranker-32m-v1 page.
- Joining: README of github.com/tobi/qmd. SQLite: sqlite.org/fts5.html and wal.html.

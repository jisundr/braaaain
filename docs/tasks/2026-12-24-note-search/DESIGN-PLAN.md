---
task: 2026-12-24-note-search
stage: design
summary: "Time budget, the speed test S0 with its stop rule, build stops, cost guess, setup, small choices, risks and sources."
---

# Design plan: speed, stops and cost

## Time budget of one search
All 3 steps, 30,000 sections, index current. Each number is a guess until S0.

| Part | Seconds |
|---|---|
| Start Python and the tool | 0.10 |
| Check the notes for changes | 0.05 |
| Load NumPy, ONNX Runtime and tokenizers | 0.25 |
| Keyword search | 0.05 |
| Load model 1, turn the question into a vector | 0.22 |
| Read and compare the vectors | 0.08 |
| Load model 2 | 0.20 |
| Second look at 20 sections: 0.08 at 267 per second, times 4 for longer text | 0.32 |
| Join and print | 0.03 |
| **Total** | **1.30** |

0.70 s is left. Step 1 alone: about 0.25. Steps 1 and 2: about 0.8. The first search after a restart of the Mac is slower.

## S0: the speed test
By hand, in a temporary folder. The code is thrown away; the numbers go in `SPEED.md` in this folder.

1. Install the packages of C1. Download the 2 models of C2 and C3 (about 56 MB with their word lists).
2. Make 10,000 and 30,000 sections of made-up text, with random vectors.
3. A small script does each part of the budget. Start it 20 times, one after the other, for each size.
4. Also: time 1,000 real vectors, compare the example of the C3 model page, and watch for network connections.

| Result: 19 of 20 runs | Then |
|---|---|
| Up to 1.5 s at 10,000 and up to 2.0 s at 30,000 | **Pass.** T1 starts. |
| Slower | Use C7 option C and run S0 once more, with the same rule. |
| Still slower, or any network connection | **Stop.** The owner decides: helper process, smaller goal, or no step 3. |

1.5 leaves 0.5 s for the real code.

## Stops for the private scores
1. After S0: the coordinator reads `SPEED.md`.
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
1. The owner approves this design, and says yes to the install and download in S0.
2. S0 passes on this branch. Then the owner approves the merge, because the build starts from `main`.

## Small choices
- Commands: `python3 -m braaaain search <settings> "<question>"`, with `--json`; `python3 -m braaaain download <settings>`. Scoring stays `python3 -m braaaain <settings>`.
- Settings: a `[search]` table with `skip`, `model` and `folder`. Without `folder`, index and models go in `.cache/braaaain` in the home folder.
- Score rows: `search-1`, `search-2` and `search-3`, each with the steps up to that number.
- Keyword ranking: SQLite FTS5 as in `keyword`. A word in the title or heading path counts 2 times (guess). It is set on the samples, never tuned on private questions.
- Download: fixed versions from Hugging Face, checked by SHA-256, and moved in place only when complete.
- First index with vectors: 10,000 sections take about 2 to 3 minutes, 30,000 about 7 to 9 (guess, from a like model at 76 texts per second).

## Risks
- The 2 seconds: no part is measured.
- Public model scores are for web text, not for notes. Only the private scores decide.
- Mac with Apple silicon and macOS 14, or Linux. Windows has no such lock file; it needs other code.
- An old ONNX Runtime gets no fixes. Check its privacy page before each update.

## Sources
- Packages: pypi.org pages of onnxruntime, tokenizers, fastembed, torch, sentence-transformers, lancedb, sqlite-vec.
- Usage events: `docs/Privacy.md` in github.com/microsoft/onnxruntime at v1.28.0, v1.29.0 and v1.32.0.
- tokenizers 1.0: migration guide and roadmap in github.com/huggingface/tokenizers.
- Models and scores: huggingface.co pages of each model; the C3 table is on the ettin-reranker-32m-v1 page.
- Joining: README of github.com/tobi/qmd. SQLite: sqlite.org/fts5.html and wal.html.

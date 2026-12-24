---
task: 2026-12-24-note-search
stage: design
summary: "Choices C1 to C4: the library that runs the models, the 2 models, and sections longer than a model can read."
---

# Design choices: library and models

Read on 2026-12-24 in the sources at the end of `DESIGN-PLAN.md`. Sizes are for a Mac with Apple silicon, unpacked. S0 installed and ran the recommended options.

## C1: What runs the models inside the tool?
| Option | Good | Bad |
|---|---|---|
| **A. ONNX Runtime and `tokenizers`, used directly (recommended)** | About 150 MB. Made only to run models, so it starts with less. | We write about 100 lines (guess) to turn text into numbers and back. |
| B. FastEmbed 0.10.0 | About 160 MB. Those lines are ready-made. | One more layer. It does not run the second-look model of C3 without extra code. |
| C. sentence-transformers with PyTorch | The least code, and most models work. | About 800 MB. Loading PyTorch alone can take a second or more (guess). |

llama.cpp for Python has no ready Mac file on PyPI, so each user has to compile it.

**Pin ONNX Runtime to 1.28.0.** From 1.29 on, its privacy page names Mac: the official files send usage events to Microsoft, on by default. In 1.28 only Windows does this. The tool also sets `ORT_DISABLE_TELEMETRY=1`. The price: no newer fixes until we check a later version.
Pin `tokenizers` to 0.23.3: version 1.0 came out on 2026-12-15 and dropped features.

Say it like this: "I took the smallest engine, in a version that sends nothing home."

## C2: Which model searches by meaning?
It turns a text into 384 numbers. Close meaning gives close numbers. The score is the public MTEB retrieval test: higher is better.

| Option | Size | Licence | Reads at most | Score | Speed |
|---|---|---|---|---|---|
| **A. snowflake-arctic-embed-s (recommended)** | 34 MB | Apache 2.0 | 512 tokens | 51.98 | 12 layers |
| B. bge-small-en-v1.5 | 133 MB; 34 MB in a copy by others | MIT | 512 | 51.68 | 12 layers |
| C. all-MiniLM-L6-v2 | 23 MB | Apache 2.0 | 256 | 41.95 | 6 layers: about 2 times faster (guess) |

A and B are equal in quality. A has the small file from its own makers. The small files are rounded ("int8"); the scores are for the full files. The makers of A published these scores.

Say it like this: "Best public score for its size, small file from the makers, free licence."

## C3: Which model takes the second look?
It reads the question and a section together. That is slower and more exact, so it sees only the best 20. The score is MTEB retrieval after reordering. Pairs per second are on a desktop processor (Intel i7-13700K).

| Option | Size | Licence | Score | Pairs per second |
|---|---|---|---|---|
| **A. ettin-reranker-17m-v1 (recommended)** | 17 MB | Apache 2.0 | 0.558 | 267 |
| B. ms-marco-MiniLM-L6-v2 | 23 MB | Apache 2.0 | 0.508 | 144 |
| C. ettin-reranker-32m-v1 | 32 MB | Apache 2.0 | 0.578 | 93 |

A is better and faster than B, the well-known one. Its makers did the test. Its bad side: the last small layers seem to be in separate files (the file sizes show this), so we do that sum ourselves, about 10 lines (guess). S0 did this sum: same order as the example on the model page, each score within 0.1.

Say it like this: "It reads only 20 sections, so I can pay for a careful reader."

## C4: What if a section is longer than the model reads?
512 tokens are about 350 English words (guess).

| Option | Good | Bad |
|---|---|---|
| **A. Cut it into parts that overlap a little (recommended)** | All text is searched. A section counts as good as its best part. | More parts to store: about 1.3 per section (guess). |
| B. Read only the start | Simplest. | The answer at the end of a long section is never found by meaning. |
| C. A model that reads 8,000 tokens | No cutting. | One set of numbers for much text is vague, and slower. |

A part has up to 300 words, 40 of them from the part before, with the title and heading path in front. If it still has over 512 tokens, it is cut in half. The second look reads the best part. The user still gets the section, once.

Say it like this: "Long sections are read in pages, and the best page counts."

## Changing the model
The setting takes a name from a short list in the tool: C2 A, B and C. Each has a fixed version, checksum and way of use. A free choice from the internet can load a model that gives wrong results with no error.

---
task: 2026-12-24-test-set
stage: design
summary: "Main design choices with options, trade-offs and one recommendation each, plus small choices and steps before the build."
---

# Design choices: Test set

`DESIGN.md` has the choice of language and shape. Docs were read on 2026-12-24. Nobody ran qmd or a paid call.

## C1: How does plain keyword search rank sections?
| Option | Good | Bad |
|---|---|---|
| **A. SQLite FTS5 (recommended)** | Part of the SQLite in Python; checked on one Mac. Ranks with BM25, a well-known formula: rare words count more. | Its word-ending rule ("notes" = "note") is for English only. |
| B. Our own BM25 code | Each step is visible. | More code to test, for the same formula. |
| C. `qmd search` | No code for us. | Needs qmd, so the samples do not run without an install. Two baselines then share one tool. |

Say it like this: "The baseline is a standard formula that nobody tuned for my notes."

## C2: What runs the grep agent?
| Option | Good | Bad |
|---|---|---|
| **A. Our own loop on the Claude API (recommended)** | The model gets 2 tools only: grep and read, both held inside the notes folders. We see the cost after each call, so the cap works before the next one. | We write and test about 150 lines (guess). |
| B. Claude Agent SDK | Loop, Grep and Read are ready-made. | Its docs say the budget is an estimate that a run can pass. Its own instructions and settings also change the score. |
| C. Claude Managed Agents | Anthropic runs the loop. | The notes have to be uploaded, or we still write the tools. The session history stays there until someone deletes it. |

Say it like this: "I can list each thing the agent sees and does, and the cap is mine."

## C3: Where does the qmd index for the test live?
| Option | Good | Bad |
|---|---|---|
| **A. A named index, `qmd --index <name>` (recommended)** | A documented option. Own config and index files; the 2 GB of models are shared. | The files are in qmd's own folders, beside the user's index. |
| B. Our own folder, set with `INDEX_PATH` and `QMD_CONFIG_DIR` | Each file is in one Braaaain folder. | The qmd source calls both settings "for testing", so they can change. |
| C. The user's own index | No second index. | Breaks R9. It also runs the user's update commands, for example `git pull`. |

Say it like this: "The test never touches the index I use each day."

## C4: How do the other 2 passes join the first one?
| Option | Good | Bad |
|---|---|---|
| **A. Add them to the saved run (recommended)** | The first $3 is not lost: 2 more passes cost about $6. | The tool has to check that questions, notes, model and prompt are the same. If not, it refuses. |
| B. Run 3 new passes | Simplest code. | About $9 more, and the first pass is thrown away. |
| C. Stay at 1 pass | About $0 more. | No lowest and highest score, so luck stays hidden. |

Say it like this: "I pay for a pass once, and I only add to it when the test is the same."

## Small choices
- Settings: one TOML file, named on the command line. Python reads TOML without a package.
- With topic: the question, a space, then the `context`.
- Agent model settings: effort `medium`, set in the settings file. No fallback model, so one model gives the score.
- Agent answer: up to 5 places as JSON, best first. A search has at most 20 model calls. The last one has no tools, so it has to answer.
- Agent cap: before each call, the tool adds the most that call can cost. If the total passes the cap, it stops.
- Failed agent search: 1 retry, then "incomplete". A retry counts toward the cap.
- Safety stop: a run on anything but `samples/` cannot write inside this repo.
- Publishing: the tool has no publish command. When the owner says yes, a person copies the totals table by hand.
- qmd: it runs only when the settings choose it, because its first use downloads the models. Before the searches, the tool runs `qmd update` and `qmd embed` on its own index. That time is not in "time per search".

## Before the build
1. The owner approves `DESIGN.md`. The pull request merges, because the build starts from `main`.
2. `.kairyn/afk.yml` gets a `testing` and a `security` command. Both are empty now, and the build does not start without them.

## Before the real run
1. The owner installs qmd (about 2 GB of models). AC9 needs it too, before the build's pull request merges.
2. The owner sets up a Claude API account with credit. The tool reads the key from the environment and never saves it.

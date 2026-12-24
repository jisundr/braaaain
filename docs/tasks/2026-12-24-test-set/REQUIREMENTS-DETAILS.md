---
task: 2026-12-24-test-set
stage: requirements
summary: "Question format, section rules, score table, grep agent cost and qmd facts for REQUIREMENTS.md."
---

# Details: Test set

## Question format
A JSONL file, one question per line. Other fields have no effect on the score.

| Field | Meaning |
|---|---|
| `id` | A unique name. |
| `question` | The exact words, typos included. |
| `context` | The missing topic, or empty. If empty, one search counts for both versions. |
| `in_notes` | false when the notes do not answer it. |
| `expected` | A list of `note` (path in the notes folder, `.md` optional), `heading` (no `#`, or empty) and optional `occurrence` (1 is the first copy). |
| `answer_checked` | true when the owner confirmed `expected`. |

The tool refuses a question when:
- `answer_checked` is false or missing
- `in_notes` is true and `expected` is empty
- an expected note or heading is not in the notes
- an expected heading is in the note twice and `occurrence` is missing; the reason lists the line of each copy

## Section rules
1. Each method gives a note and a line. The line belongs to the nearest heading above it, of any level.
2. A `#` line in a code block or front matter is not a heading.
3. An expected section runs from its heading to the next heading of the same or a higher level.
4. Headings match in any letter case, with extra spaces ignored.
5. An empty expected `heading` means the text before the first heading. In a note with no headings, it means the whole note.
6. Two copies of a heading are two sections. `occurrence` says which one is right.
7. A result with a note or line that does not exist keeps its place and is wrong.

## Score table
Made-up numbers:

| Method | As asked | With topic | Lowest-highest, as asked | Lowest-highest, with topic | Time per search | Cost |
|---|---|---|---|---|---|---|
| Keyword | 4 of 10 (40%) | 5 of 10 (50%) | - | - | 0.1 s | $0 |
| Grep agent, 3 passes | 6.3 of 10 (63%) | 7.0 of 10 (70%) | 6-7 | 7-7 | 40 s | $5 |
| qmd | not run | not run | - | - | - | - |

Under the table: the date, qmd version, agent model, counts of scored, refused and no-answer questions, and a fingerprint of the questions and of the notes. Compare two scores only when both fingerprints are the same.

## Sample cases
A note with no headings, a note with the same heading twice, a question with `context`, a question with no answer in the notes, and an unchecked question.

## Cost and time of the grep agent
Nothing paid ran. Token counts and times are guesses `(guess)`; the first pass gives real ones.

- One search on Claude Sonnet 5.6: 8 model calls, 27,000 new input tokens, 105,000 cached tokens, 3,200 output tokens, 40 s (guess).
- Prices per million tokens on 2026-12-24 (Claude pricing page): cache write $2.50, cache read $0.10, output $10. One search: about $0.11.
- One pass: at most 60 searches (30 questions, 2 versions), about $7 and 40 minutes.
- One full run, 3 passes: at most 180 searches, **about $20 and 2 hours**. With 4 searches at a time: about 30 minutes.
- With 3 times the tokens, a full run costs about $60. The $25 cap stops it first.
- The same tokens cost about $40 on Claude Opus 5.6 and about $1 on Claude Haiku 5.5.

## qmd facts
Read on 2026-12-24 in the README and source of https://github.com/tobi/qmd at v2.9.0. Nobody ran qmd for this task.

- It needs Node 22 or Bun 1.0, Homebrew SQLite on macOS, and about 2 GB of models. By default, everything runs on the user's machine.
- `qmd query` mixes keyword and meaning search, then a local model ranks the results. The docs call it best quality. `qmd search` is keyword only.
- JSON output has a `file` and a `line`. qmd changes special characters in the paths it shows; `--full-path` gives the real path.
- It returns at most one result per note.
- The `line` is the line with the most question words in the best chunk. It can be under a nearby heading, which counts against qmd.

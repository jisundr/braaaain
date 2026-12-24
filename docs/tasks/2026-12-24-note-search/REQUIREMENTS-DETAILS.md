---
task: 2026-12-24-note-search
stage: requirements
summary: "Output fields, failure cases, scoring order, speed check, open questions and model facts for REQUIREMENTS.md."
---

# Details: Note search

## Fields of a result
Text, note title, heading path, date and where the date is from, notes folder, note path, first line. Fewer than 5 matches give fewer results. A section is there once.

## Missing or wrong
The tool says what happened in 1 message, apart from the results.

| Case | What the tool does |
|---|---|
| No model, or the answer was "no" | Gives keyword results and says that search by meaning is off. |
| No internet, model on disk | Works as normal. |
| No internet, no model | Gives keyword results. A part of a download is never used. |
| Notes folder not found | Stops with an error and keeps the index: the notes are not "deleted". |
| Skipped folder not found | Stops with an error: a typing error must not make a folder searchable. |
| No notes in the folders | Says so, with 0 results. |
| One note cannot be read | Names it and searches the others. |
| Model changed in the settings | Never compares data of 2 models. Makes the model data again; asks first if the new model needs a download. |
| Index damaged or from an older version | Makes it again from the notes. |
| Stopped halfway, or 2 searches at once | The next search, or both, give the same results as on a new index. |

## Order of scoring
1. Score `keyword` and step 1. Then add step 2, then step 3. Each is compared with the best one kept so far.
2. After step 3, compare with the goal. If the search misses it, stop and decide with the owner. (D8)
3. If the search reaches the goal, freeze the code and settings. Then do the final check once, for this search and qmd in 1 scoring run.
4. Final-check questions that were used are no longer unseen. They cannot prove a later version.

## Speed check (if Q1 is accepted)
- Time from the start of the command to its last output, models loaded, index current. The check for changed notes counts.
- Not in it: the download, the first index and indexing of changed notes. The tool shows that it is indexing.
- 20 questions, one after the other: 19 of 20 take 2.0 seconds or less.
- Run it twice on the owner's Mac: on the owner's notes, and on 10,000 made-up sections `(guess)` that a script makes.
- "Time per search" in the score table is another number: there, the models load once for all questions.

## Open questions
- Q1: What do the 2 seconds cover? **Recommended:** all of it, from Enter to the answer, on your own notes. An AI starts the command again for each question, so you wait for that each time.
- Q2: If step 1 or 2 already finds 12, do we still build the rest? **Recommended:** yes, try all 3. The goal is a minimum, and the final check against qmd works only once.
- Q3: Which date does a result show? **Recommended:** the date written in the note's properties, else in its file name, else the day the file last changed, marked as such. A sync can change that last one.

## Assumptions
| ID | Assumption | Owner |
|---|---|---|
| A1 | The command takes a settings file and a question. An AI uses the same command, with JSON. The scoring command stays as it is. | owner |
| A2 | Steps 2 and 3 can need 1 model each: 1 question covers both. With no terminal, for example when an AI runs it, the tool does not ask or download. A command downloads later. | owner |
| A3 | The scoring tool never asks for a download. | design |
| A4 | Step 1 stays as the base even if it is not 2 better than `keyword`: the search needs a part that works with no model. | owner |
| A5 | The final check fails on a tie. A fail is handled as in D8. A run that crashes before it shows a score can start again. | owner |
| A6 | Real runs skip no folders, so qmd and this search see the same notes. | owner |
| A7 | This repo says only "kept" or "dropped" for a step. "Goal reached" needs the owner's yes, as it tells a score. | owner |
| A8 | The title is the `title` property, else the first level 1 heading, else the file name. | design |
| A9 | Text over 4,000 characters is cut in the output, with a mark. The search still uses all of it. | design |
| A10 | Notes are `.md` files, by the rules of the scoring tool: no hidden folders, no links. Other languages work but have no test. | design |

## Facts for the design
Read on 2026-12-24 in the docs, PyPI and the model pages. Nothing was installed or run. These are examples, not a choice.

- FastEmbed 0.10.0 runs both kinds of model in Python 3.11+, with ONNX Runtime and no server. It can load from a folder with no network. By default it keeps models in the temporary folder, so the tool must set another one.
- ONNX Runtime 1.32.0 has Mac files only for Apple silicon with macOS 14 or newer.
- Small English models for step 2: all-MiniLM-L6-v2, 23 to 90 MB, Apache 2.0; bge-small-en-v1.5, 133 MB, MIT.
- For step 3: ms-marco-MiniLM-L6-v2, 23 to 91 MB, Apache 2.0.
- These models read a limited length of text: 256 tokens for all-MiniLM-L6-v2, 512 for the other two. The design has to say how it handles longer sections.

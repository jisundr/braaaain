---
task: 2026-12-24-test-set
stage: requirements
summary: "A tool scores 3 search methods: is a right section in the first 5 results?"
---

# Requirements: Test set

`REQUIREMENTS-DETAILS.md` (Details) is part of this.

## Problem statement
Nothing shows if a new search beats today's.

## Scope
In: a scoring tool, 3 baselines, made-up samples, one score table. (request, D5, D6)
Out: a new search method, written answers, the real questions and scores, notes sync. (D2, D5, D8)

## Requirements
- R1: The tool shall take the notes folders, questions file and output folder from settings, and only read the first two. (D9)
- R2: If the output or an index is inside a notes folder, the questions file is inside one, or real scores go into this repo, the tool shall stop before any search. (D5, D9, A1)
- R3: If a question is not approved, its answer is unchecked, or its expected section is missing, not in the notes or ambiguous, the tool shall refuse it: no search, no score, `id` and reason shown. (request, A2)
- R4: When a checked question has no answer in the notes, the tool shall count it and not score it. (D8)
- R5: The tool shall map each method's results to a note and heading by the section rules in Details. (request, D2, A3, C1)
- R6: The tool shall drop repeated sections, keep the first 5 results, and count a question as found when one is in any expected section. (D3, D4)
- R7: The tool shall score each question as asked and with its missing topic added, with the same text for each method. (D7)
- R8: The keyword method shall rank sections by the question's words, on this machine, with no AI. (D6)
- R9: The qmd method shall run `qmd query` on a current index, separate from the user's own. (D6, A4)
- R10: The grep agent shall get only the question and read-only search of the notes folders. (D6)
- R11: The tool shall run the grep agent for the set number of passes and, above 1 pass, show the average, lowest and highest score. (request, A5)
- R12: Before a grep agent run, the tool shall show the searches, estimated cost and that note text goes to the model provider, and wait for a yes. (A5)
- R13: If the spending cap is reached or a search fails, the tool shall show the method as "incomplete", with no score. (A5, A6)
- R14: Where a method is not installed or chosen, the tool shall show "not run" and score the others. (A6)
- R15: The tool shall print and save the score table in Details, with no question text, note name, heading or `id` in it, and never publish it. (request, D5)
- R16: The tool shall save a details file with the result and places of each `id`, version and pass. (A6, C2)
- R17: This repo shall hold made-up sample notes and questions that cover each case in Details. (request)
- R18: The README shall give one command that scores the samples with no account, payment or model download. (request)

## Non-functional needs
- Accessibility, Performance: none.
- Security: R1, R2, R10, R12, R15. (D5, D9)
- Observability: R3, R13, R16. (request)

## Assumptions, risks and dependencies
| ID | Kind | Item | Owner |
|---|---|---|---|
| A1 | assumption | Real scores go to the private repo. Only the totals table can be published, after a yes. | owner |
| A2 | assumption | A refused question does not stop the run. With none left, it fails. | owner |
| A3 | assumption | A result in a sub-section of the expected section is right, except under a level 1 heading (C1). | owner |
| A4 | assumption | "qmd" is its best mode, `qmd query`, with default settings. | owner |
| A5 | assumption | Claude Sonnet 5.6, $25 cap, 1 pass first; all are settings. 2 more need a new yes. | owner |
| A6 | assumption | A tool failure is not a miss. | design |
| K1 | risk | qmd returns at most 1 result per note. | design |
| K2 | risk | Only 21 of 30 questions are scored: 1 is about 5 points. A small lead proves nothing. | owner |
| P1 | dependency | The owner approves each real question. Done for all. | owner |

## Acceptance criteria
- [ ] Two sets of settings use their own paths; checksums of notes and questions stay the same. (R1)
- [ ] Each of the 4 cases in R2 gives an error and 0 searches. (R2)
- [ ] Each refusal case in Details, also `approved` false or missing, gives 0 searches, an `id` and a reason. (R3)
- [ ] A checked no-answer question adds 1 to its count and gets 0 searches. (R4)
- [ ] Recorded output of the 3 methods for one section gives one note and heading; each section rule has a test. (R5)
- [ ] A right section is found in place 5 and not in place 6, after repeats are dropped; 1 of 2 expected sections is enough. (R6)
- [ ] The 3 methods log the same text for both versions, typos included. (R7)
- [ ] Keyword scores the samples with the network off. (R8)
- [ ] qmd finds a newly added note, and the user's own index is unchanged. (R9)
- [ ] The agent's input has no expected answer; a write, and a read outside the notes, both fail. (R10)
- [ ] A stand-in agent that finds 6, 7 and 6 of 10 shows 6.3 and 6-7. By default, 1 pass runs with no range. (R11)
- [ ] Without a yes, the agent makes 0 model calls. (R12)
- [ ] A stand-in agent at $1 per search with a $3 cap stops after 3 searches, "incomplete"; so does 1 failed search. (R13)
- [ ] Without qmd, its row shows "not run" and keyword has a score. (R14)
- [ ] The table has each column and footer item in Details, and none of the 4 private items. (R15)
- [ ] The details file has 1 line per `id`, version and pass, with the places in order. (R16)
- [ ] The samples hold each case; a person confirms they are made up. (R17)
- [ ] On a fresh clone, the README command prints a keyword score. (R18)

## Open questions and answers
- Q1: Are D4 and D7 right? A: yes. (owner)
- Q2: A5, and note text to Anthropic? A: "Yes, one pass first". (owner)
- Q3: Publish real scores? A: "Only the totals table, when I say so each time". (owner)

Approval: Jayson De los Reyes, 2026-12-24T02:25:13Z, "Approve with the fixes"
C1 and C2 (Details): owner, 2026-12-24T05:57:42Z, "Yes, make the change"

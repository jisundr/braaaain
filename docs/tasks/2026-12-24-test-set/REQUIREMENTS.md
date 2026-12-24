---
task: 2026-12-24-test-set
stage: requirements
summary: "A tool scores keyword search, a grep agent and qmd: is a right section in the first 5 results?"
---

# Requirements: Test set

`REQUIREMENTS-DETAILS.md` (Details) is part of this approval: formats, section rules, cost and qmd facts.

## Problem statement
Nothing shows if a new search is better than today's methods.

## Scope
In: a scoring tool, 3 baselines, made-up samples, one score table. (request, D5, D6)
Out: a new search method, written answers, the real questions and scores, notes sync. (D2, D5, D8)

## Requirements
- R1: The tool shall take the notes folders, questions file and output folder from settings, and only read the first two. (D9)
- R2: If the output or an index is inside a notes folder, the questions file is inside one, or real scores go into this repo, the tool shall stop before any search. (D5, D9, A1)
- R3: If a question is unchecked, or its expected section is missing, not in the notes or ambiguous, the tool shall refuse it: no search, no score, `id` and reason shown. (request, A2)
- R4: When a checked question has no answer in the notes, the tool shall count it and not score it. (D8)
- R5: The tool shall map each result of each method to a note and heading by the section rules in Details. (request, D2, A3)
- R6: The tool shall drop repeated sections, keep the first 5 results, and count a question as found when one is in any expected section. (D3, D4)
- R7: The tool shall score each question as asked and with its missing topic added, with the same text for each method. (D7)
- R8: The keyword method shall rank sections by the question's words, on this machine, with no AI. (D6)
- R9: The qmd method shall run `qmd query` on a current index, separate from the user's own. (D6, A4)
- R10: The grep agent shall get only the question and read-only search of the notes folders. (D6)
- R11: The tool shall run the grep agent 3 times per question version and show the average, lowest and highest score. (request, A5)
- R12: Before a grep agent run, the tool shall show the searches, estimated cost and that note text goes to the model provider, and wait for a yes. (A5)
- R13: If the spending cap is reached or a search fails, the tool shall show the method as "incomplete", with no score. (A5, A6)
- R14: Where a method is not installed or not chosen, the tool shall show "not run" and score the others. (A6)
- R15: The tool shall print and save the score table in Details, with no question text, note name, heading or `id` in it. (request, D5)
- R16: The tool shall save a details file with the result of each `id`, version and pass. (A6)
- R17: This repo shall hold made-up sample notes and questions that cover each case in Details. (request)
- R18: The README shall give one command that scores the samples with no account, payment or model download. (request)

## Non-functional needs
- Accessibility, Performance: not applicable: no source states a need.
- Security: R1, R2, R10, R12, R15. (D5, D9)
- Observability: R3, R13, R16. (request)

## Assumptions, risks and dependencies
| ID | Kind | Item | Owner |
|---|---|---|---|
| A1 | assumption | Real scores go to the private repo by the output setting. | owner |
| A2 | assumption | A refused question does not stop the run. If none is left, the tool exits with an error. | owner |
| A3 | assumption | A result in a sub-section of the expected section is right. | owner |
| A4 | assumption | "qmd" is its best mode, `qmd query`, with default settings. | owner |
| A5 | assumption | Claude Sonnet 5.6, 3 passes, $25 cap; all are settings. | owner |
| A6 | assumption | A tool failure is not a miss. | design |
| K1 | risk | qmd returns at most 1 result per note. | design |
| K2 | risk | With 30 questions, 1 question is 3 points. A small lead proves nothing. | owner |
| P1 | dependency | The owner checks each real answer first. | owner |

## Acceptance criteria
- [ ] Two sets of settings use their own paths, and checksums of notes and questions stay the same. (R1)
- [ ] Each of the 4 cases in R2 gives an error and 0 searches. (R2)
- [ ] Each refusal case in Details gives 0 searches, an `id` and a reason. (R3)
- [ ] A checked no-answer question adds 1 to its count and gets 0 searches. (R4)
- [ ] Recorded output of the 3 methods for one section gives one note and heading; each section rule has a test. (R5)
- [ ] A right section is found in place 5 and not in place 6, after repeats are dropped; 1 of 2 expected sections is enough. (R6)
- [ ] The 3 methods log the same text for both versions, typos included. (R7)
- [ ] Keyword scores the samples with the network off. (R8)
- [ ] qmd finds a note added since the last run, and the user's own index is unchanged. (R9)
- [ ] The agent's input has no expected answer; a write, and a read outside the notes, both fail. (R10)
- [ ] A stand-in agent that finds 6, 7 and 6 of 10 shows 6.3 and 6-7. (R11)
- [ ] Without a yes, the agent makes 0 model calls. (R12)
- [ ] A stand-in agent at $1 per search with a $3 cap stops after 3 searches, "incomplete"; so does 1 failed search. (R13)
- [ ] Without qmd, its row shows "not run" and keyword has a score. (R14)
- [ ] The table has each column and footer item in Details, and none of the 4 private items. (R15)
- [ ] The details file has 1 line per `id`, version and pass. (R16)
- [ ] The samples hold each case; a person confirms they are made up. (R17)
- [ ] On a fresh clone, the README command prints a keyword score. (R18)

## Open questions and answers
- Q1: Are D4 (any listed section counts) and D7 (score both versions) right? A: pending. Recommended: yes.
- Q2: Is A5 right, with note text sent to Anthropic? A: pending. Recommended: yes.
- Q3: The README promises published scores; D5 keeps them private. Which holds? A: pending. Recommended: D5; the build corrects the README.

Approval: pending

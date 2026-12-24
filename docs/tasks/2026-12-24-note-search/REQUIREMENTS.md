---
task: 2026-12-24-note-search
stage: requirements
summary: "A command gives the 5 best sections for a question; the scoring tool decides which of 3 steps stay."
---

# Requirements: Note search

`REQUIREMENTS-DETAILS.md` (Details) is part of this.

## Problem statement
AI agents and people look things up in notes with grep and hand-kept index files. Braaaain has a scoring tool but no search of its own.

## Scope
In: a search command, 3 steps, an index, a model download, scoring of each step. (request, D3)
Out: written answers, MCP, PDF and Word, phone, syncing. (D13)

## Requirements
- R1: When a user or an AI runs the search command with a question, the tool shall print the 5 best sections, best first, with the fields in Details. (request, A1, Q3)
- R2: Where the user asks for JSON, the tool shall print the same results as JSON. (A1)
- R3: The tool shall take the notes folders, folders to skip, index folder and model from a settings file. (D5, D6)
- R4: The tool shall only read the notes, and send no question or note text off the machine. (request)
- R5: If the index or model folder is in a notes folder or a copy of this repo, the tool shall stop before it writes. (D11)
- R6: Before each search, the tool shall update the index for new, changed and deleted notes. (D6)
- R7: The keyword step shall rank sections by their text, note title and heading path, with no model, extra package or internet. (D3, D5)
- R8: The meaning step shall also find sections that share no word with the question, with a model that runs inside the tool. (D3, D4)
- R9: The second look shall only reorder the best results of the steps before it. (D3)
- R10: When a step has no model on the machine, the tool shall ask once, show the total size, and download only after a yes. (D5, A2)
- R11: If a case in "Missing or wrong" in Details occurs, the tool shall do what that table says. (request)
- R12: The scoring tool shall take each step as a method with its own row, under the same section rules. (request, D3)
- R13: If the model of a step is missing, the scoring tool shall show "not run" for it, not the score of another step. (A3)
- R14: The scoring tool shall keep the results of `keyword`, the section rule and the table columns as they are. (request)
- R15: Where a step finds at least 2 more first questions, as asked, than the best before it, the tool shall keep it; else the step goes. (D3, D9, A4)
- R16: The tool shall find at least 12 of the 21 first questions, as asked. (D1)
- R17: The tool shall find more final-check questions, as asked, in 1 run than qmd in the best of 3 runs. (D10, A5)
- R18: The tool shall answer in up to 2 seconds, measured as Details says. (D2, Q1)

## Non-functional needs
- Accessibility: not applicable: text output only.
- Performance: R18. (D2)
- Security: R4, R5, R10. (request, D11)
- Observability: R11, R13. (request)

## Assumptions, risks and dependencies
A1 to A10 are in Details.

| ID | Kind | Item | Owner |
|---|---|---|---|
| K1 | risk | 21 questions are few: 2 more can be luck. The final check guards against this. | owner |
| K2 | risk | Loading 2 models at each start can take most of the 2 seconds. | design |
| K3 | risk | The first index with a model can take minutes. | design |
| P1 | dependency | The owner, or the coordinator for the owner, runs both private tests. No builder sees the final-check questions. | owner |

## Acceptance criteria
- [ ] On a fresh clone, the README search command prints the expected sample section with each field in Details. (R1)
- [ ] The JSON parses, and has the same sections in the same order. (R2)
- [ ] Two settings files use their own folders and model; a section in a skipped folder is never a result. (R3)
- [ ] Checksums of the notes stay the same, and a search with the models on disk makes 0 network calls. (R4)
- [ ] Each of the 4 places in R5 gives an error and 0 new files. (R5)
- [ ] The next search finds an added and an edited text, and not a deleted one. (R6)
- [ ] With only Python and no network, a word that is only in the title, or only in a heading above, finds the section. (R7)
- [ ] A sample question that shares no word with its section finds it with the meaning step, and not without. (R8)
- [ ] The second look returns the same set of sections that it got. (R9)
- [ ] "No" and no terminal give 0 downloads; after a "no", the next search does not ask. (R10)
- [ ] Each row of "Missing or wrong" has a test. (R11)
- [ ] One scoring run on the samples prints `keyword` and 1 row per step. (R12)
- [ ] With no model, the 2 model steps show "not run" and step 1 has a score. (R13)
- [ ] On the samples, `keyword` gives the same places and table row as commit 5f49fb6, time excluded. (R14)
- [ ] For each step, a private record has both scores and "kept" or "dropped". (R15)
- [ ] The private table shows 12 or more of 21, as asked. (R16)
- [ ] 4 private tables with the same fingerprints and section rule, 3 of qmd and 1 of this search, show this search above the best qmd run; a tie fails. (R17)
- [ ] The speed check in Details passes. (R18)

## Open questions and answers
- Q1: What do the 2 seconds cover? A: "Everything, from Enter to the answer". (owner)
- Q2: If an early step reaches 12, do the other steps still get built? A: "Yes, try all three". (owner)
- Q3: Which date does a result show? A: the rule in "Date of a result" in Details, approved with the requirements. (owner)

Approval: Jayson De los Reyes, 2026-12-24T06:57:17Z, "Approve"

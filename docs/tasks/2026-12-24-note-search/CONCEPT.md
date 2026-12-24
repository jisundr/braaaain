---
task: 2026-12-24-note-search
stage: grill
summary: "Braaaain gets its own search: a question gives the 5 best sections of the notes, on the user's machine."
---

# Concept: Note search

## Concept
Braaaain gets its own search. A person or an AI asks a question and gets the 5 best sections of the notes, each with its text, note title, heading and date. It only reads the notes, and everything runs on the user's machine. It is built in 3 small steps, and the scoring tool of the first task scores each one. A step stays only if it helps.

## Decisions
- D1: The goal is at least 12 of 21 on the owner's first private questions, as asked. (user)
- D2: One search takes up to 2 seconds. (user)
- D3: The steps are: (1) keyword search by section, with the note title and heading path added; (2) search by meaning with a small local model; (3) a second look that reorders the best results. A step stays only if it helps. (user)
- D4: The model runs inside the tool, not through LM Studio or another app. (user)
- D5: The tool asks once, shows the size, then downloads the model. Keyword search works without it. A setting changes the model. (user)
- D6: It searches all notes, with a setting to skip folders. Before each search, it finds new, changed and deleted notes by itself. (user)
- D7: English first. (user)
- D8: If all 3 steps miss the goal: stop, look at the misses, decide with the owner. (user)
- D9: "Helps" means at least 2 more questions found. (agent proposal; user accepted)
- D10: At the end, this search runs once and qmd runs 3 times on 21 other private questions that are kept aside. This search must find more than the best qmd run. (agent proposal; user accepted; changed after the concept approval, with the requirements: before, qmd ran once)
- D11: The index stays outside the notes and outside the public repo. (agent proposal; user accepted)
- D12: Real scores stay private. (agent proposal; user accepted)
- D13: Out: written answers, MCP access, PDF and Word, phone access, syncing. (user)

## Terms
| Term | Meaning |
|---|---|
| section | A heading in a note and the text under it, up to the next heading. |
| heading path | The headings above a section, from the top one down. |
| step | One of the 3 parts of the search in D3. |
| index | The tool's own copy of the notes' text, made for search. |
| model | A file that lets the tool compare texts by meaning. |
| first questions | The 21 scored private questions of the first task. |
| final check | The runs at the end, on the 21 private questions that are kept aside. |

## Open branches
- None.

Approval: Jayson De los Reyes, 2026-12-24T06:48:58Z, "Approve"

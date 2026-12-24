---
task: 2026-12-24-test-set
stage: grill
summary: "A small tool scores search methods on a list of test questions: is a right section in the first 5 results?"
---

# Concept: Test set

## Concept
Braaaain gets a small scoring tool that runs a list of test questions against a search method and counts how often a right section is in the first 5 results. It scores three existing ways first: plain keyword search, an AI using grep, and qmd. The real test is about 30 questions, most from the owner's own past chats and the rest drafted by AI and approved by the owner, including some the notes cannot answer. Real questions and scores stay in a private repo by default; the public repo gets the tool and made-up samples. The result is one score table that anything built later has to beat.

## Decisions
- D1: Questions come from what the owner really asked; AI drafts the rest and the owner approves each one. (user)
- D2: Correct means it found the right section of the right note, not that a written answer is right. (user)
- D3: Found means in the first 5 results. (user accepted)
- D4: Any one of a question's listed sections counts. (agent proposal; confirmed by the owner in `REQUIREMENTS.md`)
- D5: Real questions and scores live in a separate private repo. The owner can publish the totals table only, and says so each time. The tool never does it. (user; publishing answer added 2026-12-24)
- D6: Baselines are plain keyword search, a grep agent and qmd. (user accepted)
- D7: Questions keep the owner's wording and typos; vague ones ("it", "this") carry the missing topic separately, and both versions are scored. (agent proposal; confirmed by the owner in `REQUIREMENTS.md`)
- D8: Questions with no answer in the notes are stored but not scored in this search-only test; they are for the later task that writes answers. (user accepted)
- D9: Braaaain is only the tool: the notes folder and the questions file are settings, and it only reads them. (user)

## Terms
| Term | Meaning |
|---|---|
| question | One test: the owner's words, the missing topic if any, and the sections that answer it. |
| section | A heading in a note and the text under it. |
| method | One way to search the notes, for example qmd. |
| grep agent | An AI model that searches the notes with grep and reads files. |
| baseline | The score of a method that exists today. |

## Open branches
- None. The owner confirmed D4 and D7 in `REQUIREMENTS.md`.

Approval: Jayson De los Reyes, 2026-12-24T02:18:06Z, "Approve"

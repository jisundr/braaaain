---
task: 2026-12-24-note-search
stage: design
summary: "What changed in the design after its approval on 2026-12-24, with who decided it and why."
---

# Changes after the approval

The owner approved the build of step 2 on 2026-12-24, through the coordinator: "Yes, build step 2, up to $11". That is the approval of T6. It does not cover T9.

## CH1: common words in step 1
Asked for by the coordinator, together with those words of the owner.
- Very common English words (what, is, the, how, do and so on) are left out of the keyword search. The list is fixed, in `keywords.py`. A short form such as "don't" is common as a whole.
- If a question has only common words, all of them count.
- The words in the notes and the `keyword` method stay as they are.

## CH2: the joining formula (C6), a correction
Decided by the coordinator, not by the owner.
- C6 names qmd as the source of 1 / (60 + place), but left out one part of its formula: a section that is first in any list gets +0.05, second or third +0.02. The bonus counts once, for its best place.
- Reason: without it, a section in only one list gets at most 1/61 = 0.0164, and the last one in both lists gets 2/110 = 0.0182. So a section that shares no word with the question would lose to each section in both lists. Finding those is the purpose of step 2 (R8).
- The numbers are those of the README and the source of qmd 2.9.0. Nothing is tuned.
- Equal sections are in the order of folder, path and line.

## CH3: step 2 stays, and step 3 is built
Decided by the owner on 2026-12-24, through the coordinator. The question was: "Keep step 2 as an exception, merge its pull request, and build step 3 for up to $11?" The answer: "Yes, merge and build step 3, up to $11". That is the approval of T9.
- Step 2 stays as an exception to R15. The rule itself does not change, and it counts for step 3.
- The goal in R16 does not change.

## CH4: the second look reads 50 sections, not 20
Recommended in the same question, so approved with the same words. It changes C3, C4 and the time budget.
- The best 50 of steps 1 and 2 joined go in, and the best 5 of the new order come out.
- S0 measured 20 and 40 sections. The time with 50 is in `STEP-3.md`.

## CH5: sections that are mostly links are left out
Approved by the owner on 2026-12-24, through the coordinator. The question was: "May a worker leave the link lists out of the search, up to $5?" The answer: "Yes, up to $5". The coordinator set the rule.
- Count the words of a section's own text, without its title and heading path. Count them again without the links: `[[...]]`, `[...](...)` with its text, and bare http or https addresses. If over half of the words were in links, the section is not a result of `search-1`, `search-2` or `search-3`. Exactly half stays, and so does a section with no words.
- The data of an embedded picture (base64) is taken out before both counts. Else one picture would count as a link of thousands of words. Decided by the coordinator during the build.
- The rule goes by the text, never by the name of a heading. `keyword`, the section rule and the scoring do not change.
- These sections are not in the index, so others fill the best 50 of each list. The index has a new version: the next search makes it again without a question, and keeps the vectors that are still right.
- Known limit: a note that is only a list of links is no longer found, also not by its title.
- Known limit: a link with an escaped bracket in its text, or with brackets inside brackets in its address, counts as text. So such a section can stay.
- One review in a separate session gave 4 findings. Fixed with tests: a bare address in a table or before Chinese punctuation took the text after it, and `[[1]](address)` was only half taken out. Fixed: unclear words in the README. Accepted: the limit above.

## Small differences in step 2
Made by the builder.
- One text at a time goes through the model, not groups of 4. In a group, the other texts change the numbers of this small model a little (closeness 0.9993 instead of 1). Then an updated index would differ from a new one. It takes about 1.5 times as long.
- The list of models has only snowflake-arctic-embed-s. C2 also names 2 others, but nobody ran them with this code. `model` in `[search]` takes a name from the list, and the tests use 2 made-up models.
- The question before a download is for all models that are needed. Now that is 1, so it shows 35 MB. Step 3 adds its model in `steps.py`.
- A section has 1 row with all its vectors, with a checksum. The key is the hash of its title, heading path and text; the file belongs to 1 model.
- The tool uses only the checked versions of ONNX Runtime and `tokenizers`: a newer ONNX Runtime can send usage events.
- The data of an image inside a note (base64) is left out of the search by meaning: it is no text.
- `requires-python` stays 3.11, so NumPy is `>=2,<3`: 2.5.5 needs Python 3.12.
- New files that `DESIGN.md` does not name: `tests/real_model.py` (the checks by hand with the real model) and `tests/fixtures/stand_in.py`. Changed because of the new message: `tests/test_index.py`, `tests/test_search.py`, `tests/test_search_safety.py`. `tests/speed.py` also measures step 2, with words of this repo.

## Small differences in step 3
Made by the builder.
- The second look needs step 2: it reads the part that step 2 found closest. So with no model for step 2, both are off. To drop step 2 and keep step 3, `steps.py` has to give it another text (C9).
- It reads up to 7,999 tokens, as its model page says. A part has at most 512 for the model of step 2, so in practice nothing is cut.
- A question of over 512 tokens (about 350 words) gets no second look, because the design says never to cut it. 512 is what step 2 reads of a question. The review measured 3.2 GB of memory for 1 pair with 7,600 words.
- When the question is too long or the model stops halfway, the search gives the results of steps 1 and 2 with a message, and scoring shows "not run" for the whole row.
- 2 separate causes at once, such as no second model and vectors that cannot be written, give 2 messages.
- One pair at a time goes through the model, not a group, for the reason of step 2: the other texts of a group change the numbers. It costs about the same time.
- Its file is for ARM processors. On another one the second look is off, with a message, and nothing is downloaded for it. The page has files for Intel and AMD, but nobody ran them with this code.
- The question before a download names only what is missing. After a "no" to the first model it does not ask about the second. After a "no" to only the second, it still asks when the settings name another first model.
- The download is 21 MB, not 17: the 17 MB of C3 is the network without the file that cuts a text into tokens.
- Changed because of the new message: `tests/test_search.py`. `tests/test_models.py`, `tests/test_meaning.py` and `tests/test_meaning_scoring.py` know the second model.

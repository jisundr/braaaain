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

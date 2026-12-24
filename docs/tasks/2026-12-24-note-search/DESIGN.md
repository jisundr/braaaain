---
task: 2026-12-24-note-search
stage: design
summary: "One Python command with 3 separate search steps, small local models and an index in SQLite; a speed test comes first."
---

# Design: Note search

## Approach
Option A. Each search is one short command that starts, answers and stops. The index is an SQLite file. The models run inside the command with ONNX Runtime. It meets each requirement. The speed test S0 passed, so option B is not needed.

`DESIGN-MODELS.md` has the library and the models (C1 to C4). `DESIGN-INDEX.md` has the index, joining, speed and separate steps (C5 to C9). `DESIGN-PLAN.md` has the time budget, S0, stops, cost and setup.

## Options
| Option | What | Cost | Risk |
|---|---|---|---|
| A (smallest thing) | One command. It loads the models at each start. | About 150 MB of packages and 56 MB of models. | The 2 seconds: S0 used about 0.5 s. |
| B | A, and a helper process that keeps the models in memory. | One more program to start, stop and update. | Old code or data in memory. It uses memory all day. |
| C | Call qmd for the search. | Almost no code. | It is the tool to beat, and it is not our own search (D3, D4). |

## Tasks
S0 is the first build task: a throwaway speed test, by hand, before `/kairyn:build`. It passed on 2026-12-24. See `DESIGN-PLAN.md`.

Step 1, keywords:
- T1: `search` finds a sample section by its text, title or heading path, through an index file. Files: `braaaain/__main__.py`, `braaaain/settings.py`, `braaaain/search/` (new), `pyproject.toml`, `samples/`, `tests/test_search.py` (new). Done: `python3 -m unittest tests.test_search` exits 0.
- T2: All result fields, the date rule, the text cut and JSON. Files: `braaaain/search/`, `tests/test_search_output.py` (new). after: T1. Done: `python3 -m unittest tests.test_search_output` exits 0.
- T3: The index follows changes and stays right after a crash, damage or 2 searches at once; skipped folders. Files: `braaaain/search/`, `tests/test_index.py` (new). after: T2. Done: `python3 -m unittest tests.test_index` exits 0.
- T4: Stops for unsafe places, and the cases with missing notes. Files: `braaaain/settings.py`, `braaaain/search/`, `tests/test_search_safety.py` (new). after: T3. Done: `python3 -m unittest tests.test_search_safety` exits 0.
- T5: A score row for step 1, the README command and the speed script. Files: `braaaain/__main__.py`, `braaaain/report.py`, `braaaain/settings.py`, `README.md`, `tests/test_readme.py`, `tests/speed.py` (new), `tests/fixtures/`, `tests/test_search_scoring.py` (new). after: T4. Done: `python3 -m unittest tests.test_search_scoring tests.test_readme` exits 0.

Step 2, meaning:
- T6: (approval) Ask once, then download and check the models. No layer below: T7 uses them. Files: `braaaain/search/`, `braaaain/__main__.py`, `pyproject.toml`, `tests/test_models.py` (new). after: T5. Done: `python3 -m unittest tests.test_models` exits 0.
- T7: Search by meaning, joined with keywords. Files: `braaaain/search/`, `tests/test_meaning.py` (new), `tests/fixtures/`. after: T6. Done: `python3 -m unittest tests.test_meaning` exits 0.
- T8: Its score row, "not run", and the cases with a missing or changed model. Files: `braaaain/__main__.py`, `braaaain/report.py`, `braaaain/settings.py`, `braaaain/search/`, `README.md`, `tests/test_meaning_scoring.py` (new). after: T7. Done: `python3 -m unittest tests.test_meaning_scoring` exits 0.

Step 3, second look:
- T9: (approval) The second look and its score row. Files: `braaaain/search/`, `braaaain/__main__.py`, `braaaain/report.py`, `braaaain/settings.py`, `README.md`, `tests/test_second_look.py` (new), `tests/fixtures/`. after: T8. Done: `python3 -m unittest tests.test_second_look` exits 0.

## Test plan
Tests use a stand-in model, so they need no package or download.

| Criterion | Task | Test |
|---|---|---|
| AC1 README command | T2, T5 | `test_readme`: fresh clone, each field |
| AC2 JSON | T2 | `test_search_output` |
| AC3 own settings, skipped folder | T3, T6 | `test_index`, `test_models` |
| AC4 notes unchanged, no network | T3, T7 | Manual: 5 searches with the real models while `nettop` shows no connection; `test_index` compares checksums |
| AC5 4 unsafe places | T4 | `test_search_safety` |
| AC6 changed notes | T3 | `test_index` |
| AC7 title and heading words | T1 | `test_search`: network calls raise an error |
| AC8 no shared word | T7 | Manual: the sample question with the real model, then with keywords only |
| AC9 same set | T9 | `test_second_look` |
| AC10 "no", no terminal | T6 | `test_models`: 0 downloads, no second question |
| AC11 missing or wrong | T3, T4, T6, T8 | 1 test per row, in the file of its task |
| AC12 rows | T5, T8, T9 | `test_search_scoring`, `test_meaning_scoring`, `test_second_look` |
| AC13 "not run" | T8, T9 | `test_meaning_scoring`, `test_second_look` |
| AC14 `keyword` unchanged | T5 | `test_search_scoring`: places saved from 5f49fb6 |
| AC15 kept or dropped | T5, T8, T9 | Manual: private scores at each stop |
| AC16 goal | T9 | Manual: private score of the last kept step |
| AC17 final check | T9 | Manual: 3 qmd runs, 1 run of this search |
| AC18 speed | T9 | Manual: `python3 tests/speed.py`, on made-up and on the owner's notes |

Approval: Jayson De los Reyes, 2026-12-24T07:06:41Z, "Approve the design"

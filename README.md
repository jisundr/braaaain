# Braaaain

Ask your own notes a question and get a cited answer, on your own machine.

> **Status: early.** You can search your notes for the sections that fit a question, by its words and, with 2 small models on your computer, by its meaning. No model writes an answer yet.

## Try it on the samples

With Python 3.11 or newer (the one that ships with macOS is older), run this in a clone of this repo:

```sh
python3 -m braaaain samples/settings.toml
```

It scores plain keyword search on made-up notes and questions and prints a table. It needs no account, payment, install or model download. It also says why it refuses three of the questions: they are there to show that check.

## Search the samples

In the same clone, run:

```sh
python3 -m braaaain search samples/settings.toml "How often should I water the basil?"
```

It prints up to 5 sections, best first, each with its note, line, title, heading path, date and folder. Add `--json` for JSON. To search your own notes, give it your own settings file (see below). The search only reads your notes. Very common words, such as "what" and "the", do not count, unless your question has no others. A section is left out when over half of its words are in links. The index has a copy of the text of your notes, and is in `.cache/braaaain` in your home folder.

### Search by meaning, and a second look

Search by meaning also finds sections that share no word with your question. Then the second look reads your question together with the best part of each of the best 50 sections, and puts the best ones first. This needs a Mac with Apple silicon and macOS 14 or newer, or Linux, about 160 MB of packages and 2 models of 56 MB together. On Linux, the second look needs an ARM processor. In a clone of this repo:

```sh
python3 -m venv ~/.cache/braaaain-env
~/.cache/braaaain-env/bin/pip install onnxruntime==1.28.0 tokenizers==0.23.3
~/.cache/braaaain-env/bin/python -m braaaain download settings.toml
~/.cache/braaaain-env/bin/python -m braaaain search settings.toml "Which plants are thirsty?"
```

- `settings.toml` is your own settings file. In a terminal, the search also asks once if it may download what is missing. If you already have the first model, only the second one is downloaded (21 MB).
- The download is from huggingface.co. A search sends nothing: the models run on your computer.
- The first search makes the data for all notes. That takes minutes for thousands of sections; you can stop it, and the next search goes on from there.
- Without the packages or the first model, you get the search by words. Without only the second model, you get the search by words and by meaning. A message says what is off.
- To remove it, delete `.cache/braaaain-env`, and `models` and `vectors.sqlite` in the index folder.

## Score your own notes

Copy `samples/settings.toml` to a folder outside this repo and outside your notes, and change it. Paths are relative to that file.

```toml
notes = ["/path/to/your/notes"]      # one or more folders; the tool only reads them
questions = "questions.jsonl"        # one question per line
output = "results"                   # the score table and a details file go here
methods = ["keyword", "search-1", "search-2", "search-3", "qmd", "agent"]

[search]                             # optional
# folder = "/path/for/the/index"     # and the models; not in your notes or in a copy of this repo; best 1 per settings file
# skip = ["/path/to/your/notes/old"] # folders that the search leaves out
# model = "snowflake-arctic-embed-s" # for search by meaning; the only one for now

[agent]
model = "claude-sonnet-5-6"
effort = "medium"
passes = 1
cap_usd = 25                         # for this run
# add_to = "results/details-<date>.jsonl"   # add these passes to a saved run
```

- The questions have the same fields as `samples/questions.jsonl`. The tool refuses a question until `answer_checked` and `approved` are true.
- **search-1** is the search by words, **search-2** is that and the search by meaning together, and **search-3** is both with the second look: what the `search` command gives. All use the `[search]` settings. The scoring tool never asks for a download: without the packages or a model that it needs, a row shows "not run". `search-3` also shows it when a question is too long for the second look (over 512 tokens, about 350 words).
- **qmd** needs [qmd](https://github.com/tobi/qmd). Its first use downloads about 2 GB of models. The tool keeps its own index, named `braaaain`.
- **agent** costs money and sends text of your notes to Anthropic. It needs `pip install "anthropic>=2,<3"` and `ANTHROPIC_API_KEY`. It shows a cost estimate and waits for a yes. Another model also needs its prices in `[agent.prices]`: `input`, `cache_write`, `cache_read` and `output`, in dollars per million tokens.
- A question that expects a title (a level 1 heading, `#`) counts only the text up to the next heading. A lower heading counts with its sub-sections.
- A method that is not installed shows "not run".
- **Keep the output folder private.** The details file names your notes: for each question `id`, it has the path and line of every place a method returned. The tool will not write it in your notes folders or, for your own notes, in a copy of this repo. It cannot tell if another folder is public.
- Compare two scores only when the fingerprints and the section rule under both tables are the same. Passes cannot be added to a run that was made under another section rule or has no saved places.

## First result

One check on real, private notes, on 2026-12-24. For each of 21 questions: is the right section in the best 5?

| Method | As asked | With topic |
| --- | --- | --- |
| Braaaain (`search-3`), 1 run | 17 of 21 | 17 of 21 |
| qmd 2.9.0, best of 3 runs | 12 of 21 | 11 of 21 |

"With topic" adds the topic to a question that leaves it out, such as "how does it work?".

What this does not show:

- It is 1 person's notes and only 21 questions. Your notes can give another result.
- The questions were not used to build the search. On another set of 21, which was used while building, both methods found fewer.
- It counts the right section, not the right note. qmd found the right note a little more often.
- It says nothing about answers: no model writes one yet.

## Why the name

AI is a bit like a zombie. It walks and talks, but it knows nothing about you. Every new chat, it wakes up with an empty head and comes looking for one thing: *braaaain*.

You already have one: years of notes, saved in your own files. Braaaain is meant to let AI ask it questions without handing the whole thing over.

The four a's are the plan:

- **Ask:** any AI tool can ask your notes a question, over MCP.
- **Answer:** a model on your own machine writes the reply.
- **Attribute:** every answer shows where it came from, or says it is not in the notes.
- **Allow:** you decide what may leave your machine.

## How it will be built

Existing tools get scored first, on the same questions. A part is built here only to be compared with them. Scores on real notes stay private, unless the owner of the notes chooses to publish the totals table.

## The tool and your notes are separate

This is the plan for Braaaain. So far there are only the scoring tool and the search.

- Braaaain will be only the tool. It will ship with no knowledge base.
- A knowledge base is just a folder of files, for example an Obsidian vault. You will point Braaaain at one or more of these folders with a setting; no folder will be hard-coded.
- It will only read those folders and never write to them.
- The search index and the settings will live on your machine, outside both this repo and your notes.
- You can keep your notes folder in your own private GitHub repo to sync it between devices. Braaaain will read the local copy and pick up changes after a sync; it will not do the syncing itself.
- It should work on anyone's notes. Made-up sample notes in this repo will be for trying it out and for tests.

## Privacy

This repo is public. It holds no personal notes, search index or real test questions. Any sample notes and questions here are made up.

## Licence

[MIT](LICENSE)

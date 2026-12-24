# Braaaain

Ask your own notes a question and get a cited answer, on your own machine.

> **Status: early.** You cannot ask your notes a question yet. The first task is a set of test questions and scores for existing tools.

## Try it on the samples

With Python 3.11 or newer (the one that ships with macOS is older), run this in a clone of this repo:

```sh
python3 -m braaaain samples/settings.toml
```

It scores plain keyword search on made-up notes and questions and prints a table. It needs no account, payment, install or model download. It also says why it refuses three of the questions: they are there to show that check.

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

This is the plan for Braaaain. So far there is only the scoring tool.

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

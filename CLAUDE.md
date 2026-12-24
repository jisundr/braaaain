# Braaaain

A planned local tool that answers questions from a folder of notes, with sources. Status and plan: `README.md`. Ideas: `docs/backlog/`.

## Project rules

**This repo is public.** Never commit text, note titles, counts or file paths from anyone's real notes, real test questions, client or work names, email addresses, home folder paths, or names of private bots. Check the full diff before every push.

**The tool and the notes are separate.** Every task follows these:

- Braaaain is only the tool. It ships with no knowledge base.
- A knowledge base is just a folder of files, for example an Obsidian vault. A setting names one or more folders. Never hard-code a folder.
- Only read those folders. Never write to them.
- Keep the search index and the settings on the user's machine, outside both this repo and the notes.
- Users may sync a notes folder through their own private GitHub repo. Read the local copy and pick up changes after a sync. Never do the syncing.
- It must work on anyone's notes. Sample notes and questions in this repo are made up, for trying it out and for tests.

<!-- kairyn:start -->
## kairyn

Work runs through stages. Instructions: `.kairyn/stages/`. Task state and outputs: `docs/tasks/<YYYY-MM-DD>-<slug>/`. Learnings: `.kairyn/learnings.md`. Timestamps come from `date`, never from memory.

Read a doc only when the task matches; `head -6 <file>` shows its header.

<!-- harness-docs:start -->
| When you are... | Read |
|---|---|
| looking for the repo's AI workflows or adding a harness doc | `.harness/README.md` |
| running /kairyn:build or /kairyn:review, or editing afk.yml | `.harness/workflows/afk-run.md` |
| adding or editing a harness doc, or when /kairyn:check fails | `.harness/workflows/keeping-docs-lean.md` |
| setting up milestones.yml | `.harness/workflows/milestones.md` |
| running a stage, or editing or adding stage instructions | `.harness/workflows/running-stages.md` |
| starting or resuming a task, or touching STATE.md or task folders | `.harness/workflows/task-lifecycle.md` |
<!-- harness-docs:end -->
<!-- kairyn:end -->

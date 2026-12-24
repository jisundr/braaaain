---
task: 2026-12-24-test-set
stage: build
summary: "Checked facts about the Claude API and qmd, and rules for the build sessions."
---

# Build facts: Test set

Read on 2026-12-24 in the Claude docs, the SDK source and the qmd v2.9.0 source. No paid call ran. A worker ran qmd 2.9.0 on the samples later that day; see "Seen in a real run".

## Rules for each build session
- A `test(T<n>)` commit changes only `tests/`, fixtures included. A `feat(T<n>)` commit changes nothing in `tests/`. Sample notes and questions in `samples/` belong to the `feat` commit.
- Add no file that `DESIGN.md` does not name: no `tests/__init__.py`. Tests run from the repo root on Python's standard library. `anthropic` and `qmd` are not installed. Import `anthropic` only when a real model is needed.
- Each commit message ends with a `Co-Authored-By: Claude` line. Do not push. Install nothing. Make no API call. Never call a real `qmd`.
- The repo is public. Put no home folder path and no email address in a file or a commit message, made-up ones included. Build such a string in parts if a test needs one. Never read a private question file or real notes. Samples are fully made up.
- Test behavior in `REQUIREMENTS-DETAILS.md`, not internals. Read a criterion in full before you write its test.

## Claude API (`anthropic` Python SDK 2.x, needs Python 3.10+)
- An optional extra in `pyproject.toml`: `anthropic>=2,<3`.
- `client.messages.create(model="claude-sonnet-5-6", max_tokens=..., system=..., tools=[...], messages=[...], cache_control={"type": "ephemeral"}, output_config={"effort": "medium", "format": {"type": "json_schema", "schema": {...}}})`. Schemas and `strict: true` tools need `additionalProperties: false` and `required`. Schema limits such as `maxItems` may be rejected: cut to 5 in code.
- Send no `temperature`, no `thinking` and no forced `tool_choice` (`any` or `tool`): each can return a 400.
- Send `response.content` back unchanged as the assistant turn, `thinking` blocks included. Only append to `messages`. A change to `system`, `tools` or an earlier message returns a 400. **So the last call of a search keeps the same `tools` and sends `tool_choice={"type": "none"}`.** Changing `tool_choice` is allowed. This is how "the last one has no tools" in `DESIGN-CHOICES.md` is done.
- `stop_reason`: run tools only at `tool_use`; read the JSON at `end_turn` from the last `text` block. `refusal`, `max_tokens`, `schema_enforcement_failed` or any other value is a failed search. All are billed, so count their usage first.
- Return all `tool_result` blocks of one turn in one user message. A failed tool call gives `is_error: true`, not an exception.
- `usage`: `input_tokens` (not cached), `cache_creation_input_tokens`, `cache_read_input_tokens`, `output_tokens` (thinking included). The cache fields can be None.
- Sonnet 5.6, per million tokens: input $2, cache write $2.50, cache read $0.10, output $10. Another model needs its own prices in the settings; without them, stop before the run.
- The most a call can cost: every byte of the request as one token at the cache write price (plus about 300 tokens for the tool prompt), and `max_tokens` at the output price. If the bound for earlier turns uses the last call's `usage`, it is closer.
- The SDK retries by itself (2 times). A timed-out request can be billed and not seen, so set `max_retries=0`: the tool's own single retry counts toward the cap.
- The key comes from the environment by the SDK. Never read, print or save it.

## qmd v2.9.0
- `qmd --version` prints `qmd 2.9.0`, perhaps with a commit in brackets.
- Files of a named index: `<config>/qmd/<name>.yml` and `<cache>/qmd/<name>.sqlite`. `<config>` is `XDG_CONFIG_HOME` or `.config` in the home folder. `<cache>` is `XDG_CACHE_HOME` or `.cache` in the home folder. `QMD_CONFIG_DIR` and `INDEX_PATH` override them and would make a named index use the user's own file: remove both from the environment of each qmd call.
- Refuse the names `index` (the default index, so the user's own) and names with a slash.
- `qmd --index <name> collection add <folder> --name <collection>` fails when the collection or the folder is there already. `collection list` and `collection remove <collection>` exist. The config file is the tool's own, so it must hold exactly the folders in the settings.
- Then `qmd --index <name> update` and `qmd --index <name> embed`.
- `qmd --index <name> query --format json --full-path -n 20 -- "<text>"` prints a JSON list: `file`, `line` (1 is the first line), `score`, `title`, `snippet`. Progress goes to stderr. No result is `[]`.
- `--full-path` gives an absolute real path, but a path that starts with `./` when the note is under the current folder. A file that is gone keeps a `qmd://` address. Run qmd from a folder that is not in or above the notes, and handle both forms.
- Put `--` before the text, or a question that starts with `-` is read as an option. A question that starts with `lex:`, `vec:`, `hyde:`, `intent:` or `expand:` is read as query syntax, and one with line breaks fails.
- It indexes `**/*.md`, follows no links and skips hidden files.

## Seen in a real run
qmd 2.9.0 (aa247d0) on the samples, 2026-12-24. The output fits the facts above, and the tool needed no change. More than the source reading said:
- `query` gives one result per note, with one line. A right note with a line in another section is a miss: in the samples, "How do I get a brown crust?" gives `## Starter`, not `## Oven`.
- `collection list` prints more lines under each name (pattern, files, updated).
- `collection add` already indexes the folder. `update` is still needed for later changes.
- A note that is gone shows as `qmd://<collection>/<path>?index=<name>`, with its real path.
- `qmd pull` makes a default config file, `index.yml`, with no collections.
- `tests/fixtures/qmd-recorded.json` holds the recorded results.

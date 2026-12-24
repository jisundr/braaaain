"""A stand-in for the `anthropic` package, for tests/test_agent.py. It calls no API.

It follows the Claude API facts in BUILD-FACTS.md. A request that breaks one of
them is logged as a problem, and the test fails on it.

STAND_IN_MODEL is a folder of the test:
- `plan.json` maps the text of a search to its attempts. An attempt is a list of
  turns, one per call. The last attempt and the last turn repeat.
- `log.jsonl` gets one line per call.

A turn has one of these:
- `tools`: a list of [name, input], the tools that the model uses
- `places`: a list of [path, line], the answer of the model
- `text`: an answer that is not in the asked format
- `raise`: the name of the error of this call
- `press`: "once" or "again and again", when a person presses Ctrl-C in this call
With `break`, this empty folder becomes a file in the call.
It can also have a `stop_reason` and a `usage`. With `"usage": "most"`, the call
uses all of its `max_tokens`.

A path is a string, or {"of": <text>}: the path that grep showed earlier in this
search for the line with that text. With `"swap"`, the file name in it is replaced.
"""

import json
import os
import re
import signal
import threading
import time
from pathlib import Path
from types import SimpleNamespace

FOLDER = Path(os.environ["STAND_IN_MODEL"])
DEFAULT_MAX_RETRIES = 2


def sleep(seconds):
    """Log a wait of the tool, and do not wait."""
    with open(FOLDER / "waits.jsonl", "a", encoding="utf-8") as log:
        log.write(json.dumps(seconds) + "\n")
    slept.append(seconds)


slept = []
sleep_for_real = time.sleep
clock = time.perf_counter
time.sleep = sleep
time.perf_counter = lambda: clock() + sum(slept)


def press():
    """One Ctrl-C, as the terminal sends it."""
    os.kill(os.getpid(), signal.SIGINT)


def press_again_and_again():
    while True:
        press()
        sleep_for_real(0.001)


class AnthropicError(Exception):
    pass


class APIError(AnthropicError):
    pass


class APIConnectionError(APIError):
    pass


class APITimeoutError(APIConnectionError):
    pass


class APIStatusError(APIError):
    pass


class BadRequestError(APIStatusError):
    pass


class AuthenticationError(APIStatusError):
    pass


class RateLimitError(APIStatusError):
    pass


class InternalServerError(APIStatusError):
    pass


class Model(SimpleNamespace):
    """A part of a response, with the 2 methods that turn it into a dict."""

    def model_dump(self, **options):
        return plain(self)

    to_dict = model_dump


def plain(value):
    """The value as JSON: the SDK takes its own objects and dicts alike."""
    if isinstance(value, Model):
        value = vars(value)
    if isinstance(value, dict):
        return {key: plain(item) for key, item in value.items() if key != "cache_control"}
    if isinstance(value, (list, tuple)):
        return [plain(item) for item in value]
    return value


def blocks(content):
    return [{"type": "text", "text": content}] if isinstance(content, str) else content


def text_of(content):
    return "\n".join(block.get("text", "") for block in blocks(content))


def mismatch(value, schema, name):
    """Why the value does not fit the JSON schema, or None. Only the basic rules."""
    kind = schema.get("type")
    if isinstance(value, dict):
        fields = schema.get("properties", {})
        if kind != "object" or schema.get("additionalProperties") is not False:
            return f"{name} needs type object and additionalProperties false"
        if set(value) - set(fields) or set(schema.get("required", [])) - set(value):
            return f"{name} does not take exactly {sorted(value)}"
        reasons = [mismatch(item, fields[key], f"{name}.{key}") for key, item in value.items()]
    elif isinstance(value, list):
        if kind != "array":
            return f"{name} is not an array"
        reasons = [mismatch(item, schema.get("items", {}), f"{name}[]") for item in value]
    else:
        reasons = []
        if kind != {str: "string", int: "integer"}[type(value)]:
            return f"{name} has type {kind}"
    return next((reason for reason in reasons if reason), None)


class Messages:
    def __init__(self, client):
        self.client = client
        self.attempts = {}  # The searches so far for each text.
        self.last = None  # The request before this one, in the same search.
        self.reply = None  # What the model said to it.

    def problems(self, request):
        """Each way in which the API would refuse this request."""
        found = [
            f"{name} is not allowed"
            for name in ("temperature", "top_p", "top_k", "thinking")
            if name in request
        ]
        if self.client.max_retries != 0:
            found.append("max_retries is not 0")
        if request.get("tool_choice", {}).get("type", "auto") not in ("auto", "none"):
            found.append("a forced tool_choice")
        if type(request.get("max_tokens")) is not int or request["max_tokens"] < 1:
            found.append("no max_tokens")
        output = request.get("output_config", {}).get("format", {})
        answer = {"places": [{"path": "a", "line": 1}]}
        if output.get("type") != "json_schema":
            found.append("no json_schema for the answer")
        elif reason := mismatch(answer, output["schema"], "answer"):
            found.append(reason)
        for tool in request.get("tools", []):
            wanted = {"grep": {"pattern": "a"}, "read": {"path": "a"}}.get(tool["name"])
            if wanted is None:
                found.append(f"another tool: {tool['name']}")
            elif reason := mismatch(wanted, tool.get("input_schema", {}), tool["name"]):
                found.append(reason)
        messages = request["messages"]
        if len(messages) == 1:
            if messages[0]["role"] != "user":
                found.append("the first message is not from the user")
            return found

        if self.last is None:
            return [*found, "a search that starts with more than 1 message"]
        for name in ("model", "system", "tools", "output_config"):
            if request.get(name) != self.last.get(name):
                found.append(f"{name} changed during a search")
        before = self.last["messages"]
        if messages[: len(before)] != before:
            found.append("an earlier message changed")
        added = messages[len(before) :]
        if [message["role"] for message in added] != ["assistant", "user"]:
            return [*found, "not 1 assistant and 1 user message were added"]
        if added[0]["content"] != self.reply:
            found.append("the content of the assistant changed")
        used = [block["id"] for block in self.reply if block["type"] == "tool_use"]
        results = [
            block.get("tool_use_id")
            for block in blocks(added[1]["content"])
            if block["type"] == "tool_result"
        ]
        if sorted(used) != sorted(results):
            found.append("not 1 tool_result for each tool_use")
        return found

    def path(self, value, messages):
        """The path that a turn names; see the top of this file."""
        if not isinstance(value, dict) or "of" not in value:
            return value
        for message in messages[1:]:
            for block in blocks(message["content"]):
                if block["type"] != "tool_result":
                    continue
                for line in text_of(block.get("content") or "").splitlines():
                    match = re.match(r"(.+?):(\d+):(.*)", line)
                    if match and value["of"] in match[3]:
                        if "swap" not in value:
                            return match[1]
                        folder, slash, _ = match[1].rpartition("/")
                        return folder + slash + value["swap"]
        # The model did not see the path, so it gives one that does not exist.
        return "not-shown-by-grep.md"

    def turn(self, request):
        """The turn of the plan for this call."""
        plan = json.loads((FOLDER / "plan.json").read_text(encoding="utf-8"))
        messages = request["messages"]
        asked = text_of(messages[0]["content"])
        # A text with a topic also contains the text without it.
        text = max((text for text in plan if text in asked), key=len, default=None)
        if len(messages) == 1:
            self.attempts[text] = self.attempts.get(text, 0) + 1
        attempts = plan.get(text, [[{"places": []}]])
        turns = attempts[min(self.attempts[text], len(attempts)) - 1]
        if request.get("tool_choice", {}).get("type") == "none":
            return text, turns[-1]
        return text, turns[min(len(messages) // 2, len(turns) - 1)]

    def create(self, **options):
        request = plain(options)
        problems = self.problems(request)
        text, turn = self.turn(request)
        usage = turn.get("usage", {})
        if usage == "most":
            sent = json.dumps([request.get("system"), request["messages"]])
            usage = {
                # A token is about 4 bytes.
                "cache_creation_input_tokens": len(sent) // 4,
                "output_tokens": request["max_tokens"],
            }
        with open(FOLDER / "log.jsonl", "a", encoding="utf-8") as log:
            call = {"text": text, "request": request, "problems": problems, "usage": usage}
            log.write(json.dumps(call) + "\n")
        if "break" in turn:
            Path(turn["break"]).rmdir()
            Path(turn["break"]).touch()
        if "press" in turn:
            if turn["press"] == "again and again":
                threading.Thread(target=press_again_and_again, daemon=True).start()
            else:
                press()
            for _ in range(10_000):
                sleep_for_real(0.001)
        if "raise" in turn:
            raise globals()[turn["raise"]]("the stand-in model failed")

        messages = request["messages"]
        content = [Model(type="thinking", thinking="", signature="made-up")]
        content.append(Model(type="text", text="Some words before the rest."))
        for number, (name, values) in enumerate(turn.get("tools", [])):
            values = {key: self.path(value, messages) for key, value in values.items()}
            identity = f"use-{len(messages)}-{number}"
            content.append(Model(type="tool_use", id=identity, name=name, input=values))
        if "places" in turn:
            places = [
                {"path": self.path(path, messages), "line": line} for path, line in turn["places"]
            ]
            content.append(Model(type="text", text=json.dumps({"places": places})))
        elif "text" in turn:
            content.append(Model(type="text", text=turn["text"]))
        self.last, self.reply = request, plain(content)
        return Model(
            id="made-up",
            type="message",
            role="assistant",
            model=request["model"],
            content=content,
            stop_reason=turn.get("stop_reason", "tool_use" if "tools" in turn else "end_turn"),
            stop_sequence=None,
            usage=Model(
                input_tokens=usage.get("input_tokens", 0),
                cache_creation_input_tokens=usage.get("cache_creation_input_tokens"),
                cache_read_input_tokens=usage.get("cache_read_input_tokens"),
                output_tokens=usage.get("output_tokens", 0),
            ),
        )


class Anthropic:
    def __init__(self, *, max_retries=DEFAULT_MAX_RETRIES, timeout=None):
        self.max_retries = max_retries
        self.messages = Messages(self)

    def with_options(self, **options):
        return Anthropic(**{"max_retries": self.max_retries, **options})

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *error):
        pass

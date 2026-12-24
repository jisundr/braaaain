"""The grep agent: a model that can only grep and read the notes.

It runs our own loop on the Claude API, so the cost is checked before each call.
"""

import hashlib
import json
import math
import re
import signal
import sys
import time
from dataclasses import dataclass
from pathlib import Path

MODEL = "claude-sonnet-5-6"
# Dollars per million tokens of the default model.
PRICES = {"input": 2, "cache_write": 2.5, "cache_read": 0.1, "output": 10}
CAP_USD = 25
MAX_CALLS = 20  # Per try of a search.
MAX_TOKENS = 16_000  # Of one call, thinking included.
BUSY_WAIT = 60  # Seconds before the retry when the API was busy or away.
TOOL_PROMPT_TOKENS = 300
# The tokens of one search, a guess, for the estimate before the run.
GUESS = {"cache_write": 27_000, "cache_read": 105_000, "output": 3_200}
MAX_MATCHES = 200
GREP_SECONDS = 5
MAX_LINE = 500
MAX_NOTE = 50_000

SYSTEM = (
    "Find where the user's notes answer the question. Search them with grep and "
    "read them with read. Answer with up to 5 places, best first. A place is a "
    "path as grep shows it and the number of a line in the section that answers. "
    "If nothing answers the question, give no places."
)


def schema(**fields):
    """A JSON schema of an object with exactly these fields."""
    return {
        "type": "object",
        "properties": fields,
        "required": list(fields),
        "additionalProperties": False,
    }


STRING = {"type": "string"}
ANSWER = schema(
    places={"type": "array", "items": schema(path=STRING, line={"type": "integer"})}
)
TOOLS = [
    {
        "name": "grep",
        "description": "Search each line of the notes with a Python regular "
        "expression, in any letter case. Gives lines like path:line:text.",
        "input_schema": schema(pattern=STRING),
        "strict": True,
    },
    {
        "name": "read",
        "description": "Read one note. Take the path as grep shows it.",
        "input_schema": schema(path=STRING),
        "strict": True,
    },
]


@dataclass
class Config:
    model: str
    effort: str
    cap: float
    prices: dict
    passes: int  # The passes that this run makes.

    def test(self):
        """What has to be the same, for the agent, to add passes to a run."""
        prompt = json.dumps([SYSTEM, TOOLS, ANSWER], sort_keys=True)
        return {
            "model": self.model,
            "effort": self.effort,
            "prompt": hashlib.sha256(prompt.encode()).hexdigest()[:12],
        }


class Incomplete(Exception):
    """The agent has no score: the cap is reached or a search failed."""


class Failed(Exception):
    """One try of a search failed."""

    busy = False


def config(values):
    """The `[agent]` settings. Exit when the model has no prices."""
    model = values.get("model", MODEL)
    prices = values.get("prices", PRICES if model == MODEL else {})
    if set(PRICES) - set(prices):
        sys.exit(
            f"stop: no price for {model}: set {', '.join(PRICES)} in [agent.prices]"
        )
    passes = values.get("passes", 1)
    if type(passes) is not int or passes < 1:
        sys.exit("stop: passes in [agent] has to be a whole number, 1 or more")
    effort, cap = values.get("effort", "medium"), values.get("cap_usd", CAP_USD)
    if not is_number(cap) or cap <= 0:
        sys.exit("stop: cap_usd in [agent] has to be a number of dollars above 0")
    if not all(is_number(prices[kind]) and prices[kind] >= 0 for kind in PRICES):
        sys.exit("stop: each price in [agent.prices] has to be a number, 0 or more")
    return Config(model, effort, cap, prices, passes)


def is_number(value):
    """TOML has nan and inf too, and with them the cap would not stop the run."""
    return type(value) in (int, float) and math.isfinite(value)


def approved(config, searches):
    """Show what a run sends and costs, and wait for a yes."""
    each = sum(tokens * config.prices[kind] for kind, tokens in GUESS.items()) / 1e6
    print(
        f"Grep agent: {searches} searches with {config.model}, about "
        f"${searches * each:.2f} (a guess; it stops at ${config.cap}).\n"
        "Text of your notes goes to Anthropic. Type yes to start:",
        file=sys.stderr,
        flush=True,
    )
    return sys.stdin.readline().strip().lower() == "yes"


class time_limit:
    """Raise TimeoutError after some seconds. Windows has no such signal: no limit."""

    def __init__(self, seconds):
        self.seconds = seconds

    def __enter__(self):
        if hasattr(signal, "SIGALRM"):
            self.before = signal.signal(signal.SIGALRM, self.stop)
            signal.setitimer(signal.ITIMER_REAL, self.seconds)

    def __exit__(self, *error):
        if hasattr(signal, "SIGALRM"):
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.before)

    @staticmethod
    def stop(*_):
        raise TimeoutError("this takes too long: use a simpler pattern")


class Agent:
    def __init__(self, anthropic, config, folders, notes):
        """`notes` maps a note to its lines. The tools see these and nothing else."""
        self.anthropic = anthropic
        # The tool retries by itself, so that each try counts toward the cap.
        self.client = anthropic.Anthropic(max_retries=0)
        self.config = config
        self.cost = 0.0  # Dollars, by the usage of each response.
        self.unseen = 0.0  # The most that calls with no response can have cost.
        self.waited = 0.0  # Seconds of waiting before a retry.
        # The model sees `<folder number>/<path in the folder>`. A path from the
        # model is only looked up here, so it never opens a file.
        self.note_of = {
            f"{number}/{Path(note).relative_to(folder).as_posix()}": note
            for number, folder in enumerate(folders, 1)
            for note in notes
            if Path(note).is_relative_to(folder)
        }
        self.notes = notes

    def search(self, notes, question):
        """A search method, like `keyword.search`, with 1 retry."""
        for attempt in (1, 2):
            try:
                return self.attempt(question)
            except Failed as error:
                print(f"agent search failed, try {attempt}: {error}", file=sys.stderr)
                if error.busy and attempt == 1:
                    start = time.perf_counter()
                    time.sleep(BUSY_WAIT)
                    self.waited += time.perf_counter() - start
        raise Incomplete("a search failed twice")

    def attempt(self, question):
        messages = [{"role": "user", "content": question}]
        for number in range(1, MAX_CALLS + 1):
            response = self.call(messages, last=number == MAX_CALLS)
            if response.stop_reason == "end_turn":
                return self.places(response.content)
            if response.stop_reason != "tool_use" or number == MAX_CALLS:
                raise Failed(f"stop reason {response.stop_reason}")
            messages.append({"role": "assistant", "content": response.content})
            results = [self.use(block) for block in response.content if block.type == "tool_use"]
            messages.append({"role": "user", "content": results})

    def call(self, messages, last):
        """One model call, only when its highest cost fits under the cap."""
        request = {
            "model": self.config.model,
            "max_tokens": MAX_TOKENS,
            "system": SYSTEM,
            "tools": TOOLS,
            "messages": messages,
            "cache_control": {"type": "ephemeral"},
            "output_config": {
                "effort": self.config.effort,
                "format": {"type": "json_schema", "schema": ANSWER},
            },
        }
        if last:
            request["tool_choice"] = {"type": "none"}
        prices = self.config.prices
        # At most 1 token for each byte of the request, at the highest input price.
        size = len(json.dumps(request, default=lambda block: block.model_dump()))
        most = (
            (size + TOOL_PROMPT_TOKENS)
            * max(prices["input"], prices["cache_write"], prices["cache_read"])
            + MAX_TOKENS * prices["output"]
        ) / 1e6
        if self.cost + self.unseen + most > self.config.cap:
            raise Incomplete(f"the next call could pass the cap of ${self.config.cap}")
        try:
            response = self.client.messages.create(**request)
        # TypeError: the SDK found no API key, or is too old for this request.
        except (self.anthropic.AnthropicError, TypeError) as error:
            sdk = self.anthropic
            if isinstance(error, sdk.APIConnectionError):
                self.unseen += most  # A timed-out request can be billed.
            failed = Failed(f"{type(error).__name__}: {error}")
            busy = (sdk.APIConnectionError, sdk.RateLimitError, sdk.InternalServerError)
            failed.busy = isinstance(error, busy)
            raise failed from error
        usage = response.usage
        self.cost += (
            (usage.input_tokens or 0) * prices["input"]
            + (usage.cache_creation_input_tokens or 0) * prices["cache_write"]
            + (usage.cache_read_input_tokens or 0) * prices["cache_read"]
            + (usage.output_tokens or 0) * prices["output"]
        ) / 1e6
        return response

    def use(self, block):
        """Run one tool. A tool that fails tells the model, and the search goes on."""
        run = {"grep": (self.grep, "pattern"), "read": (self.read, "path")}.get(block.name)
        result = {"type": "tool_result", "tool_use_id": block.id}
        try:
            if not run:
                raise ValueError(f"no tool named {block.name}")
            tool, field = run
            value = block.input.get(field)
            if not isinstance(value, str):
                raise ValueError(f"{field} has to be a text")
            with time_limit(GREP_SECONDS):
                return {**result, "content": tool(value)}
        # The last 3: a pattern can be too big, too deep or too slow.
        except (ValueError, re.error, OverflowError, RecursionError, TimeoutError) as error:
            return {**result, "content": str(error), "is_error": True}

    def grep(self, pattern):
        expression = re.compile(pattern, re.IGNORECASE)
        found = []
        for shown, note in self.note_of.items():
            for number, line in enumerate(self.notes[note], 1):
                if expression.search(line):
                    if len(found) == MAX_MATCHES:
                        return "\n".join([*found, "more lines match: narrow the pattern"])
                    found.append(f"{shown}:{number}:{line[:MAX_LINE]}")
        return "\n".join(found) or "no line matches"

    def read(self, path):
        if path not in self.note_of:
            raise ValueError("no note with this path")
        lines = self.notes[self.note_of[path]]
        text = "\n".join(f"{number}\t{line}" for number, line in enumerate(lines, 1))
        if len(text) > MAX_NOTE:
            return text[:MAX_NOTE] + "\n(the rest is cut off)"
        return text or "the note is empty"

    def places(self, content):
        """The (note, line) of the answer.

        A path that grep does not show becomes (None, path). So it is never a
        note, not even when it is the full path of one.
        """
        texts = [block.text for block in content if block.type == "text"]
        try:
            places = [(place["path"], place["line"]) for place in json.loads(texts[-1])["places"]]
            if not all(isinstance(p, str) and type(n) is int for p, n in places):
                raise ValueError("a place needs a text path and a whole line number")
        except (IndexError, KeyError, TypeError, ValueError) as error:
            raise Failed(f"the answer is not in the asked format: {error}") from error
        return [(self.note_of.get(path, (None, path)), line) for path, line in places]

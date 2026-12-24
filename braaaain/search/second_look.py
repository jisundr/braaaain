"""Step 3: read the question and each section together, and put the best one first.

It only changes the order: it returns the same sections that it got.
"""

import sys

DEPTH = 50  # The best sections of the steps before it, that it gets.


def order(engine, question, rows, texts):
    """The rows, best first. `texts` has for each row the text that the model reads."""
    if not rows:
        return []
    # A wrong byte in a command line is no valid text for a model.
    question = question.encode("utf-8", "replace").decode()
    if not engine.reads(question):  # It is never cut, so nothing can be compared.
        print("the second look is off: the question is too long for it", file=sys.stderr)
        return list(rows)
    scores = [engine.score(question, text) for text in texts]
    # Equal sections stay in the order of the steps before it.
    return [rows[n] for n in sorted(range(len(rows)), key=lambda n: -scores[n])]

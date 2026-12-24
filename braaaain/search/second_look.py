"""Step 3: read the question and each section together, and put the best one first.

It only changes the order: it returns the same sections that it got.
"""

from braaaain.search import models

DEPTH = 50  # The best sections of the steps before it, that it gets.


def order(engine, question, rows, texts):
    """The rows, best first. `texts` has for each row the text that the model reads.

    Raise Off when the model cannot read all of it: half an order is no order.
    """
    if not rows:
        return []
    # A wrong byte in a command line is no valid text for a model.
    question = question.encode("utf-8", "replace").decode()
    if not engine.reads(question):  # It is never cut.
        raise models.Off("the question is too long for it")
    try:
        scores = [engine.score(question, text) for text in texts]
    except Exception as error:  # Any fault of a package, or no memory left.
        raise models.Off(f"its model stopped: {error}") from error
    # Equal sections stay in the order of the steps before it.
    return [rows[n] for n in sorted(range(len(rows)), key=lambda n: -scores[n])]

"""The steps of the search. This is the only file that lists them.

A step takes the open index, a question and a limit, and returns the best sections.
"""

from braaaain.search import keywords

# The name in the score table and in `methods`; the last one is the search command.
STEPS = {"search-1": keywords.search}


def search(database, question):
    """Search with all steps."""
    return list(STEPS.values())[-1](database, question)

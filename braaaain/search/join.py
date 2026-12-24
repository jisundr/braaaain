"""Make one list of the lists of the steps, by place and not by score.

This is the formula of qmd, with its bonus and its numbers (its README, v2.9.0). Without
the bonus, a section in only one list always comes after each section that is in both.
"""

DEPTH = 50  # How many sections of each list count.
CONSTANT = 60
BONUS = {1: 0.05, 2: 0.02, 3: 0.02}  # Once per section, for its best place in any list.


def place_of(row):
    return row["folder"], row["path"], row["line"]


def join(lists):
    """The sections of all lists, best first, each one once."""
    rows, points, best = {}, {}, {}
    for results in lists:
        for place, row in enumerate(results[:DEPTH], 1):
            key = place_of(row)
            rows.setdefault(key, row)
            points[key] = points.get(key, 0) + 1 / (CONSTANT + place)
            best[key] = min(best.get(key, place), place)
    total = {key: points[key] + BONUS.get(best[key], 0) for key in rows}
    # Equal sections are in the order of their place, so each search gives the same.
    return [rows[key] for key in sorted(rows, key=lambda key: (-total[key], key))]

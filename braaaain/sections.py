"""Where the headings and sections of a note are, by the section rules."""

import re

# The number of the rule in `spans`. Change it when a section can start or end at
# another line: scores under 2 rules do not compare.
RULE = 2

HEADING = re.compile(r" {0,3}(#{1,6})(?:\s+(.*))?")
# A code block can also start on a list line: `- ` or `1. `, then the marks.
FENCE = re.compile(r" {0,3}((?:(?:[-*+]|\d{1,9}[.)])[ \t]+)*)(`{3,}|~{3,})(.*)")


def split(text):
    """The lines of a text. Only a line break ends a line, as in other tools."""
    lines = text.split("\n")
    return lines if lines[-1] else lines[:-1]


def front_matter_end(lines):
    """The number of lines of front matter, or 0 when the note has none."""
    if lines and lines[0].rstrip() == "---":
        for number, line in enumerate(lines[1:], 2):
            if line.rstrip() in ("---", "..."):
                return number
    return 0


def headings(lines):
    """Each heading as (line number, level, title); 1 is the first line."""
    found = []
    fence, in_list = "", False  # The marks that opened the code block we are in.
    skip = front_matter_end(lines)
    for number, line in enumerate(lines[skip:], skip + 1):
        match = FENCE.fullmatch(line)
        if fence:
            # Only the same mark, at least as long, with no text, ends a block.
            # In a list, that line can have more spaces before it.
            end = line.strip() if in_list else line.rstrip()
            if re.fullmatch(rf" {{0,3}}{fence}{fence[0]}*", end):
                fence = ""
        elif match and not (match[2][0] == "`" and "`" in match[3]):
            in_list, fence = bool(match[1]), match[2]
        elif heading := HEADING.fullmatch(line):
            title = re.sub(r"(^|\s)#+\s*$", "", heading[2] or "")
            found.append((number, len(heading[1]), title))
    return found


def normalize(title):
    """Titles match in any letter case, with extra spaces ignored."""
    return " ".join(title.split()).casefold()


def spans(lines, title):
    """The (first line, line after the last) of each section with this title.

    An empty title means the text before the first heading. A section has its
    sub-sections in it, but not under a level 1 heading: that is often the title
    of the note, and then any place in the note would be right.
    """
    marks = headings(lines)
    if not normalize(title):
        end = marks[0][0] if marks else len(lines) + 1
        return [(1, end)] if end > 1 else []
    found = []
    for index, (start, level, text) in enumerate(marks):
        if normalize(text) == normalize(title):
            end = next(
                (
                    number
                    for number, other, _ in marks[index + 1 :]
                    if level == 1 or other <= level
                ),
                len(lines) + 1,
            )
            found.append((start, end))
    return found

"""Check that a question is ready to score, and find its expected sections."""

from braaaain import sections


def check(question, notes):
    """Return (why the question is refused or None, its expected sections).

    `notes` maps a file to (its path in the notes folder, its lines). A section
    is (file, first line, line after the last). No reason names a note or a
    heading.
    """
    if question.get("approved") is not True:
        return "the question is not approved", []
    if question.get("answer_checked") is not True:
        return "the answer is not checked", []
    text, context = question.get("question"), question.get("context") or ""
    if not isinstance(text, str) or not text.strip():
        return "the question has no text", []
    if not isinstance(context, str):
        return "the context is not a text", []
    if question.get("in_notes") is False:
        return None, []
    expected = question.get("expected")
    if not expected:
        return "there is no expected section", []
    targets = []
    for number, section in enumerate(expected, 1):
        reason, target = find(section, notes)
        if reason:
            return f"expected section {number}: {reason}", []
        targets.append(target)
    return None, targets


def find(section, notes):
    """Return (reason, None), or (None, the one section that is meant)."""
    note, heading = section.get("note"), section.get("heading")
    if not isinstance(note, str) or not isinstance(heading, str):
        return "it needs a note and a heading", None
    name = note.removesuffix(".md")
    files = [file for file, (other, _) in notes.items() if other == name]
    if not files:
        return "the note is not in the notes", None
    if len(files) > 1:
        return "the note is in more than one notes folder", None
    spans = sections.spans(notes[files[0]][1], heading)
    if not spans:
        return "the heading is not in the note", None
    occurrence = section.get("occurrence")
    if occurrence is None:
        if len(spans) > 1:
            lines = " and ".join(str(start) for start, _ in spans)
            return f"the heading is there twice or more, on lines {lines}", None
        occurrence = 1
    if type(occurrence) is not int or not 1 <= occurrence <= len(spans):
        return "the heading has no such occurrence", None
    return None, (files[0], *spans[occurrence - 1])

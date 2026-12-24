"""The results of a search, as text for a person or as JSON."""

import json

LIMIT = 4000  # The characters of a text that are shown.


def cut(result):
    text = result["text"]
    if len(text) <= LIMIT:
        return result
    return {**result, "text": text[:LIMIT] + "\n[cut]"}


def as_json(results):
    return json.dumps([cut(result) for result in results], ensure_ascii=False) + "\n"


def as_text(results):
    return "".join(
        "{path}:{line}\n"
        "title: {title}\n"
        "heading: {heading_path}\n"
        "date: {date} (from {date_from})\n"
        "folder: {folder}\n\n"
        "{text}\n\n".format_map(cut(result))
        for result in results
    )

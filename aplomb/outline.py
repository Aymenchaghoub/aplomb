"""The sections of an article, in reading order, each with the passage where its text begins."""

from __future__ import annotations

from itertools import groupby


def outline(passages: list[dict]) -> list[dict]:
    """Titles read by the import. A section whose title was not recognised is missing here."""
    return [
        {"title": title, "passage": passages[at]}
        for title, at in starts(passages)
        if "=" not in title  # a large formula can be read as a title
    ]


def starts(passages: list[dict]) -> list[tuple[str, int]]:
    """Each title with the place of its first text. « 6 Results » may begin with « 6.1 »."""
    found: list[tuple[str, int]] = []
    waiting: list[str] = []
    for title, group in groupby(range(len(passages)), key=lambda at: passages[at]["section"]):
        inside = list(group)
        # An article imported before this version does not have the titles without text.
        waiting += [*passages[inside[0]].get("above", []), *([title] if title else [])]
        # A table or a figure floats: it may be printed before the text of its section.
        first = next(
            (at for at in inside if passages[at]["kind"] in ("paragraph", "reference")), None
        )
        if first is not None:
            found += [(title, first) for title in waiting]
            waiting = []
    return found

"""The sections of an article, in reading order, each with the passage where its text begins."""

from __future__ import annotations

from itertools import groupby


def outline(passages: list[dict]) -> list[dict]:
    """Titles read by the import. A section whose title was not recognised is missing here."""
    sections = []
    for title, group in groupby(passages, key=lambda passage: passage["section"]):
        if not title or "=" in title:  # a large formula can be read as a title
            continue
        inside = list(group)
        # A table or a figure floats: it may be printed before the text of its section.
        first = next((p for p in inside if p["kind"] in ("paragraph", "reference")), None)
        if first:
            sections.append({"title": title, "passage": first})
    return sections

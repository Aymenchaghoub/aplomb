"""Find the bibliography of an article by its title, and what is printed around its entries.

In doubt, a passage stays readable: a reference in the search is a nuisance, a missing paragraph
is a loss. A bibliography without a title is not recognised. Finding it by its shape was tried
twice, and discarded paragraphs of an appendix: see docs/evaluation/resultats-recherche.md.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import groupby

_TITLE = re.compile(
    r"(?:[\dIVX]+\.?\s+)?(?:references(?:\s+(?:and|&)\s+notes)?|bibliography|literature\s+cited)",
    re.I,
)
# « [12] A. Einstein », « (12) A. Einstein », « 12. A. Einstein » or « 12 A. Einstein »
_MARK = re.compile(r"(?:\[\d{1,3}\]|\(\d{1,3}\)|\d{1,3}\.)\s+\S|\d{1,3}\s+[A-Z]")
# What begins like this, after the last entry, is an appendix or thanks.
_AFTER = re.compile(
    r"appendix|supplement|acknowledg|supported by|this work (?:was|is)"
    r"|(?:we|the authors?) (?:\w+ ){0,2}(?:thank|acknowledge|(?:are|is) (?:\w+ )?grateful)",
    re.I,
)
_YEAR = r"(?:18|19|20)\d\d[a-z]?"
_WORK = re.compile(
    rf"\([^()]*\b{_YEAR}\)|[,.]\s*{_YEAR}[,.:;)]|\b{_YEAR}\.?$|\barxiv:|\bdoi\b|https?:"
    r"|\b(?:in press|unpublished|to be published|in preparation)\b",
    re.I,
)
# Words that make sentences. The title of a work holds few of them.
_SENTENCE = frozenset(
    "we our us they their it its this that these those which who is are was were be been has have"
    " had can could may might will would should do does not if when where there here thus then"
    " because however than as by the".split()
)
FEWEST = 8  # numbers: below, the list is not numbered
LAST_LINES = 200  # characters, for the end of an entry


def is_bibliography_title(title: str | None) -> bool:
    return title is not None and _TITLE.fullmatch(title) is not None


def reference_places(passages: Sequence[dict]) -> set[int]:
    """Places, in the list, of the passages that belong to the bibliography."""
    found: set[int] = set()
    for title, group in groupby(range(len(passages)), key=lambda i: passages[i]["section"]):
        if is_bibliography_title(title):
            inside = [i for i in group if passages[i]["kind"] == "paragraph"]
            found.update(_entries(inside, passages))
    return {i for i in found if not _follows_a_float(i, passages)}


def _names_a_work(text: str) -> bool:
    return _WORK.search(text) is not None


def _is_prose(text: str) -> bool:
    words = re.findall(r"[^\W\d_]+", text)
    return len(words) >= 8 and sum(w.lower() in _SENTENCE for w in words) > 0.2 * len(words)


def _is_short_line(text: str) -> bool:
    return len(text) < LAST_LINES and not _is_prose(text) and not _AFTER.match(text)


def _is_entry(text: str) -> bool:
    return _names_a_work(text) and not _is_prose(text)


def _is_numbered(text: str) -> bool:
    return _MARK.match(text) is not None


def _entries(inside: list[int], passages: Sequence[dict]) -> list[int]:
    """The title is trusted, up to the last entry: a text without a title may follow."""
    texts = [passages[i]["text"] for i in inside]
    numbered = [at for at, text in enumerate(texts) if _is_numbered(text)]
    dated = [at for at, text in enumerate(texts) if _is_entry(text)]
    last = max(numbered if len(numbered) >= FEWEST else numbered + dated, default=-1)
    while last + 1 < len(texts) and _is_short_line(texts[last + 1]):
        last += 1
    return inside[: last + 1]


def _follows_a_float(i: int, passages: Sequence[dict]) -> bool:
    """The rest of a caption, or a note under a table, printed in the middle of the entries."""
    for passage in reversed(passages[: i + 1]):
        if passage["section"] != passages[i]["section"]:
            return False
        if passage["kind"] != "paragraph":
            return True
        if _is_numbered(passage["text"]) or _is_entry(passage["text"]):
            return False
    return False

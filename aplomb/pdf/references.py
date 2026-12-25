"""Find the bibliography of an article by its title, or by its shape when it has no title.

A physics letter often prints its references right after its text, without any title. They are a
long run of entries, numbered in order or sorted by author, almost all with a year. In doubt, a
passage stays readable: a reference in the search is a nuisance, a missing paragraph is a loss.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterator, Sequence
from itertools import groupby, pairwise

_TITLE = re.compile(
    r"(?:[\dIVX]+\.?\s+)?(?:references(?:\s+(?:and|&)\s+notes)?|bibliography|literature\s+cited)",
    re.I,
)
# « [12] A. Einstein », « (12) A. Einstein », « 12. A. Einstein » or « 12 A. Einstein »
_MARK = re.compile(r"(?:\[(\d{1,3})\]|\((\d{1,3})\)|(\d{1,3})\.)\s+\S|(\d{1,3})\s+[A-Z]")
_INSIDE = re.compile(r"\s\[(\d{1,3})\]\s+[A-Z]")
_YEAR = r"(?:18|19|20)\d\d[a-z]?"
_WORK = re.compile(
    rf"\([^()]*\b{_YEAR}\)|[,.]\s*{_YEAR}[,.:;)]|\b{_YEAR}\.?$|\barxiv:|\bdoi\b|https?:"
    r"|\b(?:in press|unpublished|to be published|in preparation)\b",
    re.I,
)
# « Einstein, A. » or « Albert Einstein, » or « A. Einstein and »
_NAME_FIRST = re.compile(
    r"((?:[a-z]+ )?[A-Z][\w'’´`¨-]+(?: [A-Z][\w'’´`¨-]+)?),? (?:[A-Z]\.[ -]?)+"
)
_NAME_LAST = re.compile(
    r"(?:[A-Z][\w'’´`¨-]*\.?[ -])+((?:[a-z]+ )?[A-Z][\w'’´`¨-]+)(?:,| and |\. )"
)
# Words that make sentences. The title of a work holds few of them.
_SENTENCE = frozenset(
    "we our us they their it its this that these those which who is are was were be been has have"
    " had can could may might will would should do does not if when where there here thus then"
    " because however than as by the".split()
)
FEWEST = 8  # entries: below, a run of numbered or dated lines may be anything
LAST_LINES = 200  # characters
LONGEST_HOLE = 12  # entries lost between two passages: too short, or in the middle of one


def is_bibliography_title(title: str | None) -> bool:
    return title is not None and _TITLE.fullmatch(title) is not None


def reference_places(passages: Sequence[dict]) -> set[int]:
    """Places, in the list, of the passages that belong to the bibliography."""
    found: set[int] = set()
    free: list[int] = []
    for title, group in groupby(range(len(passages)), key=lambda i: passages[i]["section"]):
        inside = [i for i in group if passages[i]["kind"] == "paragraph"]
        if is_bibliography_title(title):
            found.update(_titled(inside, passages))
        else:
            free.extend(inside)
    texts = [(i, passages[i]["text"]) for i in free]
    for run in [*_numbered(texts), *_by_author(texts)]:
        found.update(run)
    return {
        i for i in found if _names_a_work(passages[i]["text"]) or not _follows_a_float(i, passages)
    }


def _names_a_work(text: str) -> bool:
    return _WORK.search(text) is not None


def _is_prose(text: str) -> bool:
    words = re.findall(r"[^\W\d_]+", text)
    return len(words) >= 8 and sum(w.lower() in _SENTENCE for w in words) > 0.2 * len(words)


def _is_short_line(text: str) -> bool:
    return len(text) < LAST_LINES and not _is_prose(text)


def _is_entry(text: str) -> bool:
    return _names_a_work(text) and not _is_prose(text)


def _number(text: str) -> int | None:
    mark = _MARK.match(text)
    return int(next(filter(None, mark.groups()))) if mark else None


def _titled(inside: list[int], passages: Sequence[dict]) -> list[int]:
    """The title is trusted, up to the last entry: a text without a title may follow."""
    texts = [(i, passages[i]["text"]) for i in inside]
    for run in _numbered(texts):
        return [i for i in inside if i < run[0]] + run
    last = max(
        (at for at, (_, text) in enumerate(texts) if _number(text) or _is_entry(text)), default=-1
    )
    while last + 1 < len(texts) and _is_short_line(texts[last + 1][1]):
        last += 1
    return inside[: last + 1]


def _follows_a_float(i: int, passages: Sequence[dict]) -> bool:
    """The rest of a caption, or a note under a table, printed in the middle of the entries."""
    for passage in reversed(passages[: i + 1]):
        if passage["section"] != passages[i]["section"]:
            return False
        if passage["kind"] != "paragraph":
            return True
        if _number(passage["text"]) or _is_entry(passage["text"]):
            return False
    return False


def _numbered(texts: list[tuple[int, str]]) -> Iterator[list[int]]:
    """Runs of entries whose numbers grow from the first ones."""
    runs: list[list[int]] = []  # places in `texts` of the entries that open a passage
    first = last = 0
    sizes = []
    for at, (_, text) in enumerate(texts):
        number = _number(text)
        if number is None:
            follows = False
        else:
            follows = bool(runs) and last < number <= last + LONGEST_HOLE
            if number <= 3 and not follows:
                runs.append([])
                sizes.append(0)
                first, follows = number, True
        if follows:
            runs[-1].append(at)
            last = number
        if runs and (follows or at == runs[-1][-1] + 1):
            for inner in map(int, _INSIDE.findall(text)):
                last = inner if last < inner <= last + LONGEST_HOLE else last
            sizes[-1] = last - first + 1
    for run, size in zip(runs, sizes, strict=True):
        # The year of an entry may be on its second line, read as another passage.
        entries = [
            " ".join(text for _, text in texts[at : min(end, at + 2)])
            for at, end in zip(run, [*run[1:], run[-1] + 2], strict=True)
        ]
        works = [text for text in entries if _is_entry(text)]
        if size >= FEWEST and len(run) > FEWEST // 2 and len(works) >= 0.5 * len(run):
            yield _between(texts, run[0], run[-1])


def _by_author(texts: list[tuple[int, str]]) -> Iterator[list[int]]:
    """Runs of dated entries, in alphabetical order."""
    is_long = [len(text) > LAST_LINES for _, text in texts]
    fits = [
        _is_entry(text) or not (is_long[at] or _is_prose(text))
        for at, (_, text) in enumerate(texts)
    ]
    for is_run, group in groupby(range(len(texts)), key=lambda at: fits[at]):
        run = [at for at in group if _author(texts[at][1])] if is_run else []
        names = [_author(texts[at][1]) for at in run]
        works = [at for at in run if _names_a_work(texts[at][1])]
        in_order = sum(a <= b for a, b in pairwise(names))
        if len(works) >= FEWEST and len(works) > 0.7 * len(run) and in_order > 0.8 * len(names) - 1:
            yield _between(texts, run[0], run[-1])


def _author(text: str) -> str | None:
    name = _NAME_FIRST.match(text) or _NAME_LAST.match(text)
    if not name:
        return None
    plain = unicodedata.normalize("NFD", name[1]).lower()
    return re.sub(r"[^a-z]", "", plain)


def _between(texts: list[tuple[int, str]], first: int, last: int) -> list[int]:
    """From the first entry to the last one, with the end of the last one on the next lines."""
    while last + 1 < len(texts) and _ends_an_entry(texts[last + 1][1]):
        last += 1
    return [i for i, text in texts[first : last + 1] if _names_a_work(text) or not _is_prose(text)]


def _ends_an_entry(text: str) -> bool:
    """The paragraph after a bibliography may cite a work too: it is longer than a last line."""
    return _is_entry(text) and (len(text) < LAST_LINES or _INSIDE.search(text) is not None)

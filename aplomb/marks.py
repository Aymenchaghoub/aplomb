"""Where to read for each of the six reading marks, from the titles of the article.

No model and no search. The titles say where a subject is discussed, not what the authors answer.
An article may have no section for a mark: the list is then empty, and nothing is supposed.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from aplomb.outline import starts
from aplomb.pdf.references import is_bibliography_title

MOST = 3  # sections for one mark
MOST_TABLES = 4
MOST_IN_A_RANGE = 20  # « Tables 3-8 »: above, it is not a range of tables
LONGEST = 120  # characters: above, a table of contents was read as a title


def _any(*words: str) -> re.Pattern[str]:
    return re.compile(rf"\b(?:{'|'.join(words)})\b", re.I)


_OPENING = _any("abstract", "introduction")
_LIMITS = _any(r"limitations?", "limits", "caveats?", "shortcomings?", r"threats to validity")
_RESULTS = _any("results?", "findings?")
_TESTS = _any(
    r"experiment(?:s|al)?", "evaluations?", "empirical", "simulations?", "comparisons?",
    "performance", "benchmarks?", r"case stud(?:y|ies)",
)  # fmt: skip
_DATA = _any(
    "data", r"data ?sets?", r"corp(?:us|ora)", "benchmarks?", "samples?", "observations?",
    "participants", "materials",
)  # fmt: skip
_SETUP = _any(r"set-?ups?", "settings?", r"experiment(?:s|al)?", r"implementation details")
# « Evaluation of the gate » announces results, « Evaluation protocol » says how they are measured.
_METRICS = re.compile(
    r"\b(?:metrics?|measures?)\b"
    r"|\bevaluation(?: (?:protocol|procedure|criteria|method(?:s|ology)?|set-?up))?$",
    re.I,
)
_METHOD = _any(
    "methods?", "methodology", r"approach(?:es)?", "models?", "architectures?", "algorithms?",
    "framework", "formulation",
)  # fmt: skip
_DISCUSSION = _any("discussion", "outlook", r"future \w+", r"open (?:problems|questions)")
_END = _any("conclusions?", r"concluding remarks", "summary")
_AROUND = _any(
    r"related works?", r"(?:prior|previous) works?", "background", "preliminaries",
    r"acknowledge?ments?", "appendix", "appendices", r"supplement\w*", "contents", "impacts?",
    "funding", "contributions",
)  # fmt: skip

# For each mark, titles from the most telling to the least.
_WANTED = {
    "problem": (_OPENING,),
    "method": (_METHOD,),
    "data": (_DATA, _SETUP),
    "measure": (_METRICS, _SETUP, _RESULTS),
    "results": (_RESULTS, _TESTS),
    "limits": (_LIMITS, _DISCUSSION, _END),
}
# Any other section would only repeat, or blur, what the first words found.
_ONLY_THE_FIRST = {"measure", "results"}
_NOT_A_METHOD = (
    _OPENING, _LIMITS, _RESULTS, _TESTS, _DATA, _SETUP, _METRICS, _DISCUSSION, _END, _AROUND,
)  # fmt: skip

_ROMAN = re.compile(r"[IVX]+\.\s")
_LETTER = re.compile(r"[A-Z]\.?\s")
_DIGITS = re.compile(r"[A-Z]?\.?\d+(?:\.\d+)*")

_NUMBER = r"(?:[A-Z]{0,2}\.?\d+(?:\.\d+)*|[IVX]+\b)"
_LINK = r"\s*(?:,\s*and|,|and|&|-|–)\s*"
_TABLE = re.compile(
    rf"\b(?i:tab(?:les?|s?\.))\s*(?>(?P<first>{_NUMBER})(?P<others>(?:{_LINK}{_NUMBER})*))"
    r"(?!\s+(?:of|in|from)\s+\[)"  # « Table 2 of [17] » is in another article
)
_NEXT_TABLE = re.compile(rf"\s*(,\s*and|,|and|&|-|–)\s*({_NUMBER})")


@dataclass(frozen=True)
class Section:
    title: str
    first: int  # place of its first text
    end: int  # place after its last passage, subsections included
    level: int
    is_annex: bool

    def holds(self, other: Section) -> bool:
        return self.first <= other.first and other.end <= self.end


def chosen_sections(passages: list[dict]) -> dict[str, list[Section]]:
    sections = _sections(passages)
    found = {
        mark: _pick(wanted, sections, mark in _ONLY_THE_FIRST) for mark, wanted in _WANTED.items()
    }
    found["method"] = _method(sections)  # its title is often a name, that no list can hold
    return found


def marks(passages: list[dict]) -> dict[str, dict]:
    return {
        mark: {
            "sections": [
                {"title": one.title, "passage": passages[one.first]}
                for one in sorted(chosen, key=lambda one: one.first)
            ],
            "tables": _tables(chosen, passages) if mark == "results" else [],
            # A title names the subject: « Limitations » for the limits, but not « Conclusion ».
            "is_named": any(_WANTED[mark][0].search(one.title) for one in chosen),
        }
        for mark, chosen in chosen_sections(passages).items()
    }


def _sections(passages: list[dict]) -> list[Section]:
    titles = [
        (title, at) for title, at in starts(passages) if "=" not in title and len(title) < LONGEST
    ]
    # The title of the article is printed before its opening.
    opening = next((n for n, (title, _) in enumerate(titles) if _OPENING.search(title)), 0)
    titles = titles[opening:]
    has_roman = any(_ROMAN.match(title) for title, _ in titles)
    levels = [_level(title, has_roman) for title, _ in titles]
    sections = []
    is_annex = False
    for n, (title, first) in enumerate(titles):
        following = (at for (_, at), level in zip(titles[n + 1 :], levels[n + 1 :], strict=True)
                     if level <= levels[n])  # fmt: skip
        if is_bibliography_title(title):
            is_annex = True
            continue
        is_annex = is_annex or title.lower().startswith("appendi")
        end = next(following, len(passages))
        sections.append(Section(title, first, end, levels[n], is_annex))
    return sections


def _level(title: str, has_roman: bool) -> int:
    if _ROMAN.match(title) and has_roman:
        return 1
    if has_roman and _LETTER.match(title):
        return 2
    number = _DIGITS.match(title)
    return number[0].count(".") + 1 if number else 1


def _pick(
    wanted: tuple[re.Pattern[str], ...], sections: list[Section], only_first: bool
) -> list[Section]:
    """The text of the article first, its appendices only when the text has nothing."""
    for is_annex in (False, True):
        chosen: list[Section] = []
        for words in wanted:
            if chosen and only_first:
                break
            for one in sections:
                is_new = not any(one.holds(other) or other.holds(one) for other in chosen)
                if one.is_annex == is_annex and words.search(one.title) and is_new:
                    chosen.append(one)
        if chosen:
            return chosen[:MOST]
    return []


def _method(sections: list[Section]) -> list[Section]:
    """Its title is often the name of the method: what stands between the opening and the tests."""
    body = [one for one in sections if one.level == 1 and not one.is_annex]
    tests = next((n for n, one in enumerate(body) if _TESTS.search(one.title)
                  or _RESULTS.search(one.title)), len(body))  # fmt: skip
    # Without an opening, what the first titles are is not known.
    is_opened = any(_OPENING.search(one.title) for one in body)
    own = [
        one
        for n, one in enumerate(body)
        if not any(words.search(one.title) for words in _NOT_A_METHOD) and is_opened and n < tests
    ]
    named = [one for one in body if _METHOD.search(one.title) and one not in own
             and not _AROUND.search(one.title) and not _TESTS.search(one.title)]  # fmt: skip
    first = [one for one in [*own, *named] if _METHOD.search(one.title)]
    return [*first, *(one for one in own if one not in first)][:MOST]


def _tables(sections: list[Section], passages: list[dict]) -> list[dict]:
    """The tables printed in these sections, and those that their text cites.

    A table floats: LaTeX often prints it at the top of a page, before the title of its section.
    Its place on the page does not tell where it belongs, the text that cites it does.
    """
    inside = sorted({at for one in sections for at in range(one.first, one.end)})
    cited: dict[str, int] = {}
    for at in inside:
        if passages[at]["kind"] == "paragraph":
            for name in _cited(passages[at]["text"]):
                cited.setdefault(name, len(cited))
    found = []
    for at, passage in enumerate(passages):
        name = _TABLE.match(passage["text"]) if passage["kind"] == "table" else None
        rank = cited.get(name["first"]) if name else None
        if rank is not None or (passage["kind"] == "table" and at in inside):
            # Too many of them: those the text speaks of first are the most useful.
            found.append((len(cited) if rank is None else rank, at))
    return [passages[at] for at in sorted(at for _, at in sorted(found)[:MOST_TABLES])]


def _cited(text: str) -> list[str]:
    """The numbers of the tables a text speaks of: « Table 2 », « Tables 3, 4 and 6-8 »."""
    names = []
    for found in _TABLE.finditer(text):
        names.append(found["first"])
        for link, name in _NEXT_TABLE.findall(found["others"]):
            if link in "-–" and names[-1].isdecimal() and name.isdecimal():
                names += [str(n) for n in range(int(names[-1]) + 1, int(name))][:MOST_IN_A_RANGE]
            names.append(name)
    return names

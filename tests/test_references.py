"""A bibliography is found by its title, and gives back what is not an entry. Invented works."""

from __future__ import annotations

import pytest

from aplomb.pdf.references import is_bibliography_title, reference_places

NAMES = ["Alder", "Birch", "Cedar", "Dogwood", "Elm", "Fir", "Ginkgo", "Hazel", "Ivy", "Juniper"]
PROSE = "We show that the gate is stable when the input is long, which was not the case before."


def item(text: str, section: str | None = "ACKNOWLEDGMENTS", kind: str = "paragraph") -> dict:
    return {"text": text, "section": section, "kind": kind}


def numbered(mark: str = "[{}]", count: int = 10) -> list[dict]:
    return [
        item(f"{mark.format(n)} A. {name}, J. Trees {n}, 1{n} (20{n + 9}).")
        for n, name in enumerate(NAMES[:count], 1)
    ]


def places(items: list[dict]) -> list[int]:
    return sorted(reference_places(items))


def titled(items: list[dict], title: str = "References") -> list[dict]:
    return [{**one, "section": title} for one in items]


def test_a_bibliography_without_a_title_stays_in_the_text():
    """A known limit: by its shape, it was once confused with an appendix between two lists."""
    assert places([item(PROSE, "V. CONCLUSION"), *numbered()]) == []


def test_a_note_and_an_entry_cut_in_two_stay_in_the_bibliography():
    pieces = [
        item("[11] K. Larch, L. Maple, and M."),
        item("Nutmeg, J. Trees 11, 111 (2020)."),
        item(f"[12] {PROSE}"),
        item("[13] O. Pine, J. Trees 13,"),
        item("113 (2022)."),
    ]
    assert places(titled([*numbered(), *pieces])) == list(range(15))


def test_a_titled_bibliography_is_kept_whole_even_when_short():
    short = [item("A. Alder. Trees. 2011.", "References"), item("B. Birch, talk.", "References")]
    assert places([item(PROSE, "1 Text"), *short, item(PROSE, "A Proof")]) == [1, 2]


def test_a_titled_bibliography_does_not_swallow_what_follows_it():
    after = [
        item("Figure 1: Height of the trees.", "References", "caption"),
        item(PROSE, "References"),
    ]
    assert places([*titled(numbered()), *after]) == list(range(10))


@pytest.mark.parametrize("source", ["", " (Alder, 2011)."])
def test_a_table_among_the_references_keeps_its_text(source: str):
    table = [
        item("Table 3: Weight of the leaves.", kind="table"),
        item("Weight of the leaves of small trees, for a given height"),
        item(f"* Note: {PROSE}{source}"),
    ]
    items = [*numbered()[:5], *table, *numbered()[5:]]
    assert places(titled(items)) == [0, 1, 2, 3, 4, *range(8, 13)]


def test_the_thanks_after_a_titled_bibliography_stay_readable():
    thanks = [
        item("A.A. is a member of the School of Trees. " * 6),
        item("The Forest Observatory is a facility of the Tree Foundation. " * 4),
    ]
    items = titled([*numbered(), *thanks], "References and Notes")
    assert places(items) == list(range(10))


@pytest.mark.parametrize(
    "thanks",
    [
        "We thank Marco Cedar for his careful reading of the manuscript.",
        "Acknowledgements: this work was supported by the Forest Fund.",
        "The authors are grateful to the Tree Foundation.",
    ],
)
def test_short_thanks_after_the_last_entry_stay_readable(thanks: str):
    assert places(titled([*numbered(), item(thanks)])) == list(range(10))


def test_the_title_of_an_appendix_ends_the_bibliography():
    annex = [item("Appendix for the trees of the Forest Fund"), item(PROSE)]
    assert places(titled([*numbered(), *annex])) == list(range(10))


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("References", True),
        ("VII. REFERENCES", True),
        ("References and Notes", True),
        ("Literature Cited", True),
        ("Reference Models", False),
        ("References to earlier work", False),
        (None, False),
    ],
)
def test_the_titles_of_a_bibliography(title, expected):
    assert is_bibliography_title(title) is expected

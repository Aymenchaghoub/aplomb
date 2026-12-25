"""A bibliography is recognised by its shape, and nothing else is taken for one. Invented works."""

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


def by_author(names: list[str] = NAMES) -> list[dict]:
    return [item(f"{name}, A., and B. Oak, 2011, J. Trees 4, 12.") for name in names]


def places(items: list[dict]) -> list[int]:
    return sorted(reference_places(items))


@pytest.mark.parametrize("mark", ["[{}]", "{}.", "({})", "{}"])
def test_a_numbered_bibliography_needs_no_title(mark):
    text = [item(PROSE, "V. CONCLUSION"), item("We thank the Forest Fund.")]
    assert places([*text, *numbered(mark)]) == list(range(2, 12))


def test_a_bibliography_by_author_and_year_needs_no_title():
    assert places([item(PROSE), *by_author()]) == list(range(1, 11))


def test_a_reference_cut_in_two_stays_whole():
    cut = [
        item("[11] K. Larch, L. Maple, and M."),
        item("Nutmeg, J. Trees 11, 111 (2020). [12] O. Pine, J. Trees 12, 112 (2021)."),
    ]
    assert places([*numbered(), *cut, item(PROSE)]) == list(range(12))


def test_entries_that_all_end_on_the_next_line_are_recognised():
    pieces = [
        piece
        for n, name in enumerate(NAMES, 1)
        for piece in (item(f"[{n}] A. {name}, J. Trees {n},"), item(f"1{n} (20{n + 9})."))
    ]
    assert places([item(PROSE), *pieces]) == list(range(1, 21))


def test_what_follows_the_bibliography_stays_readable():
    after = [
        item("A. Alder,1 B. Birch,2 C. Cedar,1 and D. Dogwood3"),
        item("1Institute of Trees, Oakville, Ontario 91125, Canada"),
        item("In this supplement, we describe how the leaves were counted in 2015."),
    ]
    assert places([*numbered(), *after]) == list(range(10))


def test_the_paragraph_after_the_bibliography_may_cite_a_work():
    proof = "Proof of the first claim (Alder, 2015). " + "Let x be a tree of height one. " * 8
    assert places([*by_author(), item(proof)]) == list(range(10))


def test_a_note_in_the_middle_stays_readable():
    note = item(f"[5] {PROSE}")
    entries = numbered()
    entries[4] = note
    assert places(entries) == [0, 1, 2, 3, 5, 6, 7, 8, 9]


def test_a_caption_in_the_middle_stays_a_caption():
    caption = item("FIG. 4. Height of the trees (2015).", kind="caption")
    assert places([*numbered()[:5], caption, *numbered()[5:]]) == [0, 1, 2, 3, 4, *range(6, 11)]


@pytest.mark.parametrize(
    "items",
    [
        # Paragraphs full of citations
        [item(f"[{n}] and Alder et al. (2015) show that the {n} trees are tall.") for n in (3, 1)]
        + [item(f"Alder (2015), Birch (2016) and Cedar (2017) study it. {PROSE}")] * 10,
        # A numbered list of earlier works, told in sentences
        [
            item(
                f"{n}. {name} et al. (2015) show that these trees are tall, but they do not count"
                " their leaves, which we do here."
            )
            for n, name in enumerate(NAMES, 1)
        ],
        # The steps of an algorithm, then a list of claims
        [item(f"{n}. Apply the gate to the register and keep the result.") for n in range(1, 12)],
        # Affiliations
        [item(f"{n} Department of Trees, University of {name}") for n, name in enumerate(NAMES, 1)],
        # Too few to be sure
        numbered(count=4),
        by_author(NAMES[:4]),
        # Dated, but in no order
        by_author(["Ivy", "Alder", "Hazel", "Birch", "Ginkgo", "Cedar", "Fir", "Dogwood"]),
    ],
)
def test_nothing_else_is_taken_for_a_bibliography(items):
    assert places(items) == []


def test_a_titled_bibliography_is_kept_whole_even_when_short():
    short = [item("A. Alder. Trees. 2011.", "References"), item("B. Birch, talk.", "References")]
    assert places([item(PROSE, "1 Text"), *short, item(PROSE, "A Proof")]) == [1, 2]


def test_a_titled_bibliography_does_not_swallow_what_follows_it():
    after = [
        item("Figure 1: Height of the trees.", "References", "caption"),
        item(PROSE, "References"),
    ]
    entries = [{**one, "section": "References"} for one in numbered()]
    assert places([*entries, *after]) == list(range(10))


@pytest.mark.parametrize("title", ["References and Notes", None])
def test_a_table_among_the_references_keeps_its_text(title):
    table = [
        item("Table 3: Weight of the leaves.", kind="table"),
        item("Weight of the leaves of small trees, for a given height"),
        item(f"* Note: {PROSE}"),
    ]
    items = [*numbered()[:5], *table, *numbered()[5:]]
    assert places([{**one, "section": title} for one in items]) == [0, 1, 2, 3, 4, *range(8, 13)]


def test_the_thanks_after_a_titled_bibliography_stay_readable():
    thanks = [
        item("A.A. is a member of the School of Trees. " * 6),
        item("The Forest Observatory is a facility of the Tree Foundation. " * 4),
    ]
    items = [{**one, "section": "References and Notes"} for one in [*numbered(), *thanks]]
    assert places(items) == list(range(10))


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

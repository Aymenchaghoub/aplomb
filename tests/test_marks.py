"""Where to read for the six reading marks: sections of the article, never an answer."""

from __future__ import annotations

import pytest

from aplomb.marks import marks


def article(*titles: str, tables: dict[str, list[str]] | None = None) -> list[dict]:
    """An invented article with one paragraph under each title. « > Title » has no text."""
    passages: list[dict] = []
    above: list[str] = []
    for title in titles:
        if title.startswith("> "):
            above.append(title[2:])
            continue
        here = [("paragraph", f"Text of {title}")]
        here += [("table", caption) for caption in (tables or {}).get(title, [])]
        for kind, text in here:
            passages.append({"section": title, "kind": kind, "text": text, "above": above})
            above = []
    return passages


def read(mark: str, passages: list[dict]) -> list[str]:
    return [place["title"] for place in marks(passages)[mark]["sections"]]


USUAL = article(
    "Abstract",
    "1 Introduction",
    "2 Related Work",
    "3 Quillon",
    "3.1 Gate",
    "> 4 Experiments",
    "4.1 Datasets",
    "4.2 Metrics",
    "5 Results",
    "5.1 Translation",
    "6 Discussion",
    "6.1 Limitations",
    "7 Conclusion",
    "References",
    "A Dataset details",
    tables={"5.1 Translation": ["Table 1: Scores."], "4.1 Datasets": ["Table 2: Sizes."]},
)


def test_each_mark_leads_to_its_sections():
    assert read("problem", USUAL) == ["Abstract", "1 Introduction"]
    assert read("method", USUAL) == ["3 Quillon"]
    assert read("data", USUAL) == ["4.1 Datasets"]
    assert read("measure", USUAL) == ["4.2 Metrics"]
    assert read("results", USUAL) == ["5 Results"]
    assert read("limits", USUAL) == ["6.1 Limitations", "7 Conclusion"]


def test_a_place_is_the_passage_where_the_text_of_the_section_begins():
    (place,) = marks(USUAL)["data"]["sections"]
    assert place["passage"]["text"] == "Text of 4.1 Datasets"


def test_the_results_come_with_the_tables_printed_in_them():
    found = marks(USUAL)
    assert [table["text"] for table in found["results"]["tables"]] == ["Table 1: Scores."]
    assert found["problem"]["tables"] == []


def floating(citation: str, *captions: str) -> list[str]:
    """The tables shown when all of them are printed before the title of the results."""
    passages = article("1 Introduction", "2 Quillon", "3 Results", tables={"2 Quillon": captions})
    passages[-1]["text"] = citation
    return [table["text"].split(":")[0] for table in marks(passages)["results"]["tables"]]


def test_a_table_printed_before_the_title_belongs_to_the_text_that_cites_it():
    """LaTeX moves a table to the top of the page: it may come before the title of its section."""
    captions = ("Table 1: Sizes.", "Table 2: Scores.")
    assert floating("Table 2 summarizes our results.", *captions) == ["Table 2"]
    assert floating("Nothing is cited here.", *captions) == []


@pytest.mark.parametrize(
    ("citation", "shown"),
    [
        ("See Tables 1 and 3.", ["Table 1", "Table 3"]),
        ("See Tables 1, 2, and 3.", ["Table 1", "Table 2", "Table 3"]),
        ("See Tables 1–3.", ["Table 1", "Table 2", "Table 3"]),
        ("As shown in Tab. 3, it works.", ["Table 3"]),
        ("Table 12 is not here, nor is Table 1.2.", []),
        ("Tables and 3 others", []),
        ("See Table 2 of [17] and Table 3.", ["Table 3"]),
        ("See Tables 1 and 2 of [17].", []),
    ],
)
def test_the_ways_to_cite_a_table(citation, shown):
    captions = ("Table 1: Sizes.", "Table 2: Costs.", "Table 3: Scores.")
    assert floating(citation, *captions) == shown


def test_other_numbers_of_tables():
    assert floating("See Table 3.10.", "Table 3.1: Sizes.", "Table 3.10: Scores.") == ["Table 3.10"]
    assert floating("See TABLE II.", "TABLE I: Sizes.", "TABLE II: Scores.") == ["TABLE II"]
    assert floating("See Table A2.", "Table 2: Sizes.", "Table A2: Scores.") == ["Table A2"]


def test_when_there_are_too_many_tables_the_first_cited_ones_are_kept_in_reading_order():
    captions = [f"Table {n}: Scores." for n in range(1, 7)]
    text = "Table 6 is the main one. Tables 2, 3 and 4 give the details, and Table 1 the sizes."
    assert floating(text, *captions) == ["Table 2", "Table 3", "Table 4", "Table 6"]


def test_a_missing_section_is_never_supposed():
    passages = article("Abstract", "1 Introduction", "2 Quillon", "3 Conclusion")
    found = marks(passages)
    assert read("data", passages) == []
    assert read("results", passages) == []
    assert read("limits", passages) == ["3 Conclusion"]
    assert not found["limits"]["is_named"]
    assert marks(USUAL)["limits"]["is_named"]


def test_no_title_gives_no_place():
    untitled = [{"section": None, "kind": "paragraph", "text": "Limits."}]
    assert all(not found["sections"] for found in marks(untitled).values())


def test_a_title_without_text_of_its_own_leads_to_its_first_subsection():
    passages = article("1 Introduction", "2 Quillon", "> 3 EXPERIMENTS", "3.1 Rivers", "3.2 Lakes")
    (place,) = marks(passages)["results"]["sections"]
    assert (place["title"], place["passage"]["text"]) == ("3 EXPERIMENTS", "Text of 3.1 Rivers")


def test_the_method_may_come_last():
    passages = article("Introduction", "Results", "Discussion", "Materials and Methods")
    assert read("method", passages) == ["Materials and Methods"]


def test_the_title_of_the_article_is_not_a_section():
    passages = article("A Model of the Limits of Data", "Abstract", "1 Introduction")
    assert read("method", passages) == []
    assert read("limits", passages) == []
    assert read("data", passages) == []


def test_an_appendix_is_offered_only_when_the_text_has_nothing():
    passages = article("1 Introduction", "2 Quillon", "3 Results", "References", "A Datasets")
    assert read("data", passages) == ["A Datasets"]


def test_roman_numbers_and_capitals():
    passages = article(
        "I. INTRODUCTION", "II. DETECTORS", "III. RESULTS", "A. Rivers", "B. Lakes", "IV. OUTLOOK"
    )
    assert read("method", passages) == ["II. DETECTORS"]
    assert read("results", passages) == ["III. RESULTS"]
    assert read("limits", passages) == ["IV. OUTLOOK"]


def test_never_a_long_list():
    names = [f"{n} Part {n}" for n in range(2, 12)]
    assert len(read("method", article("1 Introduction", *names))) == 3


def test_a_table_of_contents_is_not_a_title():
    contents = "1 Data " + ". " * 60 + "3"
    assert read("data", article("1 Introduction", contents, "2 Quillon")) == []
